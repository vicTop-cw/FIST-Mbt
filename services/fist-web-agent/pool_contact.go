// pool_contact.go —— fist-web-agent 的「联系层」（T-XPOOL-2）
//
// 职责：把「跨机池 vs 直连」的选择做成**显式配置项**（--pool-mode / --pool-root /
// --commissar-root），不强制任何一方；两种模式都保留（用户明确：已实现通道一律不砍）。
//
// 信封口径与 scripts/crosspool_bridge.py **逐字同源**，不实现第二套：
//
//	{"v":1,"alg":"none","ct":base64(明文)}                        ← RhopCipherNone
//	{"v":1,"alg":"aes-256-gcm","ct":b64(iv):b64(tag):b64(ct)}   ← Aes256GcmCipher
//	KDF = PBKDF2-HMAC-SHA256(password, salt="rx-mbt-rhop-salt-v1", 100000, 32)
//
// 直连臂写 `<commissar-root>/events/sig-<ms>-0.rhop`，与 src/ops/ops_commissar.mbt 的
// commissar_send 同一条链（RhopPacket(id,"commissar-send",kind,payload) → cipher none → envelope）。
package main

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

const (
	rhopEnvelopeV    = 1
	rhopSalt         = "rx-mbt-rhop-salt-v1"
	rhopPBKDF2Iter   = 100000
	rhopKeyLen       = 32
	rhopGCMIVLen     = 12
	rhopGCMTagLen    = 16
	commissarSource  = "commissar-send"
	defaultNamespace = "default"
)

// --------------------------------------------------------------------------
// 密码臂：PBKDF2-HMAC-SHA256 + AES-256-GCM（纯标准库，无第三方依赖）
// --------------------------------------------------------------------------

// pbkdf2SHA256 是 PBKDF2-HMAC-SHA256 的最小实现（RFC 8018），参数与 rx-mbt
// rhop_js.mbt 的 ffi_aes_encrypt / cipher_gcm.mbt 完全一致。
func pbkdf2SHA256(password, salt []byte, iter, keyLen int) []byte {
	hLen := sha256.Size
	numBlocks := (keyLen + hLen - 1) / hLen
	out := make([]byte, 0, numBlocks*hLen)
	buf := make([]byte, 4)
	for block := 1; block <= numBlocks; block++ {
		binary.BigEndian.PutUint32(buf, uint32(block))
		mac := hmac.New(sha256.New, password)
		mac.Write(salt)
		mac.Write(buf)
		t := mac.Sum(nil)
		u := make([]byte, len(t))
		copy(u, t)
		for n := 2; n <= iter; n++ {
			mac.Reset()
			mac.Write(t)
			t = mac.Sum(nil)
			for i := range u {
				u[i] ^= t[i]
			}
		}
		out = append(out, u...)
	}
	return out[:keyLen]
}

// gcmEncrypt 返回 "b64(iv):b64(tag):b64(ct)"，与 rx-mbt js 轨 token 三段式同形。
func gcmEncrypt(password string, plain []byte) (string, error) {
	key := pbkdf2SHA256([]byte(password), []byte(rhopSalt), rhopPBKDF2Iter, rhopKeyLen)
	block, err := aes.NewCipher(key)
	if err != nil {
		return "", fmt.Errorf("aes: %w", err)
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return "", fmt.Errorf("gcm: %w", err)
	}
	iv := make([]byte, rhopGCMIVLen)
	if _, err := rand.Read(iv); err != nil {
		return "", fmt.Errorf("iv: %w", err)
	}
	sealed := gcm.Seal(nil, iv, plain, nil)
	tag := sealed[len(sealed)-rhopGCMTagLen:]
	ct := sealed[:len(sealed)-rhopGCMTagLen]
	return strings.Join([]string{
		base64.StdEncoding.EncodeToString(iv),
		base64.StdEncoding.EncodeToString(tag),
		base64.StdEncoding.EncodeToString(ct),
	}, ":"), nil
}

// gcmDecrypt 是 gcmEncrypt 的逆；任何失败都返回错误（绝不返回半截明文）。
func gcmDecrypt(password, token string) ([]byte, error) {
	parts := strings.Split(token, ":")
	if len(parts) != 3 {
		return nil, errors.New("token 段数不是 3")
	}
	dec := func(s string) ([]byte, error) { return base64.StdEncoding.DecodeString(s) }
	iv, err := dec(parts[0])
	if err != nil {
		return nil, fmt.Errorf("iv base64: %w", err)
	}
	tag, err := dec(parts[1])
	if err != nil {
		return nil, fmt.Errorf("tag base64: %w", err)
	}
	ct, err := dec(parts[2])
	if err != nil {
		return nil, fmt.Errorf("ct base64: %w", err)
	}
	if len(iv) != rhopGCMIVLen || len(tag) != rhopGCMTagLen {
		return nil, fmt.Errorf("iv/tag 长度不符（%d/%d）", len(iv), len(tag))
	}
	key := pbkdf2SHA256([]byte(password), []byte(rhopSalt), rhopPBKDF2Iter, rhopKeyLen)
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, fmt.Errorf("aes: %w", err)
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return nil, fmt.Errorf("gcm: %w", err)
	}
	return gcm.Open(nil, iv, append(ct, tag...), nil)
}

