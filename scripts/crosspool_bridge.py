#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/crosspool_bridge.py — 跨机两池本机落地：shared-path 双端搬运 .rhop 信封（T-XPOOL-1）。

**这个脚本是什么**：把「端 A 的 `outbox/`」里的 `.rhop` 信封搬到「端 B 的 `inbox/`」，
反向同理 —— 介质是两个共享根（Git 工作树 / WSL 挂载 / UNC 共享），搬运由本脚本做，
介质本身只提供「同一个路径两端都能看见」这一条性质。**本脚本不联网、不订阅 watcher**。

**信封口径**（对齐 rx-mbt `rhop/`，不引 native 传输层）：
    {"v":1,"alg":"none","ct":base64(明文)}                 ← RhopCipherNone
    {"v":1,"alg":"aes-256-gcm","ct":b64(iv):b64(tag):b64(ct)}   ← Aes256GcmCipher
    KDF = PBKDF2-HMAC-SHA256(password, salt="rx-mbt-rhop-salt-v1", 100000, 32)
明文是 rhop 应用包 JSON `{"id","source","kind","payload","at"}`（`RhopPacket::to_json_string`）。
本仓 `src/ops/ops_commissar.mbt` 走的同一条链（`RhopEnvelope::encode(1, "none", ct)`）⇒
桥产出的 `alg=none` 信封与 commissar 事件文件**同格式**，读取侧不必认识第二套结构。

**幂等**：`<root>/.crosspool_manifest.json` 记 `{文件名: sha256}`。已搬运过的文件**跳过**；
同名不同内容视为新文件（不会被旧 sha 挡住）。`--reset-manifest` 清空去重账（显式选择才有效）。

**为什么两个根用独立目录模拟异机**：本机 `wsl.exe` 存在但无可用发行版 ⇒ 用两个目录模拟
两台机器上的池；换真介质时把 `--a-root` / `--b-root` 指向 WSL 路径 / UNC 共享 / Git 工作树即可，
脚本对介质形态零假设（README `.fist-mbt/pool/README.md` §3.2/§4 同口径）。

子命令：
    send    --a-root DIR --out NAME.json [--alg none|aes-256-gcm] [--password P]
            从 JSON 载荷建 `.rhop` 写入 `<a-root>/outbox/`（端 A 写出）
    push    --a-root DIR --b-root DIR    A/outbox → B/inbox（单向）
    sync    --a-root DIR --b-root DIR    双向（A→B 后 B→A），各向只搬自己 outbox 的增量
    list    --a-root DIR [--side a|b]    列出某端的待搬/已收
    read    --b-root DIR [--dump]        解析 inbox 全部信封，回执式打印（含 `--dump` 出明文）
    verify  --b-root DIR                 只做完整性校验（checksum/JSON/信封字段），不改任何文件
    --selftest                          合成夹具自证（见文末「自检面」）

退出码：0 = 正常 / 1 = 操作失败（die）/ 2 = argparse 拒绝（未知旗标、缺参数）/
        4 = 工具自身异常或判据无法自证（**绝不冒用 1**）。
