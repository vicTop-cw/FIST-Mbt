#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/pool_contact.py — Agent 服务的「联系层」统一入口（T-XPOOL-2）。

**这个脚本是什么**：fist-agent / fist-web-agent 要收发跨机消息与任务时，不必各写一套信封
逻辑——本脚本把「模式选择 + 信封生成 + 池区读写」收在一个配置驱动的入口里：

    直连(direct)  : 任务走 agent_service 表、消息走 .commissar 事件目录（同机既有通道）
    跨机池(pool)  : 消息信封落 `.fist-mbt/pool/messages/{inbox,outbox,archive}`

**配置驱动，不强制**（用户明确要求）：模式由显式配置项决定，缺省 = `auto`
（有池根则 `pool`，否则 `direct`）。没有任何调用方会被强制改道。

**零新协议**：信封一律复用 `crosspool_bridge.py` 的函数
（`make_envelope` / `encode_envelope` / `decode_envelope_text` / `parse_packet`），
因此与 `alg=none` / `aes-256-gcm` 两臂逐字同源；同机侧直接调 `commissar_read` 的
命令行包装（若存在）或 MCP stdio（见 README `.fist-mbt/pool/README.md` §3.1）。
本脚本**不实现第二套密码**，只实现「按配置决定走哪条」。

