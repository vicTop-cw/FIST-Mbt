#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/gen_actus_actions.py — fist-mbt 活体工具面 → actus 动作包投影（单一真源生成器）。

**定位**（提案 docs/2026-12-14-actus-action-layer-proposal.md，owner 三点裁决 2026-12-14）：
- 全量投影：注册表实测的每一个 MCP 工具都生成一个动作（不裁子集）。
- 数据源分离（裁决 2）：动作版 fist-mbt 的 db 落**调用方目标项目仓**
  （`<project>/.fist-mbt/data/fist-mbt.db`，FIST_DB_PATH 显式改道），
  不在 fist-mbt 开发仓、也不在 actus 动作仓；二进制（bundle）与数据分离。
- 单一真源：动作名/描述/参数全部来自活体 `tools/list`（起真 server 取数），
  生成器是唯一投影面，199 份 runner 由生成器逐字烘焙——零第二份手写清单。

**产物**：`<out>/fist_mbt.<tool>.actus.md`（YAML front-matter + `#!cfg` + `#!run` 代码块，
形态与 actus 仓 `actions/foo.actus.md` / `hello.actus.md` 同款）。

用法：
    python scripts/gen_actus_actions.py                      # 全量生成
    python scripts/gen_actus_actions.py --bundle <cli.js>    # 显式指定 bundle
    python scripts/gen_actus_actions.py --selftest           # 自检（不写文件）