// --------------------------------------------------------------------------
// 信封与应用包
// --------------------------------------------------------------------------

type rhopEnvelope struct {
	V   int    `json:"v"`
	Alg string `json:"alg"`
	Ct  string `json:"ct"`
}

type rhopPayload struct {
	Kind      string `json:"kind"`
	Namespace string `json:"namespace,omitempty"`
	Target    string `json:"target,omitempty"`
	Text      string `json:"text"`
	Via       string `json:"via,omitempty"`
}

type rhopPacket struct {
	ID      string       `json:"id"`
	Source  string       `json:"source"`
	Kind    string       `json:"kind"`
	Payload *rhopPayload `json:"payload"`
	At      int64        `json:"at"`
}

// sealEnvelope 按 alg 生成信封文本（字段序 v,alg,ct 与 bridge 的 encode_envelope 同序）。
func sealEnvelope(alg, password string, pkt *rhopPacket) (string, error) {
	raw, err := json.Marshal(pkt)
	if err != nil {
		return "", err
	}
	var ct string
	switch alg {
	case "none":
		ct = base64.StdEncoding.EncodeToString(raw)
	case "aes-256-gcm":
		if password == "" {
			return "", errors.New("aes-256-gcm 需要 --pool-password")
		}
		ct, err = gcmEncrypt(password, raw)
		if err != nil {
			return "", err
		}
	default:
		return "", fmt.Errorf("未知 alg %q（已知：none / aes-256-gcm）", alg)
	}
	b, err := json.Marshal(rhopEnvelope{V: rhopEnvelopeV, Alg: alg, Ct: ct})
	if err != nil {
		return "", err
	}
	return string(b), nil
}

// openEnvelope 解析 .rhop 文本并还原应用包。坏件一律返回错误（由调用方点名，不静默）。
func openEnvelope(text, password string) (*rhopEnvelope, *rhopPacket, error) {
	var env rhopEnvelope
	if err := json.Unmarshal([]byte(strings.TrimSpace(text)), &env); err != nil {
		return nil, nil, fmt.Errorf("JSON 解析失败: %w", err)
	}
	if env.V != rhopEnvelopeV {
		return nil, nil, fmt.Errorf("不支持的信封版本 v=%d", env.V)
	}
	var plain []byte
	var err error
	switch env.Alg {
	case "none":
		plain, err = base64.StdEncoding.DecodeString(env.Ct)
		if err != nil {
			return nil, nil, fmt.Errorf("ct base64 解码失败: %w", err)
		}
	case "aes-256-gcm":
		plain, err = gcmDecrypt(password, env.Ct)
		if err != nil {
			return nil, nil, fmt.Errorf("aes-256-gcm 解密失败: %w", err)
		}
	default:
		return nil, nil, fmt.Errorf("不支持的 alg=%q（已知：none / aes-256-gcm）", env.Alg)
	}
	var pkt rhopPacket
	if err := json.Unmarshal(plain, &pkt); err != nil {
		return nil, nil, fmt.Errorf("包 JSON 解析失败: %w", err)
	}
	if pkt.ID == "" || pkt.Source == "" || pkt.Kind == "" || pkt.Payload == nil {
		return nil, nil, errors.New("包缺少必填字段（id/source/kind/payload）")
	}
	return &env, &pkt, nil
}

// --------------------------------------------------------------------------
// 池根与落盘
// --------------------------------------------------------------------------

// messagesRoot 接受「含 pool/messages/ 的那一层」或 messages 目录本身（与 bridge.pool_root 同口径）。
// 相对根统一转绝对路径，避免 `./x/pool/messages` 这类形态在解析态判断里被误认。
func messagesRoot(poolRoot string) (string, error) {
	p := poolRoot
	if filepath.Base(p) != "messages" {
		p = filepath.Join(p, "pool", "messages")
	}
	if abs, err := filepath.Abs(p); err == nil {
		p = abs
	}
	if err := os.MkdirAll(p, 0o755); err != nil {
		return "", err
	}
	for _, sub := range []string{"inbox", "outbox", "archive"} {
		if err := os.MkdirAll(filepath.Join(p, sub), 0o755); err != nil {
			return "", err
		}
	}
	return p, nil
}

func atomicWrite(path string, data []byte) error {
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, data, 0o644); err != nil {
		return err
	}
	return os.Rename(tmp, path)
}