"""
import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROG = "crosspool_bridge.py"
REPO_ROOT = Path(__file__).resolve().parent.parent
SUBDIRS = ("inbox", "outbox", "archive")
MANIFEST_NAME = ".crosspool_manifest.json"
STATE_SUFFIXES = (".tmp", ".part", ".swp", "~")
ENVELOPE_KEYS = ("v", "alg", "ct")
GCM_SALT = b"rx-mbt-rhop-salt-v1"
GCM_ITERATIONS = 100000
GCM_KEY_LEN = 32
ALGS = ("none", "aes-256-gcm")


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------

def die(msg):
    print("[FATAL] %s" % msg, file=sys.stderr)
    sys.exit(1)


def now_ms():
    import time
    return int(time.time() * 1000)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def canonical_json(obj):
    """rx-mbt `json_canonical` 口径：sort_keys + ensure_ascii=False + 紧凑分隔符。"""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def read_text(path):
    with io.open(str(path), encoding="utf-8") as f:
        return f.read()


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = str(path) + ".tmp"
    with io.open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, str(path))


# --------------------------------------------------------------------------
# 密码臂：与 rx-mbt js/native 轨逐字节互操作
# --------------------------------------------------------------------------

def _load_crypto():
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.primitives import hashes
        return (AESGCM, PBKDF2HMAC, hashes)
    except ImportError:
        return None


def gcm_encrypt(password, plain):
    """PBKDF2(password) → AES-256-GCM，token = b64(iv):b64(tag):b64(ct)。

    与 `rx-mbt/rhop/rhop_js.mbt` 的 `ffi_aes_encrypt` 同参数、同 token 分段。
    依赖缺失时返回 None（调用方据此拒绝出数，绝不退回明文冒充加密）。
    """
    mod = _load_crypto()
    if mod is None:
        return None
    AESGCM, PBKDF2HMAC, hashes = mod
    key = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=GCM_KEY_LEN,
        salt=GCM_SALT, iterations=GCM_ITERATIONS,
    ).derive(password.encode("utf-8"))
    iv = os.urandom(12)
    aesgcm = AESGCM(key)
    blob = aesgcm.encrypt(iv, plain.encode("utf-8"), None)
    tag, ct = blob[-16:], blob[:-16]
    return ":".join([
        base64.b64encode(iv).decode("ascii"),
        base64.b64encode(tag).decode("ascii"),
        base64.b64encode(ct).decode("ascii"),
    ])


def gcm_decrypt(password, token):
    """`gcm_encrypt` 的逆。任何失败 → None（与 js 轨「decrypt 失败返回空」同语义）。"""
    mod = _load_crypto()
    if mod is None:
        return None
    parts = token.split(":")
    if len(parts) != 3:
        return None
    try:
        iv = base64.b64decode(parts[0], validate=True)
        tag = base64.b64decode(parts[1], validate=True)
        ct = base64.b64decode(parts[2], validate=True)
    except Exception:
        return None
    if len(iv) != 12 or len(tag) != 16:
        return None
    AESGCM, PBKDF2HMAC, hashes = mod
    key = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=GCM_KEY_LEN,
        salt=GCM_SALT, iterations=GCM_ITERATIONS,
    ).derive(password.encode("utf-8"))
    try:
        return AESGCM(key).decrypt(iv, ct + tag, None).decode("utf-8")
    except Exception:
        return None


# --------------------------------------------------------------------------
# 信封
# --------------------------------------------------------------------------

def encode_envelope(v, alg, ct):
    """rx-mbt `RhopEnvelope::encode` 的输出形状（转义走标准 JSON 转义器）。"""
    return json.dumps({"v": v, "alg": alg, "ct": ct}, ensure_ascii=False, separators=(",", ":"))


def packet_json(pid, source, kind, payload, at):
    """`RhopPacket::to_json_string` 的同构形状（字典序由 canonical_json 保证）。"""
    return canonical_json({
        "id": pid, "source": source, "kind": kind, "payload": payload, "at": int(at),
    })


def make_envelope(source, kind, payload, alg="none", password="", eid=None, at=None):
    at = now_ms() if at is None else int(at)
    eid = ("xpool-%d-%d" % (at, os.getpid())) if not eid else eid
    plain = packet_json(eid, source, kind, payload, at)
    if alg == "none":
        ct = base64.b64encode(plain.encode("utf-8")).decode("ascii")
    elif alg == "aes-256-gcm":
        ct = gcm_encrypt(password, plain)
        if ct is None:
            die("aes-256-gcm 需要 `cryptography`（未安装或不可导入）——拒绝退回明文冒充加密")
    else:
        die("未知 alg %r（已知：%s）" % (alg, " / ".join(ALGS)))
    return {"v": 1, "alg": alg, "ct": ct}, plain


def decode_envelope_text(text, password=""):
    """解析 `.rhop` 文本。返回 `(envelope_dict, plain_or_None, reason_or_None)`。"""
    try:
        obj = json.loads(text)
    except ValueError as exc:
        return None, None, "JSON 解析失败: %s" % exc
    if not isinstance(obj, dict):
        return None, None, "顶层必须是 JSON 对象"
    for key in ENVELOPE_KEYS:
        if key not in obj:
            return None, None, "信封缺少必填字段: %s" % key
    if obj["v"] != 1:
        return None, None, "不支持的信封版本 v=%r" % (obj["v"],)
    alg = obj["alg"]
    if alg == "none":
        try:
            plain = base64.b64decode(obj["ct"], validate=True).decode("utf-8")
        except Exception as exc:
            return obj, None, "ct base64 解码失败: %s" % exc
    elif alg == "aes-256-gcm":
        plain = gcm_decrypt(password, obj["ct"])
        if plain is None:
            return obj, None, "aes-256-gcm 解密失败（密码错 / token 坏 / 依赖缺失）"
    else:
        return obj, None, "不支持的 alg=%r（已知：%s）" % (alg, " / ".join(ALGS))
    return obj, plain, None


def parse_packet(plain):
    """明文 → rhop 应用包字典；坏则返回原因字符串。"""
    try:
        obj = json.loads(plain)
    except ValueError as exc:
        return None, "包 JSON 解析失败: %s" % exc
    if not isinstance(obj, dict):
        return None, "包顶层必须是 JSON 对象"
    for key in ("id", "source", "kind", "payload", "at"):
        if key not in obj:
            return None, "包缺少必填字段: %s" % key
    return obj, None


# --------------------------------------------------------------------------
# 池区
# --------------------------------------------------------------------------

def pool_root(base, side):
    root = Path(base) / "pool" / "messages" if Path(base).name != "messages" else Path(base)
    if not (root / "inbox").exists() and not (Path(base) / "pool").exists():
        die("介质根不像池根（缺 pool/messages/inbox）: %s" % base)
    for sub in SUBDIRS:
        (root / sub).mkdir(parents=True, exist_ok=True)
    return root


def envelope_files(root, sub):
    d = root / sub
    if not d.is_dir():
        return []
    out = []
    for name in sorted(os.listdir(str(d))):
        p = d / name
        if not p.is_file():
            continue
        if not name.endswith(".rhop"):
            continue
        if name.endswith(STATE_SUFFIXES):
            continue
        out.append(p)
    return out


def load_manifest(root):
    p = root / MANIFEST_NAME
    if not p.is_file():
        return {}
    try:
        data = json.loads(read_text(p))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def save_manifest(root, manifest):
    write_text(root / MANIFEST_NAME, canonical_json(manifest) + "\n")


# --------------------------------------------------------------------------
# 子命令实现
# --------------------------------------------------------------------------

def cmd_send(args):
    root = pool_root(args.a_root, "a")
    src = Path(args.out)
    if not src.is_file():
        die("载荷文件不存在: %s" % src)
    try:
        payload = json.loads(read_text(src))
    except ValueError as exc:
        die("载荷不是合法 JSON: %s（%s）" % (exc, src))
    if not isinstance(payload, dict):
        die("载荷必须是 JSON 对象（收到 %s）" % type(payload).__name__)
    env, _plain = make_envelope(
        args.source, args.kind, payload, alg=args.alg, password=args.password,
        eid=args.id, at=args.at,
    )
    name = args.name or ("xpool-%d.rhop" % now_ms())
    if not name.endswith(".rhop"):
        name += ".rhop"
    dst = root / "outbox" / name
    write_text(dst, encode_envelope(env["v"], env["alg"], env["ct"]) + "\n")
    print(json.dumps({
        "ok": True, "root": str(root), "submitted_to": "outbox", "file": name,
        "alg": env["alg"], "sha256": sha256_bytes(read_text(dst).encode("utf-8")),
    }, ensure_ascii=False))
    return 0


def _transfer(src_root, dst_root, dry_run=False):
    """src_root/outbox → dst_root/inbox。返回搬运清单（只含真实发生的动作）。"""
    moved, skipped_same = [], []
    dst_manifest = load_manifest(dst_root)
    for p in envelope_files(src_root, "outbox"):
        data = p.read_bytes()
        digest = sha256_bytes(data)
        rec = dst_manifest.get(p.name)
        if rec == digest:
            skipped_same.append(p.name)
            continue
        if rec is not None and rec != digest:
            # 同名不同内容 = 新文件；不覆盖旧账，按新名落盘（确定性后缀）
            alt = "%s.%s" % (p.stem, digest[:12])
            alt_name = alt + ".rhop"
            if dry_run:
                moved.append((p.name, alt_name, digest, "renamed"))
                continue
            target = dst_root / "inbox" / alt_name
            target.write_bytes(data)
            dst_manifest[alt_name] = digest
            moved.append((p.name, alt_name, digest, "renamed"))
            continue
        if dry_run:
            moved.append((p.name, p.name, digest, "copy"))
            continue
        target = dst_root / "inbox" / p.name
        target.write_bytes(data)
        dst_manifest[p.name] = digest
        moved.append((p.name, p.name, digest, "copy"))
    if moved and not dry_run:
        save_manifest(dst_root, dst_manifest)
    return {"moved": moved, "skipped_same": skipped_same}


def cmd_push(args):
    a = pool_root(args.a_root, "a")
    b = pool_root(args.b_root, "b")
    r = _transfer(a, b, dry_run=args.dry_run)
    print(json.dumps({
        "ok": True, "direction": "a->b", "a_root": str(a), "b_root": str(b),
        "dry_run": bool(args.dry_run), "moved": [m[0] for m in r["moved"]],
        "moved_as": [m[1] for m in r["moved"]],
        "moved_count": len(r["moved"]), "skipped_same": r["skipped_same"],
    }, ensure_ascii=False))
    return 0


def cmd_sync(args):
    a = pool_root(args.a_root, "a")
    b = pool_root(args.b_root, "b")
    ab = _transfer(a, b, dry_run=args.dry_run)
    ba = _transfer(b, a, dry_run=args.dry_run)
    print(json.dumps({
        "ok": True, "a_root": str(a), "b_root": str(b), "dry_run": bool(args.dry_run),
        "a_to_b": [m[0] for m in ab["moved"]],
        "b_to_a": [m[0] for m in ba["moved"]],
        "skipped_same": ab["skipped_same"] + ba["skipped_same"],
    }, ensure_ascii=False))
    return 0


def cmd_list(args):
    root = pool_root(args.a_root, "a")
    side = getattr(args, "side", "a") or "a"
    other = pool_root(args.b_root, "b") if args.b_root else None
    outbox = envelope_files(root, "outbox")
    inbox = envelope_files(root, "inbox")
    remote_outbox = envelope_files(other, "outbox") if other else []
    man = load_manifest(root)
    pending = [p.name for p in outbox if man.get(p.name) != sha256_bytes(p.read_bytes())]
    print(json.dumps({
        "ok": True, "root": str(root), "side": side,
        "outbox_total": len(outbox), "inbox_total": len(inbox),
        "remote_outbox_visible": len(remote_outbox),
        "pending_transfer": pending,
        "manifest_entries": len(man),
    }, ensure_ascii=False))
    return 0


def _scan_inbox(root, password, dump):
    rows, bad = [], []
    for p in envelope_files(root, "inbox"):
        raw = read_text(p)
        env, plain, reason = decode_envelope_text(raw, password=password)
        if env is None:
            bad.append({"file": p.name, "stage": "envelope", "reason": reason})
            continue
        pkt, preason = (None, reason) if plain is None else parse_packet(plain)
        if pkt is None:
            bad.append({"file": p.name, "stage": "packet", "reason": preason})
            continue
        rows.append({"file": p.name, "alg": env["alg"], "v": env["v"], "packet": pkt,
                     "plain": plain if dump else None})
    return rows, bad


def _single_root(args):
    """read/verify 的单根参数面：`--a-root`（与 push/sync 同族）优先，退回 `--root`。"""
    root = getattr(args, "a_root", None) or getattr(args, "root", None)
    if not root:
        die("缺少介质根：请给 --a-root DIR（或 --root DIR）")
    return pool_root(root, "a")


def cmd_read(args):
    root = _single_root(args)
    rows, bad = _scan_inbox(root, args.password, args.dump)
    print(json.dumps({
        "ok": True, "root": str(root), "read_from": "inbox",
        "count": len(rows), "bad": bad,
        "entries": [{"file": r["file"], "alg": r["alg"], "packet": r["packet"]}
                    for r in rows],
    }, ensure_ascii=False))
    return 0


def cmd_verify(args):
    root = _single_root(args)
    rows, bad = _scan_inbox(root, args.password, False)
    ok = not bad
    print(json.dumps({
        "ok": ok, "root": str(root), "verified": len(rows), "bad": bad,
        "note": "verify 只读校验，不改任何文件" if ok else "存在坏信封",
    }, ensure_ascii=False))
    return 0 if ok else 1


# --------------------------------------------------------------------------
# 自检面（合成夹具；含变异对照）
# --------------------------------------------------------------------------

def selftest():
    """`--selftest`：全程在系统临时目录自建沙箱，不碰真实池。

    格子分两组：
      **机制格**：往返 / 幂等 / GCM 互操作 / 坏件点名 / 双向隔离 / 归档不动 …
      **变异对照**：把被测机制改坏 ⇒ 对应断言必须翻转（判例-29/30：改坏的是代码行为）。
    退出码：0 = 全绿 / 4 = 尺子自己坏了（绝不冒用 1）。
    """
    fails = []

    def cell(name, cond, detail=""):
        if cond:
            print("  ok   %s" % name)
        else:
            print("  FAIL %s  %s" % (name, detail))
            fails.append(name)

    def sandbox(tag):
        base = Path(tempfile.mkdtemp(prefix="xpool-selftest-%s-" % tag))
        for side in ("a", "b"):
            for sub in SUBDIRS:
                (base / side / "pool" / "messages" / sub).mkdir(parents=True)
        return base

    def run(argv):
        """跑一次 main()，返回 (rc, stdout)。"""
        buf = io.StringIO()
        rc = 0
        try:
            with redirect_stdout(buf):
                rc = main(argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
        except Exception as exc:  # 工具自身异常 → 4 号档
            print("  [EXC] %r" % (exc,))
            return 4, buf.getvalue()
        return rc, buf.getvalue()

    print("== crosspool_bridge --selftest ==")

    # ---- 机制格 ----
    base = sandbox("mech")
    a, b = base / "a", base / "b"
    payload_file = base / "payload.json"
    write_text(payload_file, canonical_json({"cmd": "jump.probe", "ok": True, "重试": 2}))

    rc, out = run(["send", "--a-root", str(a), "--out", str(payload_file),
                   "--source", "machine-a", "--kind", "event"])
    cell("M1-send-writes-outbox", rc == 0 and envelope_files(pool_root(a, "a"), "outbox"),
         "rc=%s out=%s" % (rc, out.strip()[:120]))
    sent = envelope_files(pool_root(a, "a"), "outbox")
    raw = read_text(sent[0]) if sent else ""
    env, plain, reason = decode_envelope_text(raw)
    cell("M2-envelope-shape", env is not None and env.get("v") == 1 and env.get("alg") == "none"
         and set(env.keys()) == set(ENVELOPE_KEYS), "env=%r reason=%r" % (env, reason))
    pkt = json.loads(plain) if plain else {}
    cell("M3-payload-roundtrip", pkt.get("payload") == {"cmd": "jump.probe", "ok": True, "重试": 2},
         "pkt=%r" % (pkt,))

    rc, out = run(["push", "--a-root", str(a), "--b-root", str(b)])
    bfiles = envelope_files(pool_root(b, "b"), "inbox")
    cell("M4-push-delivers", rc == 0 and [p.name for p in bfiles] == [sent[0].name],
         "rc=%s files=%r" % (rc, [p.name for p in bfiles]))
    cell("M5-push-idempotent",
         read_text(bfiles[0]) == raw if bfiles else False)
    rc, out = run(["push", "--a-root", str(a), "--b-root", str(b)])
    cell("M6-second-push-skips",
         rc == 0 and '"moved_count": 0' in out, "out=%s" % out.strip()[:160])

    # 反向隔离：b 的 outbox 是空的，sync 不该把 a→b 已经搬过去的又搬回来
    rc, out = run(["sync", "--a-root", str(a), "--b-root", str(b)])
    cell("M7-sync-no-backflow",
         rc == 0 and '"a_to_b": []' in out and '"b_to_a": []' in out,
         "out=%s" % out.strip()[:200])

    rc, out = run(["read", "--a-root", str(b), "--dump"])
    cell("M8-read-parses", rc == 0 and '"count": 1' in out and '"packet"' in out,
         "rc=%s out=%s" % (rc, out.strip()[:200]))

    rc, out = run(["verify", "--a-root", str(b)])
    cell("M9-verify-green", rc == 0 and '"ok": true' in out, "rc=%s out=%s" % (rc, out.strip()[:160]))

    # 坏信封必须被点名而不是静默跳过
    broken = pool_root(b, "b") / "inbox" / "broken.rhop"
    write_text(broken, "{\"v\":1,\"alg\":\"none\",\"ct\":\"!!!not-base64!!!\"}")
    rc, out = run(["verify", "--a-root", str(b)])
    cell("M10-bad-named-not-swallowed", rc == 1 and "broken.rhop" in out,
         "rc=%s out=%s" % (rc, out.strip()[:200]))

    # 归档区不受搬运影响
    arch = pool_root(a, "a") / "archive"
    write_text(arch / "kept.rhop", "placeholder\n")
    rc, out = run(["push", "--a-root", str(a), "--b-root", str(b)])
    cell("M11-archive-untouched", (arch / "kept.rhop").is_file(),
         "archive 文件被搬走/删除")

    # GCM：cryptography 在场时往返必须成立
    base2 = sandbox("gcm")
    a2, b2 = base2 / "a", base2 / "b"
    pf2 = base2 / "p.json"
    write_text(pf2, canonical_json({"secret": "中文密文负载"}))
    rc, out = run(["send", "--a-root", str(a2), "--out", str(pf2), "--source", "a",
                   "--kind", "command", "--alg", "aes-256-gcm", "--password", "pw-1"])
    if _load_crypto() is None:
        cell("M12-gcm-refuses-without-dep", rc == 1 and "cryptography" in out,
             "rc=%s out=%s" % (rc, out.strip()[:160]))
    else:
        rc2, out2 = run(["push", "--a-root", str(a2), "--b-root", str(b2)])
        rc3, out3 = run(["read", "--a-root", str(b2), "--dump", "--password", "pw-1"])
        rc4, out4 = run(["verify", "--a-root", str(b2), "--password", "pw-1"])
        cell("M12-gcm-roundtrip", rc == 0 and rc2 == 0 and rc3 == 0 and '"count": 1' in out3
             and "中文密文负载" in out3, "rc=%s/%s/%s out=%s" % (rc, rc2, rc3, out3.strip()[:200]))
        cell("M13-gcm-wrong-password-fails",
             run(["verify", "--a-root", str(b2), "--password", "wrong"])[0] == 1,
             "错密码必须判红")

    # ---- 变异对照（判例-29/30：改坏的是代码行为）----
    # V1：把幂等比较改坏（不再比对 sha）⇒ 第二次 push 必须仍报 moved_count 0 之外的行为翻转
    orig_transfer = globals()["_transfer"]

    def transfer_no_dedup(src_root, dst_root, dry_run=False):
        """变异体：忽略 manifest，每次都复制。"""
        moved = []
        for p in envelope_files(src_root, "outbox"):
            if dry_run:
                moved.append((p.name, p.name, "-", "copy"))
                continue
            data = p.read_bytes()
            target = dst_root / "inbox" / p.name
            target.write_bytes(data)
            moved.append((p.name, p.name, sha256_bytes(data), "copy"))
        return {"moved": moved, "skipped_same": [], "skipped_changed": [], "failed": []}

    base3 = sandbox("mut")
    a3, b3 = base3 / "a", base3 / "b"
    pf3 = base3 / "p.json"
    write_text(pf3, canonical_json({"x": 1}))
    run(["send", "--a-root", str(a3), "--out", str(pf3)])
    globals()["_transfer"] = transfer_no_dedup
    try:
        rc_a, _ = run(["push", "--a-root", str(a3), "--b-root", str(b3)])
        rc_b, out_b = run(["push", "--a-root", str(a3), "--b-root", str(b3)])
    finally:
        globals()["_transfer"] = orig_transfer
    cell("V1-dedup-guard-bites", rc_a == 0 and rc_b == 0 and '"moved_count": 1' in out_b,
         "变异后第二发应重新搬运（说明常态那发 0 不是恒真）out=%s" % out_b.strip()[:160])

    # V2：把解码链的 base64 严格校验去掉 ⇒ 坏 ct 必须能读出（行为翻转）
    import base64 as _b64

    orig_b64decode = _b64.b64decode

    def lax_b64decode(s, *a, **kw):
        kw.pop("validate", None)
        return orig_b64decode(s, *a, **kw)

    _b64.b64decode = lax_b64decode
    try:
        _, _, lax_reason = decode_envelope_text("{\"v\":1,\"alg\":\"none\",\"ct\":\"!!!\"}")
    finally:
        _b64.b64decode = orig_b64decode
    _, _, strict_reason = decode_envelope_text("{\"v\":1,\"alg\":\"none\",\"ct\":\"!!!\"}")
    cell("V2-strict-b64-bites", strict_reason is not None and lax_reason is None,
         "strict=%r lax=%r" % (strict_reason, lax_reason))

    # V3：拒绝未知 alg（常态必须拒；变异成放行即翻转）
    env_bad, _, reason_bad = decode_envelope_text("{\"v\":1,\"alg\":\"rot13\",\"ct\":\"abc\"}")
    cell("V3-unknown-alg-rejected", env_bad is not None and reason_bad is not None,
         "reason=%r" % (reason_bad,))

    print("--")
    if fails:
        print("SELFTEST FAILED (%d): %s" % (len(fails), ", ".join(fails)))
        return 4
    print("SELFTEST OK")
    return 0


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser():
    ap = argparse.ArgumentParser(prog=PROG, description="跨机两池 shared-path 搬运（T-XPOOL-1）")
    ap.add_argument("--selftest", action="store_true", help="合成夹具自证（不碰真实池）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_roots(p, need_b=True):
        p.add_argument("--a-root", required=True, help="端 A 介质根（含 pool/messages/）")
        if need_b:
            p.add_argument("--b-root", required=True, help="端 B 介质根（含 pool/messages/）")

    def add_a_root(p):
        p.add_argument("--a-root", required=True, help="介质根（含 pool/messages/）")

    p = sub.add_parser("send", help="从 JSON 载荷建 .rhop 写入 A/outbox")
    add_a_root(p)
    p.add_argument("--out", required=True, help="载荷 JSON 文件")
    p.add_argument("--name", help="目标文件名（缺省 xpool-<ms>.rhop）")
    p.add_argument("--source", default="crosspool", help="发送方标识")
    p.add_argument("--kind", default="event", help="rhop 消息类型")
    p.add_argument("--id", help="显式指定信封 id（缺省自动生成）")
    p.add_argument("--at", type=int, help="显式 epoch ms（缺省当前时刻）")
    p.add_argument("--alg", choices=list(ALGS), default="none")
    p.add_argument("--password", default="", help="aes-256-gcm 口令")

    p = sub.add_parser("push", help="A/outbox → B/inbox")
    add_roots(p)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("sync", help="双向增量同步")
    add_roots(p)
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("list", help="列出池区状态")
    p.add_argument("--a-root", required=True)
    p.add_argument("--b-root")
    p.add_argument("--side", default="a", choices=["a", "b"])

    p = sub.add_parser("read", help="解析 inbox 全部信封")
    add_a_root(p)
    p.add_argument("--password", default="")
    p.add_argument("--dump", action="store_true", help="同时回显明文（调试用）")

    p = sub.add_parser("verify", help="只读完整性校验")
    add_a_root(p)
    p.add_argument("--password", default="")
    return ap


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    # `--selftest` 是顶层模式旗标，必须先剥出来再交给 argparse ——
    # 否则 `subparsers(required=True)` 会先因缺子命令回 rc=2，自检面永远进不去
    # （自检开关拼错 = 静默失去自检的同族：这里连拼对都进不去）。
    rest, selftest_only = [], False
    for arg in argv:
        if arg == "--selftest":
            selftest_only = True
        else:
            rest.append(arg)
    if selftest_only:
        if rest:
            print("[FATAL] --selftest 不接受其余参数（收到：%s）" % " ".join(rest),
                  file=sys.stderr)
            return 2
        return selftest()
    ap = build_parser()
    args = ap.parse_args(rest)  # 未知旗标 / 缺参数 ⇒ rc=2（argparse 天生拒绝）
    if getattr(args, "selftest", False):
        return selftest()
    handlers = {
        "send": cmd_send, "push": cmd_push, "sync": cmd_sync,
        "list": cmd_list, "read": cmd_read, "verify": cmd_verify,
    }
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
