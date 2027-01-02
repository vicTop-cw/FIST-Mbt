#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""e2e_issue_scan_index_parity.py — 「issue_scan 索引优先与 walk 兜底结果一致」承重判据
（watcher 索引集成的端到端回归锁，R 探索轮 2026-12-01）。

要证的命题：`issue_scan` 的索引优先路径（fs_nodes 命中）与 walk 兜底路径对同一目录树
产出**一致**的扫描结果（scanned_files / total_findings），且 ready 门
（meta.walk_state=done 才可信）与空清单不信任语义都真实生效。

真跑三格（本地；CI 只跑 --selftest）：
  A 索引优先：夹具索引库（walk_state=done）命中 ⇒ source=index，结果来自 fs_nodes。
  B walk 兜底：FIST_INDEX_MODE=off ⇒ source=walk，现行遍历。A 与 B 的
    scanned_files / total_findings 必须逐项一致（两格同态校验）。
  C 变异：夹具库改 walk_state=building ⇒ ready 门必须拒掉它 ⇒ source=walk
    （否则 ready 门是装饰，红）。

--selftest（CI 面，不起 node）：夹具构造器逻辑自证——sqlite3 建库后读回
walk_state/root 断言形状；变异格：building 库读回不同。

前置不满足（node 缺失 / 产物不存在）⇒ rc=3 报缺什么，跳过不算通过。
用法：python scripts/blackbox/e2e_issue_scan_index_parity.py
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
CLI = os.path.join(ROOT, "_build", "js", "debug", "build", "cmd", "cli", "cli.js")
PATCH_ESM = os.path.join(ROOT, "scripts", "patch_esm_main.py")

TREE_FILES = {
    "a.mbt": "/// parity fixture a\nlet x = 1\nsubstring(x)\n",
    "b_test.mbt": "test \"b\" {\n  asserteq(1, 1)\n}\n",
}


def build_fixture(fx_root, walk_state):
    """建夹具树 + 夹具索引库。返回 (tree_rel, db_path)。"""
    tree = os.path.join(fx_root, "tree")
    os.makedirs(tree, exist_ok=True)
    for name, content in TREE_FILES.items():
        with open(os.path.join(tree, name), "w", encoding="utf-8") as f:
            f.write(content)
    db_path = os.path.join(fx_root, ".mcp-watch-index.db")
    con = sqlite3.connect(db_path)
    con.execute(
        "CREATE TABLE fs_nodes (rowid INTEGER PRIMARY KEY, path TEXT, depth INTEGER, "
        "type TEXT, size INTEGER, mtime TEXT, ctime TEXT, ext TEXT)"
    )
    con.execute("CREATE TABLE meta (key TEXT, value TEXT)")
    con.execute("INSERT INTO meta (key, value) VALUES ('walk_state', ?)", (walk_state,))
    con.execute("INSERT INTO meta (key, value) VALUES ('root', ?)", (fx_root,))
    for name in TREE_FILES:
        abs_path = os.path.join(tree, name).replace("\\", "/")
        con.execute(
            "INSERT INTO fs_nodes (path, type) VALUES (?, 'file')", (abs_path,)
        )
    con.commit()
    con.close()
    return os.path.relpath(tree, ROOT).replace("\\", "/"), db_path


def call_issue_scan(env_extra, tree_rel):
    """真起 server（stdio JSON-RPC）调 issue_scan，返回 (parsed, elapsed)。"""
    env = dict(os.environ)
    env.pop("FIST_INDEX_MODE", None)
    # BUG-122/BUG-124：spawn `serve` 的脚本必须把台账改道，否则裸跑会往仓库根
    # 自举台账 fist-mbt.db 写演示行。显式设置优先，缺省落 temp/（判据 I1 形状）。
    env.setdefault(
        "FIST_DB_PATH", os.path.join(ROOT, "temp", "e2e_issue_scan_index_parity.db")
    )
    env.update(env_extra)
    proc = subprocess.Popen(
        ["node", CLI, "serve"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        cwd=ROOT,
        env=env,
    )
    mid = [0]

    def call(method, params):
        mid[0] += 1
        req = json.dumps({"jsonrpc": "2.0", "id": mid[0], "method": method, "params": params})
        proc.stdin.write((req + "\n").encode())
        proc.stdin.flush()
        while True:
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("server closed early")
            msg = json.loads(line)
            if msg.get("id") == mid[0]:
                return msg

    try:
        call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                            "clientInfo": {"name": "parity", "version": "0"}})
        proc.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        proc.stdin.flush()
        resp = call("tools/call", {"name": "issue_scan",
                                   "arguments": {"dir": tree_rel, "max_findings": 50}})
        return json.loads(resp["result"]["content"][0]["text"])
    finally:
        proc.terminate()


