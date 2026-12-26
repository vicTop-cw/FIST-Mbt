#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/check_fix_acceptance_gate.py — 修复闭环门禁（T0r120 · P19 计划工作项）。

**验收口径真源**：`fist-mbt/plan/active/2026-11-25-bughunter-builtin-autonomy-loop.md`
L44-46 ——「给已派修复项定义验收口径：修复后 `moon test --target js` 全绿 + 新增回归锁
（变异对照必红）+ 对应 bugs.md 条目标 FIXED 并留证据链接；由管家巡检验收，不亲力亲为」。

本件是那三格的**管家侧可执行核对**（只读池 + 只读账本，零写盘、零网络、零子进程），
**不是第三份写侧实现**：写侧硬门已经在 `src/server/bugreport.mbt::bug_fix`（R105：
evidence 必填 + 二选一「点名 `*_test.mbt` 或写明不需锁」）与
`scripts/gen_plugins.py::ledger_status`（FIXED↔小记互锁四门）里；本件只做**交叉核对**，
口径直接复用真源正则（`RE_BUG_HEAD` / `RE_BUG_STATUS` / `RE_FIXED_IDS` 经 importlib 载入
`gen_plugins`，不复制第二份），否则就是判例「同一规则多份实现」。

判据面 = **autoplan 池内 status ∈ {已完成, 待验收} 且描述里点名了 `BUG-n` 的修复单**。
**只认这一条正向关联**：账本 `- task_id:` 的反向回指**刻意不收**（实测 143 行 / 97 个去重 tid，
落在本池 45 个、其中终态 43 个，但 `T0r2`…`T0r51` 那批是**编号复用的历史任务**、早已不在池里；
收进来等于把「存量回溯」当「已派修复项闭环」，19 条会立刻因缺格① 判红）。
**未完成的一律不入面**（待领取/执行中/已暂停/已中止）—— 没做的修复单不该被判「没闭环」，
否则每轮巡检都会被一张还没人认领的修复单染红，那是门禁在管派发而不是管闭环。
未入面的引用单**计数报出**（不判红），让人看得见「有几张单已经写了 BUG 号但还没到验收」。

三格（缺一即红，逐格点名）：
  ① **全绿读数**：该任务的 `specs(spec_type='check')` 最新一条 `status=='passed'`，
     且 `created_at >= 任务 created_at`（晚于建单才作数 —— 否则拿建单前的旧绿充数）。
     数据源 = `.fist-mbt/data/autoplan.db` 的 `specs` 表（`run_check` 的唯一持久化落点，
     读数形如 `check:T0r118:r1`，`content` 存完整 JSON 含 stdout）。
  ② **回归锁**：账本该条目段内出现锁 token（`_test.mbt` / `_wbtest.mbt` / `回归锁`）。
     与 `bug_fix` 的 R105 二选一口径一致（「写明本修复不需锁」也算合规，故 token 面同时
     接受 `不需锁` / `不需要锁` / `无回归锁`）。
  ③ **标 FIXED**：抬头状态 == `FIXED`，且存在点名该编号的 `### FIXED(... / BUG-n)` 小记。