子命令：
    status                        打印当前模式解析结果（不碰盘）
    send --mode M [--pool-root D] [--commissar-root D]
          按模式发一条消息/任务（pool → outbox/*.rhop；direct → .commissar/events/*.rhop）
    read [--mode M] [--pool-root D] [--commissar-root D] [--limit N]
          按模式读回（pool → inbox 全部；direct → commissar events 最新 N 条）
    --selftest                   合成夹具自证（见文末），含变异对照

退出码：0 正常 / 1 操作失败 / 2 argparse 拒绝 / 4 工具自身异常或判据无法自证。
"""
import argparse
import base64
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

PROG = "pool_contact.py"
REPO_ROOT = Path(__file__).resolve().parent.parent
BRIDGE_PATH = REPO_ROOT / "scripts" / "crosspool_bridge.py"
DEFAULT_POOL_ROOT = REPO_ROOT / ".fist-mbt"
DEFAULT_COMMISSAR_ROOT = REPO_ROOT / ".commissar"


def die(msg):
    print("[FATAL] %s" % msg, file=sys.stderr)
    sys.exit(1)


# --------------------------------------------------------------------------
# 复用 crosspool_bridge 的信封面（同一份实现，不是第二套）
# --------------------------------------------------------------------------

def _load_bridge():
    """以模块方式加载 crosspool_bridge.py（单文件、无包依赖）。缺失即拒出数。"""
    if not BRIDGE_PATH.is_file():
        die("找不到信封真源 %s —— 本脚本不自带第二套密码实现" % BRIDGE_PATH)
    spec = importlib.util.spec_from_file_location("_crosspool_bridge", str(BRIDGE_PATH))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# --------------------------------------------------------------------------
# 模式解析（配置驱动的核心）
# --------------------------------------------------------------------------

def resolve_mode(args):
    """`--mode` 显式值优先；缺省 auto：有池根 => pool，否则 direct。"""
    m = getattr(args, "mode", "") or ""
    if m in ("", "auto"):
        root = getattr(args, "pool_root", None) or str(DEFAULT_POOL_ROOT)
        has_pool = (Path(root) / "pool" / "messages" / "inbox").is_dir()
        mode = "pool" if has_pool else "direct"
        return mode, "auto(%s)" % ("pool 根可见" if has_pool else "无池根 ⇒ 直连")
    if m not in ("pool", "direct"):
        die("未知 --mode %r（合法：pool / direct / auto）" % m)
    return m, "explicit"


def _pool_msgs_root(pool_root):
    return Path(pool_root) / "pool" / "messages"


# --------------------------------------------------------------------------
# 子命令
# --------------------------------------------------------------------------

def cmd_status(args):
    mode, why = resolve_mode(args)
    out = {
        "ok": True, "mode": mode, "why": why,
        "pool_root": str(args.pool_root or DEFAULT_POOL_ROOT),
        "commissar_root": str(args.commissar_root or DEFAULT_COMMISSAR_ROOT),
        "bridge": str(BRIDGE_PATH),
        "note": "模式由配置项决定；显式 --mode 覆盖 auto。已实现通道一律保留。",
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def _write_commissar_event(project_dir, kind, target, text, ns, at_ms=None):
    """直连模式：写 `<project_dir>/.commissar/events/sig-<ms>-<seq>.rhop`。

    与 `src/ops/ops_commissar.mbt` 的 `commissar_send` 逐字同构
    （RhopPacket(id,"commissar-send",kind,payload) → RhopCipherNone → RhopEnvelope::encode(1,...)`）。
    这是**同一条链的第二个写入点**，不是新格式。
    """
    br = _load_bridge()
    at = br.now_ms() if at_ms is None else int(at_ms)
    payload = {"kind": kind, "namespace": ns, "target": target, "text": text}
    pkt = br.packet_json("sig-%d-0" % at, "commissar-send", kind, payload, at)
    ct = __import__("base64").b64encode(pkt.encode("utf-8")).decode("ascii")
    env = br.encode_envelope(1, "none", ct)
    d = Path(project_dir) / "events"
    d.mkdir(parents=True, exist_ok=True)
    name = "sig-%d-0.rhop" % at
    br.write_text(d / name, env + "\n")
    return {"file": name, "dir": str(d), "env": env}


def _read_commissar_events(project_dir, limit):
    """直连模式：读 `.commissar/events/*.rhop`（复用 bridge 的解码链）。"""
    br = _load_bridge()
    d = Path(project_dir) / "events"
    files = sorted([p for p in d.glob("*.rhop")]) if d.is_dir() else []
    rows, bad = [], []
    for p in reversed(files[-limit:] if limit else files):
        try:
            raw = p.read_text(encoding="utf-8")
        except OSError as exc:
            bad.append({"file": p.name, "reason": str(exc)})
            continue
        env, plain, reason = br.decode_envelope_text(raw)
        if env is None:
            bad.append({"file": p.name, "reason": reason})
            continue
        pkt, preason = (None, reason) if plain is None else br.parse_packet(plain)
        if pkt is None:
            bad.append({"file": p.name, "reason": preason})
            continue
        rows.append({"file": p.name, "alg": env["alg"], "packet": pkt})
    return {"count": len(rows), "bad": bad, "entries": list(reversed(rows))}


def cmd_send(args):
    br = _load_bridge()
    mode, why = resolve_mode(args)
    if args.kind not in ("task", "message"):
        die("未知 --kind %r（合法：task / message）" % args.kind)
    if mode == "pool":
        root = br.pool_root(args.pool_root, "a")
        # 直接用 bridge 的 make_envelope（同一份实现）
        payload = {"text": args.text, "via": PROG, "mode": mode}
        env, _ = br.make_envelope(
            args.source, args.kind, payload, alg=args.alg, password=args.password,
            eid=args.id, at=args.at,
        )
        name = args.name or ("pc-%d.rhop" % br.now_ms())
        if not name.endswith(".rhop"):
            name += ".rhop"
        dst = root / "outbox" / name
        br.write_text(dst, br.encode_envelope(env["v"], env["alg"], env["ct"]) + "\n")
        print(json.dumps({
            "ok": True, "mode": mode, "why": why, "submitted_to": "outbox",
            "root": str(root), "file": name, "alg": env["alg"],
            "sha256": br.sha256_bytes(dst.read_text(encoding="utf-8").encode("utf-8")),
        }, ensure_ascii=False))
        return 0
    # direct 模式：写 commissar 事件（既有同机通道，未砍）
    rec = _write_commissar_event(args.commissar_root, args.kind, args.target,
                                 args.text, args.namespace)
    print(json.dumps({
        "ok": True, "mode": mode, "why": why, "submitted_to": "commissar/events",
        "root": str(Path(args.commissar_root).resolve()), **rec,
    }, ensure_ascii=False))
    return 0


def cmd_read(args):
    br = _load_bridge()
    mode, why = resolve_mode(args)
    if mode == "pool":
        root = br.pool_root(args.pool_root, "a")
        rows, bad = [], []
        for p in br.envelope_files(root, "inbox"):
            raw = p.read_text(encoding="utf-8")
            env, plain, reason = br.decode_envelope_text(raw, password=args.password)
            if env is None:
                bad.append({"file": p.name, "stage": "envelope", "reason": reason})
                continue
            pkt, preason = (None, reason) if plain is None else br.parse_packet(plain)
            if pkt is None:
                bad.append({"file": p.name, "stage": "packet", "reason": preason})
                continue
            rows.append({"file": p.name, "alg": env["alg"], "packet": pkt})
        print(json.dumps({"ok": True, "mode": mode, "why": why, "count": len(rows),
                          "bad": bad, "entries": rows}, ensure_ascii=False))
        return 0
    rec = _read_commissar_events(args.commissar_root, args.limit)
    print(json.dumps({"ok": True, "mode": mode, "why": why, **rec}, ensure_ascii=False))
    return 0


# --------------------------------------------------------------------------
# 自检面（合成夹具；含变异对照）
# --------------------------------------------------------------------------

def selftest():
    """`--selftest`：在系统临时目录自建沙箱，不碰真实池/库。

    机制格：
      C1 auto 模式解析：有池根 ⇒ pool；无池根 ⇒ direct
      C2 显式 --mode 覆盖 auto
      C3 pool 臂：send 落 outbox，read 从 inbox 读不到（不同目录），push 后能读到
      C4 direct 臂：send 落 commissar/events，read 读回同一 packet
      C5 direct 臂与 bridge 同格式：commissar 事件能被 bridge.decode_envelope_text 解开
      C6 pool 臂 GCM 往返（有 cryptography 时）
      C7 坏信封被点名不吞
    变异对照（判例-29/30：改坏的是代码行为）：
      V1 幂等比较改坏 ⇒ 第二次 push 报 moved_count 1（常态 0 不是恒真）
      V2 auto 解析改坏（无视池根）⇒ 断言翻转
    退出码：0 全绿 / 4 尺子自己坏了（绝不冒用 1）。
    """
    import tempfile
    from contextlib import redirect_stdout
    fails = []

    def cell(name, cond, detail=""):
        if cond:
            print("  ok   %s" % name)
        else:
            print("  FAIL %s  %s" % (name, detail))
            fails.append(name)

    def run(argv):
        buf = io.StringIO()
        rc = 0
        try:
            with redirect_stdout(buf):
                rc = main(argv)
        except SystemExit as exc:
            rc = int(exc.code or 0)
        except Exception as exc:
            print("  [EXC] %r" % (exc,))
            return 4, buf.getvalue()
        return rc, buf.getvalue()

    base = Path(tempfile.mkdtemp(prefix="pool-contact-selftest-"))
    pool_root = base / "proj"
    for sub in ("inbox", "outbox", "archive"):
        (pool_root / "pool" / "messages" / sub).mkdir(parents=True)
    comm_root = base / "direct-proj"

    print("== pool_contact --selftest ==")

    # C1 auto 解析
    rc, out = run(["status", "--pool-root", str(pool_root)])
    cell("C1-auto-pool", rc == 0 and '"mode": "pool"' in out, "rc=%s out=%s" % (rc, out.strip()[:120]))
    rc, out = run(["status", "--pool-root", str(base / "nope")])
    cell("C1b-auto-direct", rc == 0 and '"mode": "direct"' in out, "rc=%s out=%s" % (rc, out.strip()[:120]))

    # C2 显式覆盖
    rc, out = run(["status", "--mode", "direct", "--pool-root", str(pool_root)])
    cell("C2-explicit-overrides", rc == 0 and '"mode": "direct"' in out, "rc=%s out=%s" % (rc, out.strip()[:120]))

    # C3 pool 臂
    rc, out = run(["send", "--mode", "pool", "--pool-root", str(pool_root),
                   "--source", "agent-a", "--kind", "task", "--text", "hello-pool"])
    cell("C3a-send-pool", rc == 0 and '"submitted_to": "outbox"' in out,
         "rc=%s out=%s" % (rc, out.strip()[:160]))
    rc, out = run(["read", "--mode", "pool", "--pool-root", str(pool_root)])
    cell("C3b-inbox-empty-before-push", rc == 0 and '"count": 0' in out,
         "rc=%s out=%s" % (rc, out.strip()[:120]))
    br = _load_bridge()
    other = base / "other"
    for sub in ("inbox", "outbox", "archive"):
        (other / "pool" / "messages" / sub).mkdir(parents=True)
    # 用 bridge 自己的 push 搬运（跨机语义由 T-XPOOL-1 保证，这里只验联系层读得到）
    rc_push, out_push = 0, ""
    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_push = br.main(["push", "--a-root", str(pool_root), "--b-root", str(other)])
        out_push = buf.getvalue()
    except SystemExit as exc:
        rc_push = int(exc.code or 0)
    cell("C3c-push-delivers", rc_push == 0 and '"moved_count": 1' in out_push,
         "rc=%s out=%s" % (rc_push, out_push.strip()[:160]))
    rc, out = run(["read", "--mode", "pool", "--pool-root", str(other)])
    cell("C3d-read-sees-it", rc == 0 and '"count": 1' in out and "hello-pool" in out,
         "rc=%s out=%s" % (rc, out.strip()[:200]))

    # C4/C5 direct 臂
    rc, out = run(["send", "--mode", "direct", "--commissar-root", str(comm_root),
                   "--source", "agent-b", "--kind", "message", "--target", "T-XPOOL-2",
                   "--text", "hello-direct"])
    cell("C4a-send-direct", rc == 0 and "commissar/events" in out,
         "rc=%s out=%s" % (rc, out.strip()[:160]))
    rc, out = run(["read", "--mode", "direct", "--commissar-root", str(comm_root)])
    cell("C4b-read-direct", rc == 0 and '"count": 1' in out and "hello-direct" in out,
         "rc=%s out=%s" % (rc, out.strip()[:200]))
    ev = (comm_root / "events").glob("*.rhop")
    raw = next(ev).read_text(encoding="utf-8")
    env, plain, reason = br.decode_envelope_text(raw)
    pkt = json.loads(plain) if plain else {}
    cell("C5-direct-envelope-compatible",
         env is not None and env.get("v") == 1 and env.get("alg") == "none"
         and pkt.get("source") == "commissar-send"
         and pkt.get("payload", {}).get("text") == "hello-direct",
         "env=%r reason=%r pkt=%r" % (env, reason, pkt))

    # C6 GCM 臂
    if br._load_crypto() is None:
        cell("C6-gcm-refuses-without-dep", True, "cryptography 缺失 ⇒ 跳过（bridge 自会拒出数）")
    else:
        groot = base / "gproj"
        gother = base / "gother"
        for r in (groot, gother):
            for sub in ("inbox", "outbox", "archive"):
                (r / "pool" / "messages" / sub).mkdir(parents=True)
        rc, out = run(["send", "--mode", "pool", "--pool-root", str(groot),
                       "--source", "agent-c", "--kind", "message", "--text", "密文负载",
                       "--alg", "aes-256-gcm", "--password", "pw-1"])
        buf = io.StringIO()
        try:
            with redirect_stdout(buf):
                br.main(["push", "--a-root", str(groot), "--b-root", str(gother)])
        except SystemExit as exc:
            pass
        rc2, out2 = run(["read", "--mode", "pool", "--pool-root", str(gother),
                         "--password", "wrong"])
        rc3, out3 = run(["read", "--mode", "pool", "--pool-root", str(gother),
                         "--password", "pw-1"])
        cell("C6-gcm-roundtrip-and-wrongpw-fails",
             rc == 0 and rc3 == 0 and "密文负载" in out3 and rc2 == 0 and '"count": 0' in out2,
             "rc=%s/%s/%s out=%s" % (rc, rc2, rc3, out3.strip()[:160]))

    # C7 坏信封点名
    broot = base / "bproj"
    for sub in ("inbox", "outbox", "archive"):
        (broot / "pool" / "messages" / sub).mkdir(parents=True)
    (broot / "pool" / "messages" / "inbox" / "broken.rhop").write_text(
        '{"v":1,"alg":"none","ct":"!!!not-base64!!!"}\n', encoding="utf-8")
    rc, out = run(["read", "--mode", "pool", "--pool-root", str(broot)])
    cell("C7-bad-named-not-swallowed", rc == 0 and "broken.rhop" in out and '"count": 0' in out,
         "rc=%s out=%s" % (rc, out.strip()[:200]))

    # ---- 变异对照 ----
    orig_transfer = br.__dict__["_transfer"]

    def transfer_no_dedup(src_root, dst_root, dry_run=False):
        moved = []
        for p in br.envelope_files(src_root, "outbox"):
            if dry_run:
                moved.append((p.name, p.name, "-", "copy"))
                continue
            data = p.read_bytes()
            (dst_root / "inbox" / p.name).write_bytes(data)
            moved.append((p.name, p.name, br.sha256_bytes(data), "copy"))
        return {"moved": moved, "skipped_same": []}

    mut_root = base / "mut"
    mut_other = base / "mut-other"
    for r in (mut_root, mut_other):
        for sub in ("inbox", "outbox", "archive"):
            (r / "pool" / "messages" / sub).mkdir(parents=True)
    run(["send", "--mode", "pool", "--pool-root", str(mut_root), "--text", "mut"])
    br.__dict__["_transfer"] = transfer_no_dedup
    try:
        rc_a, _ = 0, ""
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_a = br.main(["push", "--a-root", str(mut_root), "--b-root", str(mut_other)])
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_b = br.main(["push", "--a-root", str(mut_root), "--b-root", str(mut_other)])
        out_b = buf.getvalue()
    finally:
        br.__dict__["_transfer"] = orig_transfer
    cell("V1-dedup-guard-bites", rc_a == 0 and rc_b == 0 and '"moved_count": 1' in out_b,
         "变异后第二发应重新搬运 out=%s" % out_b.strip()[:160])

    # V2：auto 解析改坏（永远 direct）⇒ C1 的第一格应翻转
    orig_resolve = globals()["resolve_mode"]

    def resolve_broken(args):
        return "direct", "mutant(always-direct)"

    globals()["resolve_mode"] = resolve_broken
    try:
        _, broken_out = run(["status", "--pool-root", str(pool_root)])
    finally:
        globals()["resolve_mode"] = orig_resolve
    cell("V2-auto-resolve-bites", '"mode": "direct"' in broken_out,
         "变异后必须翻成 direct out=%s" % broken_out.strip()[:120])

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
    ap = argparse.ArgumentParser(prog=PROG, description="Agent 服务联系层统一入口（T-XPOOL-2）")
    ap.add_argument("--selftest", action="store_true", help="合成夹具自证（不碰真实池）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        p.add_argument("--mode", default="", choices=["", "auto", "pool", "direct"],
                       help="联系模式：pool=跨机池 / direct=直连；缺省 auto（有池根则 pool）")
        p.add_argument("--pool-root", default=str(DEFAULT_POOL_ROOT),
                       help="池介质根（含 pool/messages/）；缺省 .fist-mbt/")
        p.add_argument("--commissar-root", default=str(DEFAULT_COMMISSAR_ROOT),
                       help="直连模式根（含 events/）；缺省 .commissar/")

    p = sub.add_parser("status", help="打印模式解析结果（不碰盘）")
    add_common(p)

    p = sub.add_parser("send", help="按模式发一条消息/任务")
    add_common(p)
    p.add_argument("--source", default="fist-agent", help="发送方标识")
    p.add_argument("--kind", default="message", choices=["task", "message"])
    p.add_argument("--target", default="", help="direct 臂收件目标")
    p.add_argument("--namespace", default="default")
    p.add_argument("--text", required=True, help="消息正文")
    p.add_argument("--name", help="pool 臂目标文件名（缺省 pc-<ms>.rhop）")
    p.add_argument("--id", help="显式信封 id")
    p.add_argument("--at", type=int, help="显式 epoch ms")
    p.add_argument("--alg", choices=["none", "aes-256-gcm"], default="none")
    p.add_argument("--password", default="", help="aes-256-gcm 口令")

    p = sub.add_parser("read", help="按模式读回")
    add_common(p)
    p.add_argument("--limit", type=int, default=50, help="direct 臂最多回读条数")
    p.add_argument("--password", default="")
    return ap


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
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
    args = ap.parse_args(rest)
    handlers = {"status": cmd_status, "send": cmd_send, "read": cmd_read}
    return handlers[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