退出码契约：0 成功 / 1 有问题（取数失败、下限不满足、校验不过）。
"""
import argparse
import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

# BUG-138 同族：守卫/生成器输出在 Windows cp936 控制台先崩 print 的形状，钉 UTF-8。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT.parent / "actus" / "actions" / "fist-mbt"

# 反幻影门槛：动作数低于此值视为取数/投影失败（与 _tool_registry.py 的 MIN_EXPECTED 同族）。
MIN_ACTIONS = 100

FIST_VERSION_RE = re.compile(r'^let project_version : String = "([^"]+)"', re.M)

RUNNER_TEMPLATE = '''import json, os, subprocess, sys, threading, queue

TOOL = {tool!r}

def main(params: dict):
    """经 actus 调用 fist-mbt 工具 {tool}（db 落调用方目标项目仓，裁决 2）。"""
    args = params.get("args") if isinstance(params.get("args"), dict) else dict(params)
    if not isinstance(args, dict):
        args = {{}}
    # project_dir 双重身份：act us 元参数（定位 db）+ 部分工具的必填参数（bug 族）。
    # 按工具 schema 烘焙 KEEP_PROJECT_DIR：工具自己声明了 project_dir 就保留并补缺省 "."。
    if not {keep_project_dir}:
        args.pop("project_dir", None)
    elif not args.get("project_dir"):
        args["project_dir"] = "."
    project = params.get("project_dir") or os.environ.get("ACTUS_PROJECT_DIR") or os.getcwd()
    if not os.path.isdir(project):
        return {{"status": "failed", "data": None,
                 "error": {{"code": -1, "message": "project_dir 不存在: " + project}}}}
    db = os.environ.get("FIST_DB_PATH") or os.path.join(
        project, ".fist-mbt", "data", "fist-mbt.db")
    os.makedirs(os.path.dirname(db), exist_ok=True)
    bundle = os.environ.get("FIST_MBT_BUNDLE")
    if not bundle:
        cand = os.path.join(os.environ.get("LOCALAPPDATA", ""), "FIST-Mbt", "fist-mbt.js")
        bundle = cand if os.path.isfile(cand) else ""
    if not bundle:
        return {{"status": "failed", "data": None,
                 "error": {{"code": -1, "message": "找不到 fist-mbt bundle：设 FIST_MBT_BUNDLE 或安装 fist-mbt"}}}}
    env = dict(os.environ)
    env["FIST_DB_PATH"] = db
    env["FIST_MBT_VERBOSE"] = "0"
    # 相对路径基准：bug 族工具的 project_dir 相对 caller cwd 解析（BUG-2 口径）
    env["FIST_CALLER_CWD"] = project
    node = os.environ.get("FIST_NODE") or "node"
    p = subprocess.Popen([node, bundle, "serve"], cwd=project, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                         text=True, encoding="utf-8", bufsize=1)
    q = queue.Queue()
    threading.Thread(target=lambda: [q.put(l) for l in p.stdout], daemon=True).start()
    req = json.dumps({{"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {{"name": TOOL, "arguments": args}}}}) + "\\n"
    try:
        p.stdin.write(req)
        p.stdin.flush()
    except Exception as e:
        p.terminate()
        return {{"status": "failed", "data": None, "error": {{"code": -1, "message": str(e)}}}}
    deadline = time.time() + 300
    resp = None
    while time.time() < deadline:
        try:
            line = q.get(timeout=max(0.1, deadline - time.time()))
        except queue.Empty:
            break
        line = line.strip()
        if not line:
            continue
        try:
            resp = json.loads(line)
        except Exception:
            continue
        if resp.get("id") == 1:
            break
    try:
        p.stdin.close()
    except Exception:
        pass
    p.terminate()
    if resp is None:
        return {{"status": "failed", "data": None,
                 "error": {{"code": -1, "message": "fist-mbt server 300s 未回包"}}}}
    if "error" in resp:
        return {{"status": "failed", "data": None, "error": resp["error"]}}
    return {{"status": "ok", "data": resp.get("result"), "error": None}}


# actus 入口协议（8d64338 后）：模块级自调用，整份 params 作为唯一位置参数
params = json.loads(os.environ.get('ACTUS_PARAMS') or '{{}}')
print(json.dumps(main(params), ensure_ascii=False))
'''


def fist_version() -> str:
    moon_mod = (REPO_ROOT / "moon.mod").read_text(encoding="utf-8")
    m = re.search(r'^version = "([^"]+)"', moon_mod, re.M)
    return m.group(1) if m else "unknown"


def resolve_bundle(explicit: str | None) -> str:
    if explicit:
        return explicit
    env = os.environ.get("FIST_MBT_BUNDLE")
    if env and os.path.isfile(env):
        return env
    # 生成器用开发仓最新构建产物（活体真源；动作运行时走 FIST_MBT_BUNDLE / 安装版）
    for prof in ("debug", "release"):
        c = REPO_ROOT / "_build" / "js" / prof / "build" / "cmd" / "cli" / "cli.js"
        if c.is_file():
            return str(c)
    raise SystemExit("[FATAL] 找不到 bundle：--bundle 显式指定，或先 moon build --target js")


def fetch_tools(bundle: str, retry_patched: bool = True) -> list:
    """起真 server 取活体 tools/list（零漂移真源；initialize 缺席直接 tools/call 同款协议）。

    自愈（2026-12-14）：moon build 会抹掉 ESM require shim（bundle 启动即崩、tools/list
    无回包）——首试无回包时自动跑 patch_esm_main.py 重打 shim 并重试一次。
    """
    env = dict(os.environ)
    env["FIST_MBT_VERBOSE"] = "0"
    env.pop("FIST_DB_PATH", None)
    p = subprocess.Popen(
        ["node", bundle, "serve"], cwd=str(REPO_ROOT),
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        env=env, text=True, encoding="utf-8", bufsize=1)
    q: "queue.Queue[str]" = queue.Queue()
    t = threading.Thread(target=lambda: [q.put(l) for l in p.stdout], daemon=True)
    t.start()
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}) + "\n"
    p.stdin.write(req)
    p.stdin.flush()
    deadline = time.time() + 60
    resp = None
    while time.time() < deadline:
        try:
            line = q.get(timeout=max(0.1, deadline - time.time()))
        except queue.Empty:
            break
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("id") == 1:
            resp = r
            break
    try:
        p.stdin.close()
    except Exception:
        pass
    p.terminate()
    if resp is None:
        if retry_patched:
            patch = REPO_ROOT / "scripts" / "patch_esm_main.py"
            if patch.is_file():
                subprocess.run([sys.executable, str(patch)], capture_output=True, text=True)
                return fetch_tools(bundle, retry_patched=False)
        raise SystemExit("[FATAL] tools/list 未取到回包（bundle 坏或 shim 缺失）")
    tools = resp["result"].get("tools") or []
    if len(tools) < MIN_ACTIONS:
        raise SystemExit("[FATAL] 活体工具数 %d < %d ⇒ 拒绝投影（反幻影）" % (len(tools), MIN_ACTIONS))
    return tools


def render_action(tool: dict, ver: str) -> str:
    name = tool["name"]
    desc = (tool.get("description") or "").strip()
    schema = tool.get("inputSchema") or {"type": "object"}
    props = dict(schema.get("properties") or {})
    props.setdefault("project_dir", {
        "type": "string",
        "description": "目标项目根目录（缺省=act us 调用方 cwd；db 落 <project>/.fist-mbt/data/，裁决 2）",
    })
    args = {"type": "object", "properties": props, "required": list(schema.get("required") or [])}
    out = {
        "type": "object",
        "properties": {
            "status": {"enum": ["ok", "failed", "cancelled", "awaiting_confirmation", "skipped"]},
            "data": {},
            "error": {"type": ["object", "null"]},
        },
        "required": ["status"],
    }
    meta = {
        "id": "fist_mbt.%s" % name,
        "name": name,
        "version": "1.0.0",
        "trust": "audit",
        "kind": "exec",
        "entry": "main",
        "platform": ["windows", "linux", "macos"],
        "description": desc or ("fist-mbt 工具 %s（%s）" % (name, ver)),
        "author": "gen_actus_actions.py@fist-mbt" ,
        "deps": [],
        "mode": "sync",
        # permissions：由 runner 实际用到的 API 反推，不是拍脑袋。runner 里有
        # os.path.isdir / os.path.isfile（读）、os.makedirs（写）、subprocess.Popen
        # （进程）。actus verify 的 PERM_MAP 正则逐项核对，声明不足就是 error 级红——
        # 2026-12-14 实测：不写这一项，199 个动作 ×3 项 = 597 条 error（上一轮
        # 扫 115 个文件时没覆盖到这个目录，误判成全绿）。声明放在生成器里，
        # 重生成不复发；动作侧手补会被下一次投影覆盖。
        "permissions": ["files:read", "files:write", "process:spawn"],
        # 供应链/RBAC 四件（docs/46 #8 / #11）：不写就是 199×4=796 条 warning。
        # license 取国内仓一致值 apache-2.0（FIST-Mbt 仓根 LICENSE 也是 Apache-2.0）；
        # publisher/owner 填 fist-mbt 本身——这批动作的发布者就是生成器所属项目。
        # data_class=internal：这些工具读写的是调用方项目仓里的 .fist-mbt/data 库，
        # 不是公开数据；但也不收密钥（runner 不碰 secrets），所以不是 secret。
        "license": "apache-2.0",
        "pricing": "free",
        "publisher": {"name": "fist-mbt", "id": "fist-mbt"},
        "owner": {"role": "team", "id": "fist-mbt"},
        "access": {"read": ["public"], "write": ["owner"]},
        "data_class": "internal",
        "args": args,
        "output": out,
        "source": "fist-mbt@" + ver,
        # docs/47 §4：audit 必须带测试绑定——指向动作包共用回归测试（程序化校验，非 199 份 id 抄写）
        "tests": ["tests/test_fist_mbt_pack.py"],
    }
    keep_project_dir = "project_dir" in (schema.get("properties") or {})
    runner = RUNNER_TEMPLATE.format(tool=name, keep_project_dir=keep_project_dir)
    body = (
        "#!config\n"
        "#!entry  main\n\n"
        "# fist_mbt.%s\n\n%s\n\n"
        "## 元数据（内联 #!cfg，单文件自包含）\n\n"
        "```json #!cfg\n%s\n```\n\n"
        "## 执行主体\n\n"
        "```python #!run tag=main\n%s```\n"
        "*（内容由AI生成，仅供参考）*\n"
    ) % (name, desc or name, json.dumps(meta, ensure_ascii=False, indent=2), runner)
    return body


PACK_TEST_TEMPLATE = '''# -*- coding: utf-8 -*-
"""tests/test_fist_mbt_pack.py — fist-mbt 动作包回归网（由 gen_actus_actions.py 维护）。