def main():
    if not os.path.isfile(CLI):
        print("[SKIP rc=3] 产物不存在：%s（先 moon build --target js cmd/cli）" % CLI)
        return 3
    subprocess.run([sys.executable, PATCH_ESM], capture_output=True, cwd=ROOT)
    import shutil
    import tempfile

    failures = []
    # 仓内 temp/（gitignored）：relpath 不能跨盘符（系统 temp 在 C:、仓在 E:）
    base = tempfile.mkdtemp(prefix="fxscan_parity_", dir=os.path.join(ROOT, "temp"))
    try:
        # A：索引优先（夹具库 walk_state=done）
        fx_root = os.path.join(base, "done")
        tree_rel, _ = build_fixture(fx_root, "done")
        a = call_issue_scan({}, tree_rel)
        if a.get("source") != "index":
            failures.append("A 格：source 应为 index，实得 %r" % a.get("source"))
        # B：walk 兜底（FIST_INDEX_MODE=off），同一棵树
        b = call_issue_scan({"FIST_INDEX_MODE": "off"}, tree_rel)
        if b.get("source") != "walk":
            failures.append("B 格：source 应为 walk，实得 %r" % b.get("source"))
        # parity：两路 scanned_files / total_findings 逐项一致
        if a.get("scanned_files") != b.get("scanned_files"):
            failures.append("parity：scanned_files 不一致 index=%r walk=%r"
                            % (a.get("scanned_files"), b.get("scanned_files")))
        if a.get("total_findings") != b.get("total_findings"):
            failures.append("parity：total_findings 不一致 index=%r walk=%r"
                            % (a.get("total_findings"), b.get("total_findings")))
        # C：ready 门变异——walk_state=building 的库必须被拒（source 应回 walk）
        fx_root2 = os.path.join(base, "building")
        tree_rel2, _ = build_fixture(fx_root2, "building")
        c = call_issue_scan({}, tree_rel2)
        if c.get("source") != "walk":
            failures.append("C 格：walk_state=building 的索引应被 ready 门拒掉（source=walk），实得 %r"
                            % c.get("source"))
    finally:
        shutil.rmtree(base, ignore_errors=True)
    if failures:
        for f in failures:
            print("FAIL " + f)
        return 1
    print("OK 索引优先与 walk 兜底逐项一致（A index / B walk / C ready 门变异拒掉）")
    return 0


def selftest():
    """构造器逻辑自证（CI 面，不起 node）：sqlite3 建库读回形状断言 + 变异格。"""
    import tempfile
    ok = True
    base = tempfile.mkdtemp(prefix="fxscan_parity_st_", dir=os.path.join(ROOT, "temp"))
    try:
        fx = os.path.join(base, "done")
        tree_rel, db_path = build_fixture(fx, "done")
        con = sqlite3.connect(db_path)
        ws = con.execute("SELECT value FROM meta WHERE key='walk_state'").fetchone()[0]
        rt = con.execute("SELECT value FROM meta WHERE key='root'").fetchone()[0]
        n = con.execute("SELECT count(*) FROM fs_nodes WHERE type='file'").fetchone()[0]
        con.close()
        if ws != "done" or n != len(TREE_FILES) or os.path.abspath(rt) != os.path.abspath(fx):
            print("SELFTEST FAIL：夹具库形状不对 ws=%r root=%r n=%r" % (ws, rt, n))
            ok = False
        # 变异格：building 库读回应不同（构造器没有硬编码 done）
        _, db2 = build_fixture(os.path.join(base, "building"), "building")
        con = sqlite3.connect(db2)
        ws2 = con.execute("SELECT value FROM meta WHERE key='walk_state'").fetchone()[0]
        con.close()
        if ws2 == "done":
            print("SELFTEST FAIL：building 变异库读回仍 done——构造器写死了状态")
            ok = False
    finally:
        shutil.rmtree(base, ignore_errors=True)
    print("SELFTEST OK" if ok else "SELFTEST FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    sys.exit(main())