rc 契约：`0` 验收面全闭环 / `1` 有任务缺格 / `2` 判据无法自证
（池或账本读不到、验收面为空、时间戳不可解析、未知旗标、自检失败）。
"""
from __future__ import annotations

import argparse
import importlib.util as _ilu
import io
import os
import re
import sqlite3
import sys
import types

# BUG-58/138：本件 print 中文/箭头，Windows 控制台（GBK/cp1252）下不重配会当场
# UnicodeEncodeError ⇒ 拿到 traceback 而不是结论，本地等于「守卫不可信」。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# 账本解析真源的单一实现（判例「同一规则多份实现」）—— 用载入的 gen_plugins，不复制正则。
_gp_spec = _ilu.spec_from_file_location("_gp_fix_acceptance", os.path.join(HERE, "gen_plugins.py"))
_gp = _ilu.module_from_spec(_gp_spec)
_gp_spec.loader.exec_module(_gp)
RE_BUG_HEAD = _gp.RE_BUG_HEAD
RE_BUG_STATUS = _gp.RE_BUG_STATUS
RE_FIXED_IDS = _gp.RE_FIXED_IDS

BUG_REF_RE = re.compile(r"BUG-(\d+[a-z]?)")
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

# 终态（入验收面）；其余状态一律跳过并计数。
DONE_STATUSES = ("已完成", "待验收")
# 回归锁 token：阳性 = 点名了测试文件；阴性 = 写明不需要锁（bug_fix R105 的合规分支）。
LOCK_POSITIVE = ("_test.mbt", "_wbtest.mbt", "回归锁")
LOCK_NEGATIVE = ("不需锁", "不需要锁", "无回归锁")

DEFAULT_DB = os.path.join(ROOT, ".fist-mbt", "data", "autoplan.db")
DEFAULT_BUGS = os.path.join(ROOT, "memory", "bugs.md")


def _num_key(bid: str):
    """BUG-430a/430b 这类拆分段后缀照 num 排序（与 gen_plugins 同口径）。"""
    return int(re.match(r"\d+", bid.split("-")[1]).group())


def parse_ledger(text: str):
    """把账本正文解析成 (segments, named, problems)。

    segments: {bid: (status, 段正文)}；named: 被 `### FIXED(...)` 小记点名的编号集。
    两条正则**都取自 gen_plugins**，且这里显式校验两者条数一致 —— gen_plugins 自己
    在 `ledger_status()` 里对同一批样本做这件事，不一致说明有抬头不合文法（判据自拒，
    不猜哪条对）。

    **段边界** = 到「下一条 BUG 抬头」与「下一个 `### FIXED(` 小记」中**更早**的那个为止。
    为什么不能只按「下一条抬头」切：账本里 39 处小记落在别条目段内（历史补录的形状，
    例：BUG-73 段内连续落款 BUG-61~66），而全文最后一条之后也没有下一条抬头 ⇒
    只按抬头切会把这些跨段落款整块吞进**前一条**的正文，格② 的「段内锁 token」于是
    能拿邻条的话充数。实测这一口径差异落在 **113 条**条目上（口径 A 判有 / 口径 B 判无），
    不是理论边角 —— 所以边界必须显式收窄。
    """
    ids = RE_BUG_HEAD.findall(text)
    heads = RE_BUG_STATUS.findall(text)
    if not ids:
        return {}, set(), ["账本一条 BUG 条目都没解析到（判据坏了，不是账本空）"]
    if len(ids) != len(heads):
        return {}, set(), [
            "条目 %d 条 / 可解析抬头状态 %d 条不符 ⇒ 有抬头不合文法"
            "（`## BUG-n [时间] [严重度] 状态 [→BUG-m]`）" % (len(ids), len(heads))
        ]
    starts = [(m.start(), "BUG-" + m.group(1)) for m in RE_BUG_HEAD.finditer(text)]
    notes = [m.start() for m in re.finditer(r"(?m)^### FIXED\(", text)]
    segs: dict[str, tuple[str, str]] = {}
    for i, (pos, bid) in enumerate(starts):
        ends = [starts[i + 1][0]] if i + 1 < len(starts) else []
        ends += [n for n in notes if n > pos][:1]
        end = min(ends) if ends else len(text)
        segs[bid] = (heads[i][2], text[pos:end])
    named: set[str] = set()
    for grp in RE_FIXED_IDS.findall(text):
        for tok in re.split(r"[,\s]+", grp):
            if tok.startswith("BUG-"):
                named.add(tok)
    return segs, named, []


def _stale(check_ts: str, created_at: str) -> bool:
    """读数是否早于建单（ISO-Z 定宽 ⇒ 字典序即时间序）。"""
    return check_ts < created_at


def judge_task(tid, desc, _status, created_at, check_specs, segs, named):
    """纯判据：一条任务的验收面读数 → (引用的 BUG 编号列表, 缺格列表)。

    `check_specs`: [(created_at, status, id)]，该任务的 check 读数（已过滤 spec_type='check'）。
    **本函数不读盘** —— 自检喂合成夹具即可走完整实现路径（判例-29：机制格必须落在
    实现本身上，不是「带某机制的调用」）。
    """
    bugs = sorted({"BUG-" + b for b in BUG_REF_RE.findall(desc or "")}, key=_num_key)
    problems: list[str] = []

    # ── 格① 全绿读数 ────────────────────────────────────────────────────────────
    if not check_specs:
        problems.append("格① 全绿读数缺失：specs 里没有 %s 的 check 记录（run_check 从未落库）" % tid)
    else:
        latest = max(check_specs, key=lambda s: s[0])
        if latest[1] != "passed":
            problems.append(
                "格① 最新 check 读数未过：%s @ %s（%s）" % (latest[1], latest[0], latest[2])
            )
        elif not TS_RE.match(latest[0]):
            problems.append("格① 读数时间戳不可解析：%r（判据拒绝拿它判绿）" % latest[0])
        elif not TS_RE.match(created_at):
            problems.append("格① 建单时间不可解析：%r" % created_at)
        elif _stale(latest[0], created_at):
            problems.append(
                "格① 读数陈旧：check@%s 早于建单 %s（旧绿不算数）" % (latest[0], created_at)
            )

    # ── 格②③ 账本侧闭环 ─────────────────────────────────────────────────────────
    for bid in bugs:
        seg = segs.get(bid)
        if seg is None:
            problems.append("格③ 账本无 %s 条目（任务点名了它，账本查不到）" % bid)
            continue
        st, body = seg
        if st != "FIXED":
            problems.append("格③ %s 抬头仍是 %s（未标 FIXED）" % (bid, st))
        if bid not in named:
            problems.append("格③ %s 无点名小记（缺 `### FIXED(... / %s)`）" % (bid, bid))
        if not (any(tok in body for tok in LOCK_POSITIVE) or any(tok in body for tok in LOCK_NEGATIVE)):
            problems.append("格② %s 段内无回归锁说明（点名 `*_test.mbt` 或写明不需锁）" % bid)
    return bugs, problems


def read_pool(db_path: str):
    """只读池：返回 (tasks, specs, problem)。tasks 每条 = dict；specs = {task_id: [(ts,status,id)]}。"""
    if not os.path.exists(db_path):
        return [], {}, ["读不到池 %s（判据无法自证，不报绿）" % db_path]
    try:
        con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    except Exception as e:  # noqa: BLE001
        return [], {}, ["打开池失败：%s" % e]
    try:
        tcols = [c[1] for c in con.execute("pragma table_info(tasks)")]
        need = ("id", "status", "description", "created_at")
        missing = [c for c in need if c not in tcols]
        if missing:
            return [], {}, ["tasks 表缺列 %s —— 池结构变了，判据拒绝出数" % missing]
        tasks = [
            dict(zip(need, r))
            for r in con.execute(
                "select id,status,description,created_at from tasks"
            )
        ]
        specs: dict[str, list] = {}
        scols = [c[1] for c in con.execute("pragma table_info(specs)")]
        if all(c in scols for c in ("task_id", "spec_type", "status", "created_at", "id")):
            for tid, st, ca, sid in con.execute(
                "select task_id,status,created_at,id from specs where spec_type='check'"
            ):
                specs.setdefault(tid or "", []).append((ca or "", st or "", sid or ""))
        else:
            return [], {}, ["specs 表缺列 —— 全绿读数无数据源，判据拒绝出数"]
    finally:
        con.close()
    return tasks, specs, []


def build_surface(tasks, _segs):
    """验收面 = 终态任务 ∩ 描述里点名了 BUG-n。返回 (accepted, referenced_not_done)。

    **只认正向关联**（任务描述里的 `BUG-n`）。刻意**不收**账本 `- task_id:` 反向关联，
    实测理由：`memory/bugs.md` 里 143 条 `- task_id:` 指向的 tid 有 97 个去重值，
    其中落在本池的 45 个、且**绝大多数是编号复用的历史任务**
    （`T0r2`…`T0r51` 那批已不在本池；现存同 id 任务是早期迭代留下的同名行）。
    把它收进来会一次性拖进 43 条「早已 FIXED 但从未走 run_check」的历史条目（19 条缺格①），
    那是**存量回溯**而不是「已派修复项闭环」—— 本件只对新口径生效、不追溯存量
    （沿用 `bug_fix` R105 既定裁决，242 条历史自由文本 evidence 同理不硬判）。

    只对终态（已完成 / 待验收）入面 —— 未完成的一律不入，但**计数报出**：
    没做的修复单不该被判「没闭环」，否则每轮巡检都会被一张还没人认领的单染红，
    那是门禁在管派发而不是管闭环。
    """
    accepted, referenced_not_done = [], []
    for t in tasks:
        tid, desc = t["id"], t.get("description") or ""
        bugs = sorted({"BUG-" + b for b in BUG_REF_RE.findall(desc)}, key=_num_key)
        if not bugs:
            continue
        if t.get("status") not in DONE_STATUSES:
            referenced_not_done.append((tid, t.get("status"), bugs))
            continue
        accepted.append(dict(t, refs=bugs))
    return accepted, referenced_not_done


def evaluate(tasks, specs, segs, named):
    """三格核对。返回 dict：accepted / problems / stats。"""
    accepted, not_done = build_surface(tasks, segs)
    per_task, problems = [], []
    for t in accepted:
        bugs, probs = judge_task(
            t["id"], t.get("description") or "", t.get("status", ""),
            t.get("created_at", ""), specs.get(t["id"], []), segs, named,
        )
        per_task.append((t, bugs, probs))
        problems.extend("[%s] %s" % (t["id"], p) for p in probs)
    return {
        "accepted": per_task,
        "problems": problems,
        "not_done": not_done,
        "n_tasks": len(tasks),
    }


def render(ev) -> int:
    print("验收面任务：%d 条（池内共 %d 条）" % (len(ev["accepted"]), ev["n_tasks"]))
    for t, bugs, probs in ev["accepted"]:
        print("  %-8s %-6s 引用=%s 缺格=%d"
              % (t["id"], t.get("status"), ",".join(bugs) or "-", len(probs)))
    if ev["not_done"]:
        print("点名了 BUG 号但**未入验收面**（未完成，不判红、只计数）：%s"
              % ", ".join("%s(%s,%s)" % x for x in ev["not_done"]))
    if not ev["accepted"]:
        # 空面不是「全闭环」也不是「判据坏」：现状就是没有已终态的修复单（T0r123 待领取）。
        # 打 PASS_EMPTY 并回 0，让「真空净」与 rc=2 的「判据无法自证」可区分。
        print("\nPASS_EMPTY 验收面当前为空（无已终态的修复单）—— 不误红，也不冒充全闭环")
        return 0
    if ev["problems"]:
        print("\n缺格清单：")
        for p in ev["problems"]:
            print("  - " + p)
        return 1
    print("\nPASS 验收面全闭环（三格齐全）")
    return 0


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    ap = argparse.ArgumentParser(
        description="修复闭环门禁：已派修复单的三格验收口径核对（只读池 + 只读账本）",
        add_help=True,
    )
    ap.add_argument("--db", default=DEFAULT_DB, help="autoplan 池 sqlite（默认 .fist-mbt/data/autoplan.db）")
    ap.add_argument("--bugs", default=DEFAULT_BUGS, help="缺陷账本路径（默认 memory/bugs.md）")
    ap.add_argument("--selftest", action="store_true", help="合成夹具自检（零 IO、零网络）")
    args, unknown = ap.parse_known_args(argv)
    if unknown:
        # R207：未知旗标必须硬拒，否则拼错自检开关 = 静默跑真检查还看着像绿的。
        print("[FATAL] 未知参数 %s（rc=2）" % " ".join(unknown))
        return 2
    if args.selftest:
        return selftest()

    tasks, specs, prob = read_pool(args.db)
    if prob:
        print("[FATAL] " + prob[0])
        return 2
    try:
        text = io.open(args.bugs, encoding="utf-8", errors="replace").read()
    except IOError as e:
        print("[FATAL] 读不到账本 %s：%s（rc=2）" % (args.bugs, e))
        return 2
    segs, named, lprob = parse_ledger(text)
    if lprob:
        print("[FATAL] " + lprob[0])
        return 2

    ev = evaluate(tasks, specs, segs, named)
    # 空面**不是自拒**：验收面为空是合法现状（池内唯一点名 BUG-n 的单 T0r123 仍是待领取），
    # 判据结构问题另有 rc=2 兜底（池/账本读不到、条目数与状态数不符）。
    return render(ev)


def _fx(name, ts, status="passed"):
    """check 读数夹具元素：(created_at, status, id)。"""
    return (ts, status, "check:%s:r1" % name)


FIX_CLEAN_TEXT = (
    "## BUG-900 [2026-11-20T00:00:00Z] [high] FIXED\n"
    "- 修复方向：ROLLBACK 走 execute+finalize\n"
    "- evidence: src/store/store_fb_test.mbt 新增回归锁，变异对照必红\n"
    "### FIXED(2026-11-25T12:00:00Z / BUG-900)\n"
    "\n"
)


def selftest() -> int:
    """合成夹具格：全部走 `judge_task` / `build_surface` / `parse_ledger` / `evaluate` 本体。

    零读盘、零网络、零子进程。含**两处注入式变异对照**（判例-29/30：改坏的是机制，
    断言必须翻转；只断言正常路径的锁证明不了它在看）：
      M1 `_stale` 恒 False ⇒ 原本因陈旧判红的那格必须转绿；
      M2 抽掉 `_test.mbt` 点名 ⇒ 原本合规的那格必须转红。
    """
    cells = []

    def cell(name, got, want):
        cells.append((name, got == want, got, want))
        return got == want

    CLEAN = "## BUG-900 [2026-11-20T00:00:00Z] [high] FIXED\n" \
            "- evidence: store_fb_test.mbt 新增回归锁\n" \
            "### FIXED(2026-11-25T12:00:00Z / BUG-900)\n\n"

    def judge(text, specs, created="2026-11-25T00:00:00Z", desc="修 BUG-900", tid="T0x"):
        segs, named, lp = parse_ledger(text)
        assert not lp, lp
        return judge_task(tid, desc, "已完成", created, specs, segs, named)[1]

    base = [_fx("T0x", "2026-11-25T05:00:00Z")]
    ok = True
    ok &= cell("clean-three-gates-pass", judge(CLEAN, base), [])

    # 逐格违例
    p = judge(CLEAN, [])
    ok &= cell("gate1-missing-record-flagged", any("格①" in x for x in p), True)
    p = judge(CLEAN, [_fx("T0x", "2026-11-25T05:00:00Z", "failed")])
    ok &= cell("gate1-failed-latest-flagged", any("格①" in x for x in p), True)
    p = judge(CLEAN, [_fx("T0x", "2026-11-24T00:00:00Z")])
    ok &= cell("gate1-stale-flagged", any("格①" in x for x in p), True)
    p = judge(CLEAN.replace("FIXED\n", "OPEN\n"), base)
    ok &= cell("gate3-open-flagged", any("格③" in x and "OPEN" in x for x in p), True)
    p = judge(CLEAN.replace("### FIXED(2026-11-25T12:00:00Z / BUG-900)\n", ""), base)
    ok &= cell("gate3-no-note-flagged", any("小记" in x for x in p), True)
    p = judge(CLEAN.replace("- evidence: store_fb_test.mbt 新增回归锁\n",
                            "- evidence: 手工核过，未加锁\n"), base)
    ok &= cell("gate2-no-lock-flagged", any("格②" in x for x in p), True)
    ok &= cell("gate2-negative-wording-ok",
               judge(CLEAN.replace("store_fb_test.mbt 新增回归锁", "本修复不需锁"), base), [])

    # ── 变异对照 M1：把 `_stale` 抽掉，陈旧那格必须转绿（证明门真读了这个判定）──
    orig_stale = globals()["_stale"]
    globals()["_stale"] = lambda a, b: False
    try:
        p_m1 = judge(CLEAN, [_fx("T0x", "2026-11-24T00:00:00Z")])
    finally:
        globals()["_stale"] = orig_stale
    ok &= cell("mutation-M1-stale-check-disabled-turns-green",
               any("陈旧" in x for x in p_m1), False)

    # ── 变异对照 M2：抽掉锁点名，合规格必须转红（判例-30：机制格落在实现上）──
    p_m2 = judge(CLEAN.replace("store_fb_test.mbt 新增回归锁", "未加锁"), base)
    ok &= cell("mutation-M2-lock-token-removed-turns-red",
               any("格②" in x for x in p_m2), True)

    # ── 变异对照 M3：段边界退化（只按「下一条抬头」切）⇒ 跨段落款被吞进前条，
    #    格② 会拿邻条的话充数 —— 本格断言修复后的边界确实挡住了它（判例-29）──
    CROSS = ("## BUG-800 [2026-11-20T00:00:00Z] [high] FIXED\n"
             "- evidence: 未加锁（本条**刻意不写**锁 token）\n"
             "\n"
             "### FIXED(2026-11-25T12:00:00Z / BUG-799)\n"
             "BUG-799 在 store_x_test.mbt 加了回归锁\n")
    p_m3 = judge(CROSS, base, tid="T0m", desc="修 BUG-800")
    ok &= cell("mutation-M3-cross-segment-note-not-borrowed",
               any("格②" in x for x in p_m3), True)
    segs_cross, _, _ = parse_ledger(CROSS)
    ok &= cell("mutation-M3b-boundary-stops-at-next-note",
               ("store_x_test" in segs_cross.get("BUG-800", ("", ""))[1]), False)

    # 反向对照：未完成状态不入面（否则每轮都被没认领的单染红）
    acc, not_done = build_surface(
        [{"id": "T0y", "status": "待领取", "description": "P0 修复单 · BUG-652"}],
        parse_ledger(FIX_CLEAN_TEXT)[0])
    ok &= cell("not-done-task-not-in-surface",
               (len(acc), [(x[0], x[1]) for x in not_done]), (0, [("T0y", "待领取")]))

    # 空面 / 账本不可解析 → 自拒（rc 契约由 main 承担，这里验 evaluate 与 parse_ledger）
    ev = evaluate([{"id": "T0z", "status": "执行中", "description": "BUG-1"}], {}, set(), set())
    ok &= cell("empty-surface-evaluable", (len(ev["accepted"]), len(ev["problems"])), (0, 0))
    _, _, lp = parse_ledger("## BUG-x [bad\n")
    ok &= cell("unparseable-ledger-self-refuses", bool(lp), True)
    segs, named, lp = parse_ledger(FIX_CLEAN_TEXT)
    ok &= cell("ledger-parses-status-and-note", (bool(segs), bool(named)), (True, True))

    bad = [c for c in cells if not c[1]]
    if bad:
        for name, _, got, want in bad:
            print("SELFTEST FAIL [%s] 期望=%r 实际=%r" % (name, want, got))
        print("SELFTEST FAIL %d/%d 格" % (len(bad), len(cells)))
        return 1
    # 汇总行**从已执行格子名反解**（J10：自述==实现；手写计数就是下一颗漂移雷）。
    fam: dict[str, int] = {}
    for name, _ok, _got, _want in cells:
        if name.startswith("gate"):
            key = "三格违例"
        elif name.startswith("mutation"):
            key = "变异对照"
        elif name.startswith(("clean-", "not-done-")):
            key = "反向对照"
        else:
            key = "自拒与解析"
        fam[key] = fam.get(key, 0) + 1
    print("SELFTEST OK（%d 格：%s）"
          % (len(cells), " / ".join("%s %d" % (k, v) for k, v in fam.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