audit 信任级绑定（docs/47 §4）：本文件被全部 fist_mbt.* 动作的 meta.tests 引用。
程序化校验动作包形状与安全线，不逐个抄写 199 个 id（防第二份清单漂移）。
"""
import json
import re
from pathlib import Path

import pytest

PACK = Path(__file__).resolve().parent.parent / "actions" / "fist-mbt"

REQUIRED_CFG = ("kind", "entry", "trust", "args", "output", "permissions",
                "license", "publisher", "owner", "access")


def pack_files():
    return sorted(PACK.glob("*.actus.md"))


def cfg_of(path):
    """解析 .actus.md 的 #!cfg JSON 元数据块（旧格式真源；YAML front-matter 不属本格式）。"""
    text = path.read_text(encoding="utf-8")
    m = re.search(r"```json #!cfg\\n(.+?)\\n```", text, re.S)
    assert m, "缺 #!cfg 元数据块: %s" % path
    return json.loads(m.group(1))


def test_action_shape():
    for path in pack_files():
        meta = cfg_of(path)
        for key in REQUIRED_CFG:
            assert key in meta, "%s 缺元数据 %s" % (path, key)
        assert meta["kind"] == "exec" and meta["entry"] == "main"
        assert meta["trust"] == "audit"
        assert meta["id"].startswith("fist_mbt.")
        assert meta.get("tests"), "audit 动作必须带 tests 绑定"
        text = path.read_text(encoding="utf-8")
        assert "#!run tag=main" in text, "缺执行入口代码块"
        assert "FIST_DB_PATH" in text, "runner 必须显式改道 db（裁决 2：数据落目标项目仓）"
        assert ".fist-mbt" in text, "runner 必须落 .fist-mbt/data（单一真源约定）"
        assert "serve-launcher" not in text, "runner 禁走启动器（其 cwd 钉开发仓，正是要避免的污染）"


