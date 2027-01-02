#!/usr/bin/env python3
"""e2e_web_agent_pool —— fist-web-agent 联系层（池 vs 直连）黑盒判据（T-XPOOL-2）

**验什么**：Go 单二进制在两种模式下都能真投递/真读回；池臂按「写 outbox → 介质搬运 →
读 inbox」的完整语义走（不是同目录自问自答），且 Go 加密的 .rhop 能被
`crosspool_bridge.py` 用同一 KDF/token 口径解开 —— 这是「不新造第二套协议」的实测证据。

  G1 /contact/status：--pool-mode=pool ⇒ pool；缺省 auto 无池根 ⇒ direct（配置项驱动）
  G2 pool 臂 none：A/outbox 落盘 → crosspool_bridge push A→B → B 读回同一包
  G3 pool 臂 aes-256-gcm：A 写出 → bridge push → bridge 用同一口令解出明文（跨实现）
                        + 错口令被拒(rc=1) + B 实例读回明文
  G4 direct 臂：send 写 commissar/events → read 读回；事件文件与 rhop v1 信封同形状
  G5 坏信封点名：手放坏 .rhop ⇒ read 的 bad 里出现文件名（不静默吞）
  G6 通道未砍：/health + /mcp tools/list 加了池配置后仍原样可用
  G7 发送面鉴权：/contact/send 无 key / 伪 key ⇒ 401

用法：python scripts/blackbox/e2e_web_agent_pool.py [--bin EXE] [--keep]
退出码：0 全绿 / 1 有断言失败 / 3 缺二进制或缺 cryptography（拒绝出数，绝不报绿）。
"""
import argparse
import importlib.util
import io
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent.parent  # scripts/blackbox/ → 仓根
BRIDGE = ROOT / "scripts" / "crosspool_bridge.py"
PW = "cross-pw-1"