func envelopeFiles(dir string) []string {
	ents, err := os.ReadDir(dir)
	if err != nil {
		return nil
	}
	var names []string
	for _, e := range ents {
		if e.IsDir() || !strings.HasSuffix(e.Name(), ".rhop") {
			continue
		}
		names = append(names, e.Name())
	}
	sort.Strings(names)
	return names
}

// --------------------------------------------------------------------------
// 联系层动作（两种模式共用）
// --------------------------------------------------------------------------

type contactRecord struct {
	File    string `json:"file"`
	Dir     string `json:"dir"`
	Alg     string `json:"alg,omitempty"`
	SHA256  string `json:"sha256,omitempty"`
	Mode    string `json:"mode"`
	Why     string `json:"why"`
}

func sha256Hex(b []byte) string {
	s := sha256.Sum256(b)
	return fmt.Sprintf("%x", s)
}

// writeJSON 是联系层端点的统一 JSON 回写（与 main.go 的 writeRPC 同口径）。
func writeJSON(w http.ResponseWriter, code int, payload any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(payload)
}

func buildPacket(source, kind string, payload *rhopPayload, at int64) *rhopPacket {
	if payload.Namespace == "" {
		payload.Namespace = defaultNamespace
	}
	// id 必须逐条唯一：同毫秒连发时若只靠 at 会互相覆盖 ⇒ 补一个不可预测后缀。
	var b [8]byte
	_, _ = rand.Read(b[:])
	return &rhopPacket{
		ID:      fmt.Sprintf("pc-%d-%x", at, b[:]),
		Source:  source,
		Kind:    kind,
		Payload: payload,
		At:      at,
	}
}

// contactSendPool 写 outbox（跨机池臂）。
func contactSendPool(root, source, kind string, payload *rhopPayload, alg, password string) (*contactRecord, error) {
	msgs, err := messagesRoot(root)
	if err != nil {
		return nil, err
	}
	at := time.Now().UnixMilli()
	pkt := buildPacket(source, kind, payload, at)
	text, err := sealEnvelope(alg, password, pkt)
	if err != nil {
		return nil, err
	}
	name := fmt.Sprintf("pc-%d.rhop", at)
	dst := filepath.Join(msgs, "outbox", name)
	if err := atomicWrite(dst, []byte(text+"\n")); err != nil {
		return nil, err
	}
	raw, _ := os.ReadFile(dst)
	return &contactRecord{File: name, Dir: filepath.Join(msgs, "outbox"), Alg: alg,
		SHA256: sha256Hex(raw)}, nil
}

// contactSendDirect 写 <commissar-root>/events/*.rhop（直连臂，既有同机通道）。
func contactSendDirect(commissarRoot, kind string, payload *rhopPayload) (*contactRecord, error) {
	dir := filepath.Join(commissarRoot, "events")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	at := time.Now().UnixMilli()
	pkt := &rhopPacket{
		ID:      fmt.Sprintf("sig-%d-0", at),
		Source:  commissarSource,
		Kind:    kind,
		Payload: payload,
		At:      at,
	}
	text, err := sealEnvelope("none", "", pkt)
	if err != nil {
		return nil, err
	}
	name := fmt.Sprintf("sig-%d-0.rhop", at)
	dst := filepath.Join(dir, name)
	if err := atomicWrite(dst, []byte(text+"\n")); err != nil {
		return nil, err
	}
	return &contactRecord{File: name, Dir: dir}, nil
}

// contactReadPool 读 inbox 全部信封。
func contactReadPool(root, password string) (map[string]any, error) {
	msgs, err := messagesRoot(root)
	if err != nil {
		return nil, err
	}
	rows := []map[string]any{}
	bad := []map[string]any{}
	for _, name := range envelopeFiles(filepath.Join(msgs, "inbox")) {
		path := filepath.Join(msgs, "inbox", name)
		raw, err := os.ReadFile(path)
		if err != nil {
			bad = append(bad, map[string]any{"file": name, "stage": "read", "reason": err.Error()})
			continue
		}
		env, pkt, err := openEnvelope(string(raw), password)
		if err != nil {
			bad = append(bad, map[string]any{"file": name, "stage": "envelope", "reason": err.Error()})
			continue
		}
		rows = append(rows, map[string]any{"file": name, "alg": env.Alg, "packet": pkt})
	}
	return map[string]any{"count": len(rows), "bad": bad, "entries": rows}, nil
}