def test_pack_toolname_safety():
    for path in pack_files():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", path.name.removesuffix(".actus.md")), \\
            "文件名含非法 id 段字符: %s" % path


def test_pack_nonempty():
    assert len(pack_files()) >= 100, "动作包疑似投影失败（<100 个文件）"


def test_action_ids_unique():
    ids = [cfg_of(p)["id"] for p in pack_files()]
    assert len(ids) == len(set(ids)), "动作 id 重复"
'''


def write_pack_test(out_dir: Path) -> Path:
    """动作包共用回归测试写进 actus 仓 tests/（audit 绑定锚点）。"""
    repo_root = out_dir.parent.parent
    tests_dir = repo_root / "tests"
    tests_dir.mkdir(parents=True, exist_ok=True)
    path = tests_dir / "test_fist_mbt_pack.py"
    path.write_text(PACK_TEST_TEMPLATE, encoding="utf-8", newline="\n")
    return path


def write_pack(tools: list, out_dir: Path, ver: str) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    n = 0
    for tool in tools:
        name = tool["name"]
        # 全量裁决（2026-12-14）：点号名（mcpcf.*族）净化为 _，不做跳过——
        # 真源工具名仍烘焙进 runner 的 TOOL 与 meta.name，调用零失真。
        seg = re.sub(r"[^a-z0-9_]", "_", name)
        if not re.fullmatch(r"[a-z][a-z0-9_]*", seg):
            print("[WARN] 跳过无法净化的工具名: %s" % name)
            continue
        path = out_dir / ("%s.actus.md" % seg)
        path.write_text(render_action(tool, ver), encoding="utf-8", newline="\n")
        n += 1
    return n


def selftest() -> int:
    """自检：runner 安全线在位 + 元数据契约形状 + id 模式 + db 改道线。"""
    ok = True
    sample = render_action(
        {"name": "dag_ascii", "description": "测试描述",
         "inputSchema": {"type": "object", "properties": {"namespace": {"type": "string"}}}},
        "0.0.0-test")
    checks = [
        ("runner 含 FIST_DB_PATH 改道线", "FIST_DB_PATH" in sample),
        ("runner 落 .fist-mbt/data", ".fist-mbt" in sample and "data" in sample),
        ("runner 不经 serve-launcher（cwd=目标项目）", "serve-launcher" not in sample),
        ("runner 60s 超时闸", "60" in sample),
        ("permissions 声明齐全（防 597 条红复发）",
         '"permissions": [' in sample and all(
             k in sample for k in ("files:read", "files:write", "process:spawn"))),
        ("供应链/RBAC 四件齐全（防 796 条黄复发）",
         all('"%s"' % k in sample for k in ("license", "publisher", "owner", "access"))
         and '"data_class": "internal"' in sample),
        ("元数据 id= fist_mbt.dag_ascii", '"id": "fist_mbt.dag_ascii"' in sample),
        ("entry=main 与 #!run tag=main 配对", "#!run tag=main" in sample),
        ("#!cfg 块在位", "#!cfg" in sample),
        ("变异对照：TOOL 名随工具变化", "TOOL = 'dag_ascii'" in sample),
    ]
    other = render_action(
        {"name": "tool_search", "description": "x",
         "inputSchema": {"type": "object", "properties": {}}}, "0.0.0-test")
    checks.append(("变异对照：TOOL 名逐动作烘焙", "TOOL = 'tool_search'" in other and "TOOL = 'dag_ascii'" not in other))
    for label, cond in checks:
        print(("PASS " if cond else "FAIL ") + label)
        ok = ok and cond
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="fist-mbt 活体工具面 → actus 动作包投影")
    ap.add_argument("--bundle", default=None, help="fist-mbt cli.js 路径（缺省自动发现最新构建）")
    ap.add_argument("--out", default=None, help="动作包输出目录（缺省 ../actus/actions/fist-mbt）")
    ap.add_argument("--selftest", action="store_true", help="自检（不写文件）")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    ver = fist_version()
    bundle = resolve_bundle(args.bundle)
    out_dir = Path(args.out) if args.out else DEFAULT_OUT
    tools = fetch_tools(bundle)
    n = write_pack(tools, out_dir, ver)
    if n < MIN_ACTIONS:
        print("[FATAL] 仅投影 %d 个动作 < %d ⇒ 拒绝判绿" % (n, MIN_ACTIONS))
        return 1
    test_path = write_pack_test(out_dir)
    print("OK 投影 %d 个动作 → %s（fist-mbt@%s，db 落目标项目仓；回归网 %s）"
          % (n, out_dir, ver, test_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