def req_json(method: str, url: str, payload=None, timeout: float = 10.0,
             headers: dict | None = None):
    h = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode() or "{}")


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def load_bridge():
    spec = importlib.util.spec_from_file_location("_crosspool_bridge", str(BRIDGE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bridge(argv: list[str]) -> tuple[int, str]:
    buf = io.StringIO()
    rc = 0
    try:
        with redirect_stdout(buf):
            rc = br.main(argv)
    except SystemExit as exc:
        rc = int(exc.code or 0)
    return rc, buf.getvalue()


br = None  # 由 main() 注入（模块级加载，供 bridge() 使用）


def start_bin(binp: Path, port: int, api_key: str, extra: list[str]) -> subprocess.Popen:
    return subprocess.Popen(
        [str(binp), "--bind", f"127.0.0.1:{port}", "--api-key", api_key, *extra],
        cwd=str(binp.parent), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def wait_health(base: str, tries: int = 40) -> int:
    for _ in range(tries):
        time.sleep(0.25)
        try:
            code, _ = req_json("GET", f"{base}/health")
            if code == 200:
                return code
        except Exception:
            continue
    return 0


def main() -> None:
    global br
    ap = argparse.ArgumentParser(prog="e2e_web_agent_pool.py")
    ap.add_argument("--bin", default=str(ROOT / "services" / "fist-web-agent" / "fist-web-agent.exe"))
    ap.add_argument("--keep", action="store_true", help="保留沙箱目录（调试用）")
    args = ap.parse_args()

    binp = Path(args.bin)
    br = load_bridge()
    if br._load_crypto() is None:
        print("SKIPPED(rc=3): 缺 cryptography —— GCM 臂无从互操作，拒绝出数")
        sys.exit(3)
    if not binp.is_file():
        print(f"SKIPPED(rc=3): 缺二进制 {binp}（先 go build -o services/fist-web-agent/fist-web-agent.exe .）")
        sys.exit(3)

    api_key = "pool-e2e-key-00000000000000000000"  # 测试自生成，非真实凭据
    sandbox = Path(tempfile.mkdtemp(prefix="e2e-web-agent-pool-"))
    root_a = sandbox / "projA"
    root_b = sandbox / "projB"
    comm_root = sandbox / "commissarA"
    for root in (root_a, root_b):
        for sub in ("inbox", "outbox", "archive"):
            (root / "pool" / "messages" / sub).mkdir(parents=True)

    fails = []

    def cell(name, cond, detail=""):
        print(("  ok   " if cond else "  FAIL ") + name + (("  " + detail) if detail and not cond else ""))
        if not cond:
            fails.append(name)

    procs = []
    try:
        # ---- G1 模式解析（配置驱动）----
        port = free_port()
        base_a = f"http://127.0.0.1:{port}"
        procs.append(start_bin(binp, port, api_key,
                               ["--pool-mode", "pool", "--pool-root", str(root_a),
                                "--pool-password", PW, "--commissar-root", str(comm_root),
                                "--state-dir", str(sandbox / "stateA")]))
        cell("G0a-A-health-up", wait_health(base_a) == 200, "A 实例未起监听")
        code, body = req_json("GET", f"{base_a}/contact/status")
        cell("G1a-status-pool-mode", code == 200 and body.get("mode") == "pool",
             f"code={code} body={body}")

        alt_port = free_port()
        alt_base = f"http://127.0.0.1:{alt_port}"
        procs.append(start_bin(binp, alt_port, api_key,
                               ["--pool-root", str(sandbox / "nope"),
                                "--commissar-root", str(comm_root)]))
        cell("G0b-alt-health-up", wait_health(alt_base) == 200, "备用实例未起监听")
        code, body = req_json("GET", f"{alt_base}/contact/status")
        cell("G1b-auto-falls-back-to-direct", code == 200 and body.get("mode") == "direct",
             f"code={code} body={body}")

        hdr = {"X-API-Key": api_key}

        # ---- G2 pool 臂 none：完整池语义（outbox → 介质 → inbox）----
        code, body = req_json("POST", f"{base_a}/contact/send",
                              {"text": "pool-none-payload", "kind": "task", "source": "agent-a"},
                              headers=hdr)
        cell("G2a-send-200", code == 200 and body.get("ok") is True, f"code={code} body={body}")
        files = sorted((root_a / "pool" / "messages" / "outbox").glob("*.rhop"))
        cell("G2b-outbox-has-envelope", len(files) == 1, f"files={[f.name for f in files]}")
        code, body = req_json("GET", f"{base_a}/contact/read")
        cell("G2c-inbox-empty-before-push", code == 200 and body["result"]["count"] == 0,
             f"code={code} body={json.dumps(body, ensure_ascii=False)[:160]}")

        rc, out = bridge(["push", "--a-root", str(root_a), "--b-root", str(root_b)])
        cell("G2d-bridge-push-delivers", rc == 0 and '"moved_count": 1' in out,
             f"rc={rc} out={out.strip()[:160]}")

        port_b = free_port()
        base_b = f"http://127.0.0.1:{port_b}"
        procs.append(start_bin(binp, port_b, api_key,
                               ["--pool-mode", "pool", "--pool-root", str(root_b),
                                "--pool-password", PW, "--state-dir", str(sandbox / "stateB")]))
        cell("G0c-B-health-up", wait_health(base_b) == 200, "B 实例未起监听")
        code, body = req_json("GET", f"{base_b}/contact/read")
        texts = [e["packet"]["payload"].get("text") for e in body.get("result", {}).get("entries", [])]
        cell("G2e-B-reads-pushed-envelope", code == 200 and "pool-none-payload" in texts,
             f"code={code} entries={texts}")

        # ---- G3 pool 臂 aes-256-gcm：跨实现互操作 ----
        code, body = req_json("POST", f"{base_a}/contact/send",
                              {"text": "gcm-cross-impl", "kind": "message", "alg": "aes-256-gcm"},
                              headers=hdr)
        cell("G3a-go-gcm-sent", code == 200 and body.get("ok") is True, f"code={code} body={body}")
        gcm_files = [f for f in sorted((root_a / "pool" / "messages" / "outbox").glob("*.rhop"))
                     if '"alg":"aes-256-gcm"' in f.read_text(encoding="utf-8")]
        cell("G3b-gcm-envelope-on-disk", len(gcm_files) == 1, f"files={[f.name for f in gcm_files]}")
        rc, out = bridge(["push", "--a-root", str(root_a), "--b-root", str(root_b)])
        rc_all, out_read = bridge(["read", "--a-root", str(root_b), "--dump", "--password", PW])
        cell("G3c-python-bridge-decrypts-go-envelope",
             rc_all == 0 and "gcm-cross-impl" in out_read,
             f"rc={rc_all} out={out_read[:200]}")
        rc_wrong, out_wrong = bridge(["verify", "--a-root", str(root_b), "--password", "wrong"])
        cell("G3d-wrong-password-rejected", rc_wrong == 1, f"rc={rc_wrong} out={out_wrong[:160]}")
        code, body = req_json("GET", f"{base_b}/contact/read?password={PW}")
        texts = [e["packet"]["payload"].get("text") for e in body.get("result", {}).get("entries", [])]
        cell("G3e-B-reads-own-gcm", code == 200 and "gcm-cross-impl" in texts,
             f"code={code} entries={texts}")

        # ---- G4 direct 臂（直连路径，未砍）----
        dport = free_port()
        dbase = f"http://127.0.0.1:{dport}"
        procs.append(start_bin(binp, dport, api_key,
                               ["--pool-mode", "direct", "--commissar-root", str(comm_root),
                                "--state-dir", str(sandbox / "stateD")]))
        cell("G0d-direct-health-up", wait_health(dbase) == 200, "直连实例未起监听")
        code, body = req_json("POST", f"{dbase}/contact/send",
                              {"text": "direct-payload", "kind": "message", "target": "T-XPOOL-2"},
                              headers=hdr)
        cell("G4a-direct-send", code == 200 and "commissar/events" in json.dumps(body),
             f"code={code} body={body}")
        ev = sorted((comm_root / "events").glob("*.rhop"))
        cell("G4b-commissar-event-on-disk", len(ev) == 1, f"files={[f.name for f in ev]}")
        code, body = req_json("GET", f"{dbase}/contact/read")
        texts = [e["packet"]["payload"].get("text") for e in body.get("result", {}).get("entries", [])]
        cell("G4c-direct-read", code == 200 and "direct-payload" in texts,
             f"code={code} entries={texts}")
        if ev:
            env, plain, reason = br.decode_envelope_text(ev[0].read_text(encoding="utf-8"))
            pkt = json.loads(plain) if plain else {}
            cell("G4d-direct-envelope-is-rhop-v1",
                 env is not None and env.get("v") == 1 and env.get("alg") == "none"
                 and pkt.get("source") == "commissar-send"
                 and pkt.get("payload", {}).get("text") == "direct-payload",
                 f"env={env} reason={reason} pkt={pkt}")

        # ---- G5 坏信封点名 ----
        inbox = root_a / "pool" / "messages" / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        (inbox / "broken.rhop").write_text('{"v":1,"alg":"none","ct":"!!!not-base64!!!"}\n',
                                           encoding="utf-8")
        code, body = req_json("GET", f"{base_a}/contact/read")
        names = [b.get("file") for b in body.get("result", {}).get("bad", [])]
        cell("G5-bad-named-not-swallowed", "broken.rhop" in names,
             f"bad={names} body={json.dumps(body, ensure_ascii=False)[:200]}")

        # ---- G6 通道未砍 ----
        code, body = req_json("GET", f"{base_a}/health")
        cell("G6a-health-intact", code == 200 and body.get("alive") is True, f"code={code} body={body}")
        code, body = req_json("POST", f"{base_a}/mcp", {"jsonrpc": "2.0", "id": 9, "method": "tools/list"},
                              headers=hdr)
        cell("G6b-mcp-intact", code == 200 and "echo" in [t["name"] for t in body["result"]["tools"]],
             f"code={code} body={json.dumps(body)[:200]}")

        # ---- G7 新增端点不得绕过鉴权 ----
        code, _ = req_json("POST", f"{base_a}/contact/send", {"text": "no-key"})
        cell("G7a-send-requires-api-key", code == 401, f"code={code}")
        code, _ = req_json("POST", f"{base_a}/contact/send", {"text": "bad"},
                           headers={"X-API-Key": "wrong"})
        cell("G7b-wrong-key-rejected", code == 401, f"code={code}")
    finally:
        for p in procs:
            p.kill()
        if not args.keep:
            shutil.rmtree(sandbox, ignore_errors=True)
        else:
            print(f"[sandbox] {sandbox}")

    print("--")
    if fails:
        print(f"FAILED ({len(fails)}): {', '.join(fails)}")
        sys.exit(1)
    print("ALL PASS：fist-web-agent 联系层判据 G1-G7 全绿")
    sys.exit(0)


if __name__ == "__main__":
    main()
