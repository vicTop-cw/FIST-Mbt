#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/check_underscore_ignore.py — `_` 前缀工件 gitignore 守卫（T0r41）。

**为什么要有它**：本仓约定 `_` 前缀 = 本地/忽略工件（`.gitignore` 里已有大量 `_` 条目：
`_build/`、`_scratch/`、`_tmp_*.py`、`_proj_*/` …），与 scripts/ 里**有意跟踪**的 `_` 共享模块
（`_badge_anchor.py` 等，电池豁免惯例）并存。新出现的 `_` 开头目录/文件若既未被 git 跟踪、
又未被 `.gitignore` 覆盖 ⇒ 违例——它游离在两套管理之外：既不是有意的共享件，也不会被
ignore 挡住，随时会被 `git add` 类批量操作意外带进仓库（判例：`git add <目录>` 纪律）。

**判定**：对工作树取 `git ls-files --others --exclude-standard -z --directory`（未跟踪且
未被 ignore 的面，`--directory` 折叠未跟踪目录），任一路径段以 `_` 开头 ⇒ 违例。
被跟踪的 `_` 件（有意的共享模块）与被 ignore 的 `_` 件（本地工件）都不算。

**自拒（真给 2）**：根目录不是 git 仓 / git 不可用——读不到现状就无权说「都干净」。

用法：
    python scripts/check_underscore_ignore.py [--selftest]
退出码：0=干净 / 1=有违例（逐条点名）/ 2=判据无法自证（含未知旗标拒绝，R207 纪律）。
"""
import os
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_KNOWN_FLAGS = ("--selftest",)


def _git(root, *args):
    """跑一条 git 命令，返回 (rc, stdout)。git 缺失或不可用抛 RuntimeError。"""
    try:
        r = subprocess.run(["git", "-C", root] + list(args),
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise RuntimeError("git 不可用：%s" % e)
    return r.returncode, r.stdout


def _untracked_not_ignored(root):
    """返回未跟踪且未被 ignore 的路径清单（目录折叠，带尾 /）。git 不可用抛 RuntimeError。"""
    rc, out = _git(root, "ls-files", "--others", "--exclude-standard", "-z", "--directory")
    if rc != 0:
        raise RuntimeError("git ls-files 失败")
    return [p for p in out.split("\0") if p]


def underscore_violations(root):
    """核心判定：返回违例清单（未跟踪且未 ignore、且任一路径段以 `_` 开头）。
    git 不可用/非 git 仓抛 RuntimeError（调用方转 rc=2 自拒）。"""
    entries = _untracked_not_ignored(root)
    return [p for p in entries
            if any(seg.startswith("_") for seg in p.replace("\\", "/").split("/"))]


def _make_repo(ignore_patterns, plain_files, tracked_files):
    """造一个临时 git 仓：写真实文件、部分路径加进 .gitignore、部分 git add（有意跟踪件）。
    ignore_patterns 只写 .gitignore 条目；plain_files/tracked_files 是真实落盘的相对路径。
    返回仓根路径。git init 失败抛 RuntimeError。"""
    root = tempfile.mkdtemp(prefix="und_ignore_st_")
    rc, _ = _git(root, "init", "-q")
    if rc != 0:
        raise RuntimeError("git init 失败")
    if ignore_patterns:
        with open(os.path.join(root, ".gitignore"), "w", encoding="utf-8") as f:
            f.write("\n".join(ignore_patterns) + "\n")
    for rel in tracked_files + plain_files:
        path = os.path.join(root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write("x\n")
    for rel in tracked_files:
        _git(root, "add", "--", rel)
    return root


def selftest():
    """格子清单从已执行格子反解；含变异对照（豁免逻辑被改坏必须与真判定分歧）。
    返回 (rc, 已执行格子标签清单)。"""
    cells = []

    # G1 干净仓不误红：被跟踪的 `_` 共享件 + 被 ignore 覆盖的 `_` 本地件（目录模式与通配各一）都合法
    root = _make_repo(["_local/", "_tmp_*.py"], ["_local/cache.bin", "_tmp_probe.py"],
                      ["_mod.py", "_a/_mod2.py"])
    cells.append(("G1-clean-green", underscore_violations(root) == []))

    # G2 违例必抓（变异对照之锚）：未跟踪且未 ignore 的 `_` 文件必须红
    root2 = _make_repo([], ["_bad.txt"], [])
    with open(os.path.join(root2, "_bad.txt"), "w", encoding="utf-8") as f:
        f.write("x\n")
    cells.append(("G2-file-red", len(underscore_violations(root2)) == 1))

    # G3 目录前缀必抓：未跟踪未 ignore 的 `_` 目录（--directory 折叠形态）必须红
    root3 = _make_repo([], [], [])
    os.makedirs(os.path.join(root3, "_newdir"), exist_ok=True)
    with open(os.path.join(root3, "_newdir", "x.txt"), "w", encoding="utf-8") as f:
        f.write("x\n")
    cells.append(("G3-dir-red", len(underscore_violations(root3)) == 1))

    # G4 非 git 仓自拒：真给 2，绝不报「干净」。夹具用「.git 文件指向不存在的 gitdir」
    #    —— 不能用裸临时目录：有的机器用户主目录带裸 .git，git 会向上找到它（实测本机即如此），
    #    只有坏 gitdir 是跨机确定的失败。
    root4 = tempfile.mkdtemp(prefix="und_ignore_badgit_")
    with open(os.path.join(root4, ".git"), "w", encoding="utf-8") as f:
        f.write("gitdir: /nonexistent/.git\n")
    try:
        underscore_violations(root4)
        cells.append(("G4-badgit-refuse", False))
    except RuntimeError:
        cells.append(("G4-badgit-refuse", True))

    # G5 变异对照（判例-29/30）：把豁免逻辑改坏（放过一切 `_` 件）的判定器
    #    必须与真判定在违例夹具上分歧——只测「正常路径通过」的锁证明不了它在看。
    def broken_judge(_r):
        return []  # 变异：豁免一切
    root5 = root2  # G2 已证 real_judge 在此红
    cells.append(("G5-mutation-diverges",
                  underscore_violations(root5) != broken_judge(root5)))

    bad = [name for name, ok in cells if not ok]
    for name, ok in cells:
        print("  [%s] %s" % ("PASS" if ok else "FAIL", name))
    if bad:
        print("SELFTEST FAIL：%d 格未过：%s" % (len(bad), ", ".join(bad)))
        return 1, [name for name, _ in cells]
    print("SELFTEST OK（清单从已执行格子反解：%s）" % " / ".join(name for name, _ in cells))
    return 0, [name for name, _ in cells]


def main(argv):
    unknown = [a for a in argv if a.startswith("-") and a not in _KNOWN_FLAGS]
    if unknown:
        print("[FATAL] 未知参数 %s —— 已知：%s（rc=2）" % (" ".join(unknown), " / ".join(_KNOWN_FLAGS)))
        return 2
    if "--selftest" in argv:
        rc, _ = selftest()
        return rc
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        violations = underscore_violations(root)
    except RuntimeError as e:
        print("FATAL 判据无法自证：%s（rc=2）" % e)
        return 2
    if violations:
        for v in violations:
            print("违例：%s（未跟踪且未列入 .gitignore 的 `_` 前缀件）" % v)
        print("FAIL 共 %d 处：新 `_` 前缀目录/文件必须列入 .gitignore（或是有意跟踪件）" % len(violations))
        return 1
    print("PASS 工作树无游离的 `_` 前缀件（未跟踪面均已 ignore 或属有意跟踪）")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