// contactReadDirect 读 commissar events 最新 limit 条。
func contactReadDirect(commissarRoot string, limit int) (map[string]any, error) {
	dir := filepath.Join(commissarRoot, "events")
	names := envelopeFiles(dir)
	if limit > 0 && len(names) > limit {
		names = names[len(names)-limit:]
	}
	rows := []map[string]any{}
	bad := []map[string]any{}
	for _, name := range names {
		path := filepath.Join(dir, name)
		raw, err := os.ReadFile(path)
		if err != nil {
			bad = append(bad, map[string]any{"file": name, "reason": err.Error()})
			continue
		}
		env, pkt, err := openEnvelope(string(raw), "")
		if err != nil {
			bad = append(bad, map[string]any{"file": name, "reason": err.Error()})
			continue
		}
		rows = append(rows, map[string]any{"file": name, "alg": env.Alg, "packet": pkt})
	}
	return map[string]any{"count": len(rows), "bad": bad, "entries": rows}, nil
}

// --------------------------------------------------------------------------
// HTTP 处理器（挂到主服务 mux）
// --------------------------------------------------------------------------

type contactHandlers struct {
	poolRoot      string
	commissarRoot string
	poolMode      string
	poolAlg       string
	poolPassword  string
	source        string
}

// resolve 返回 (mode, why)。缺省 auto：池根可见 ⇒ pool，否则 direct（与 pool_contact.py 同口径）。
func (c *contactHandlers) resolve() (string, string) {
	if c.poolMode == "" || c.poolMode == "auto" {
		if _, err := os.Stat(filepath.Join(c.poolRoot, "pool", "messages", "inbox")); err == nil {
			return "pool", "auto(池根可见)"
		}
		return "direct", "auto(无池根 ⇒ 直连)"
	}
	if c.poolMode != "pool" && c.poolMode != "direct" {
		return "direct", "非法 --pool-mode 值，回退直连"
	}
	return c.poolMode, "explicit"
}

func (c *contactHandlers) status(w http.ResponseWriter, r *http.Request) {
	mode, why := c.resolve()
	writeJSON(w, http.StatusOK, map[string]any{
		"service_id":     serviceID,
		"mode":           mode,
		"why":            why,
		"configured_mode": c.poolMode,
		"pool_root":      c.poolRoot,
		"commissar_root": c.commissarRoot,
		"pool_alg":       c.poolAlg,
		"note":           "模式由配置项决定；两种模式并存，直连路径始终可用（已实现通道不砍）。",
	})
}

func (c *contactHandlers) send(w http.ResponseWriter, r *http.Request) {
	mode, why := c.resolve()
	var req struct {
		Text      string `json:"text"`
		Kind      string `json:"kind"`
		Target    string `json:"target"`
		Namespace string `json:"namespace"`
		Source    string `json:"source"`
		Alg       string `json:"alg"`
	}
	body, err := io.ReadAll(io.LimitReader(r.Body, 1<<20))
	if err != nil {
		writeErr(w, http.StatusBadRequest, "bad_request", "read body failed")
		return
	}
	if err := json.Unmarshal(body, &req); err != nil || req.Text == "" {
		writeErr(w, http.StatusBadRequest, "invalid_request", "需要非空 JSON body（含 text）")
		return
	}
	kind := req.Kind
	if kind != "task" && kind != "message" {
		writeErr(w, http.StatusBadRequest, "invalid_request", "kind 只接受 task / message")
		return
	}
	source := req.Source
	if source == "" {
		source = c.source
	}
	payload := &rhopPayload{Kind: kind, Namespace: req.Namespace,
		Target: req.Target, Text: req.Text, Via: "fist-web-agent"}
	var rec *contactRecord
	if mode == "pool" {
		alg := req.Alg
		if alg == "" {
			alg = c.poolAlg
		}
		rec, err = contactSendPool(c.poolRoot, source, kind, payload, alg, c.poolPassword)
	} else {
		rec, err = contactSendDirect(c.commissarRoot, kind, payload)
	}
	if err != nil {
		writeErr(w, http.StatusInternalServerError, "contact_error", err.Error())
		return
	}
	rec.Mode, rec.Why = mode, why
	writeJSON(w, http.StatusOK, map[string]any{"ok": true, "submitted_to": map[bool]string{
		true: "outbox", false: "commissar/events"}[mode == "pool"], "record": rec})
}

func (c *contactHandlers) read(w http.ResponseWriter, r *http.Request) {
	mode, why := c.resolve()
	q := r.URL.Query()
	password := q.Get("password")
	limit := 50
	if v := q.Get("limit"); v != "" {
		fmt.Sscanf(v, "%d", &limit)
		if limit <= 0 {
			limit = 50
		}
	}
	var res map[string]any
	var err error
	if mode == "pool" {
		res, err = contactReadPool(c.poolRoot, password)
	} else {
		res, err = contactReadDirect(c.commissarRoot, limit)
	}
	if err != nil {
		writeErr(w, http.StatusInternalServerError, "contact_error", err.Error())
		return
	}
	writeJSON(w, http.StatusOK, map[string]any{"ok": true, "mode": mode, "why": why,
		"result": res})
}
