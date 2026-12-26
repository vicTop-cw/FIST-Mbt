#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/test_plan_guards.py — autoplan.py `drop` 的归位校验 / 守卫单测（T0r30）。

**为什么单独一份**：`scripts/autoplan.py` 自带的 `--selftest` 只覆盖 `parse_plan` 的双类目
与 `plan_zone` 的归属三格；`cmd_drop` 的两道拒绝门（非统一计划目录且无 `--force`、解析后
无可执行项）与定案后的**文件归位迁移**（draft → active）此前零自动化——命令行 argparse
面要真跑一遍才算数，而手写电池里没有这一格。本文件把这三条补上。

**怎么不碰真仓库**：`cmd_drop` / `cmd_finalize` 落的是模块级常量 `PLAN_DRAFT_DIR` /
`PLAN_ACTIVE_DIR` / `PLANS_FILE`（默认指向 `<repo>/.fist-mbt/data/` 与
`fist-mbt/plan/{draft,active}`）。每个用例把它们 monkeypatch 进 `TemporaryDirectory`
⇒ 只有临时目录被写，仓库的 plans 台账一个字节都不动。

**退出码契约（对齐本仓 0/1/2）**：0 = 全部断言通过 / 1 = 有断言失败（逐格点名）/
2 = 判据无法自证（读不到被测模块、或一格都没跑到——空转不许报绿）。
未知旗标由 argparse 硬拒（rc=2，R207：拼错旗标不得静默落进真检查分支）。

用法：
    python scripts/test_plan_guards.py             # 全量单测（裸跑即可）
    python scripts/test_plan_guards.py --selftest  # 同上；供 run_guards 电池调用
"""
import argparse
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SELF = os.path.basename(os.path.abspath(__file__))
TARGET = os.path.join(HERE, "autoplan.py")

RESULTS = []          # (name, ok, detail)


def load_autoplan():
    """从文件现读加载 autoplan.py（入口在 `__main__` 里，import 期无副作用）。"""
    if not os.path.isfile(TARGET):
        return None
    spec = importlib.util.spec_from_file_location("autoplan_under_test", TARGET)
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
    except BaseException as e:                       # noqa: BLE001 - 加载失败即自拒
        return e
    return mod


def load_variant(src_text, mutate):
    """把源码副本改坏后 exec 成新模块对象（**不改盘上的真 autoplan.py**）。

    变异对照（判例-29/30）用：证明锁在「代码」上看，而不是在注释或某条实现路径上。
    """
    ns = {"__name__": "autoplan_variant", "__file__": TARGET}
    code = mutate(src_text)
    assert code != src_text, "变异点没落到代码行（判例-30：不许只改注释）"
    exec(compile(code, "<autoplan-variant>", "exec"), ns)   # noqa: S102 - 自造夹具
    return ns


def check(name, fn, ap, tmp):
    """跑一格并记账；异常也算该格失败（不是整轮崩掉）。"""
    try:
        fn(ap, tmp)
        RESULTS.append((name, True, ""))
    except AssertionError as e:
        RESULTS.append((name, False, str(e)))
    except BaseException as e:                       # noqa: BLE001
        RESULTS.append((name, False, "%s: %s" % (type(e).__name__, e)))


def write(tmp, rel_parts, text):
    """在 tmp 下按 rel_parts 建父目录并写内容，返回绝对路径。"""
    path = os.path.join(tmp, *rel_parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    io.open(path, "w", encoding="utf-8").write(text)
    return path


# ══════════════════════════════════════════════════════════════════
# 一、plan_zone：归位判定（draft / active / 区外）
# ══════════════════════════════════════════════════════════════════

def t_zone_draft(ap, tmp):
    bind(ap, tmp)
    p = write(tmp, ("plan", "draft", "p1.md"), "- [ ] x\n")
    assert ap.plan_zone(p) == "draft", ap.plan_zone(p)
    assert ap.plan_zone(str(Path(p).parent)) == "draft", "目录自身也算区内"


def t_zone_active(ap, tmp):
    bind(ap, tmp)
    p = write(tmp, ("plan", "active", "p1.md"), "- [ ] x\n")
    assert ap.plan_zone(p) == "active", ap.plan_zone(p)


def t_zone_outside_is_empty(ap, tmp):
    """区外必须回空串——drop 的拒绝门就靠这个 falsy 值。"""
    p = write(tmp, ("stray", "x.md"), "- [ ] x\n")
    assert ap.plan_zone(p) == "", repr(ap.plan_zone(p))


def t_zone_traversal_not_draft(ap, tmp):
    """前缀相同的兄弟目录（`draft-evil`）不是 draft。"""
    p = write(tmp, ("plan", "draft-evil", "p.md"), "- [ ] x\n")
    assert ap.plan_zone(p) == "", repr(ap.plan_zone(p))


# ══════════════════════════════════════════════════════════════════
# 二、parse_plan：只认行首 strip 后的两种记号
# ══════════════════════════════════════════════════════════════════

def t_parse_two_kinds(ap, tmp):
    p = write(tmp, ("plan", "draft", "a.md"), "- [ ] alpha\n? d1\n")
    items = ap.parse_plan(p)
    assert [i["text"] for i in items] == ["alpha", "d1"], items
    assert [i["kind"] for i in items] == ["work", "decision"], items


def t_parse_ignores_prose_and_done(ap, tmp):
    """散文行 / 已完成勾选项不进条目面（`- [x]` 不是待办）。"""
    p = write(tmp, ("plan", "draft", "b.md"), "标题\n\n- [x] done\n正文 prose\n- [ ] todo\n")
    assert [i["text"] for i in ap.parse_plan(p)] == ["todo"], ap.parse_plan(p)


def t_parse_empty_items(ap, tmp):
    p = write(tmp, ("plan", "draft", "c.md"), "# 只有标题\n")
    assert ap.parse_plan(p) == [], "空条目面 ⇒ drop 的『没有可执行项』门必须拦下"


def t_it_kind_counts(ap, tmp):
    s = io.open(TARGET, encoding="utf-8").read()
    items = [{"kind": "work"}, {"kind": "work"}, {"kind": "decision"}]
    assert ap.it_kind(items) == "工作项 2 / 裁决项 1", ap.it_kind(items)
    assert s.count("def it_kind") == 1


# ══════════════════════════════════════════════════════════════════
# 三、cmd_drop：两道拒绝门 + 正常登记
# ══════════════════════════════════════════════════════════════════

def bind(ap, tmp):
    """把 drop/finalize 的落盘面改道进 tmp。"""
    ap.PLAN_DRAFT_DIR = Path(tmp) / "plan" / "draft"
    ap.PLAN_ACTIVE_DIR = Path(tmp) / "plan" / "active"
    os.makedirs(ap.PLAN_DRAFT_DIR)
    os.makedirs(ap.PLAN_ACTIVE_DIR)
    ap.PLANS_FILE = Path(tmp) / "plans.json"


def run_main(ap, argv):
    """真走 main() 的 argparse 面（不另造一个解析器冒充调用面，判例-29）。"""
    old = sys.argv
    sys.argv = ["autoplan.py"] + list(argv)
    try:
        ap.main()
    finally:
        sys.argv = old


def expect_exit(fn, needle):
    try:
        fn()
    except SystemExit as e:
        msg = str(e)
        assert needle in msg, "消息里没有 %r，实测=%r" % (needle, msg)
        return msg
    raise AssertionError("应当 SystemExit 拒绝，实际正常返回")


def t_drop_refuses_outside_dir(ap, tmp):
    bind(ap, tmp)
    stray = write(tmp, ("stray", "x.md"), "- [ ] x\n")
    msg = expect_exit(lambda: ap.cmd_drop("http://127.0.0.1:1", "k", stray),
                      "归位提示")
    assert "git mv" in msg, "归位提示必须给出可操作动作：%r" % msg


def t_drop_force_still_needs_items(ap, tmp):
    """--force 只放行「不在计划树」，不放行「没有可执行项」——两道门彼此独立。"""
    bind(ap, tmp)
    stray = write(tmp, ("stray", "blank.md"), "# 无条目\n")
    expect_exit(lambda: ap.cmd_drop("http://127.0.0.1:1", "k", stray, force=True),
                "没有可执行项")


def t_drop_empty_in_draft(ap, tmp):
    bind(ap, tmp)
    blank = write(tmp, ("plan", "draft", "blank.md"), "# 空\n")
    expect_exit(lambda: ap.cmd_drop("http://127.0.0.1:1", "k", blank),
                "没有可执行项")


def t_drop_happy_path_records_plan(ap, tmp):
    bind(ap, tmp)
    src = write(tmp, ("plan", "draft", "p1.md"), "- [ ] 事项一\n? 裁决一\n")
    ap.cmd_drop("http://127.0.0.1:1", "k", src)
    assert os.path.isfile(ap.PLANS_FILE), "登记后必须写出 plans 文件"
    doc = json.loads(io.open(ap.PLANS_FILE, encoding="utf-8").read())
    rec = doc["P1"]
    assert rec["state"] == "draft", rec
    assert rec["title"] == "p1", rec
    assert rec["file"] == src, rec
    assert [i["text"] for i in rec["items"]] == ["事项一", "裁决一"], rec["items"]
    assert all(i["task_id"] is None and i["item_status"] is None for i in rec["items"]), rec
    # 编号递增而不是覆盖（同一份计划再 drop 一次）
    ap.cmd_drop("http://127.0.0.1:1", "k", src)
    again = json.loads(io.open(ap.PLANS_FILE, encoding="utf-8").read())
    assert sorted(again) == ["P1", "P2"], sorted(again)


def t_drop_argparse_face_wiring(ap, tmp):
    """入口面：真跑 main()，`--service` 全局旗标 + `drop <plan>` + `--force` 必须真的接得上。"""
    bind(ap, tmp)
    ap.load_key = lambda: "k"
    # 不带 --force：区外计划必须被拒（argparse 之后仍然走到归位门）
    stray = write(tmp, ("stray", "y.md"), "- [ ] y\n")
    expect_exit(lambda: run_main(ap, ["--service", "http://127.0.0.1:1",
                                      "drop", stray]), "归位提示")
    # 带 --force：就地登记成功
    run_main(ap, ["--service", "http://127.0.0.1:1", "drop", stray, "--force"])
    doc = json.loads(io.open(ap.PLANS_FILE, encoding="utf-8").read())
    assert "P1" in doc and doc["P1"]["file"] == stray, doc
    # 缺 --force 且计划为空：第二道门仍要拦（证明 --force 不是一把万能钥匙）
    blank = write(tmp, ("stray", "z.md"), "# 空\n")
    expect_exit(lambda: run_main(ap, ["drop", blank, "--force"]), "没有可执行项")


# ══════════════════════════════════════════════════════════════════
# 四、归位迁移（finalize）：定案后把文件从 draft 挪进 active
# ══════════════════════════════════════════════════════════════════

DST_MARK = "dst = PLAN_ACTIVE_DIR / src.name"
SHORT_MARK = "if dst.resolve() != src.resolve():"
MARK_FILE_REWRITE = 'p["file"] = str(dst)'


def impl_lines(_ap, mark):
    """源码里 strip 后恰等于 mark 的行（^ 语义的行首锚定由 strip+全等替代，
    避开缩进漂移；同时天然排除注释——注释行 strip 后不会与代码全等）。"""
    src = io.open(TARGET, encoding="utf-8").read()
    return [ln for ln in src.splitlines() if ln.strip() == mark]


def stage_finalize(ap, tmp, src_text, extra=None):
    """备好 finalize 的运行时：plans 台账 + draft 里的计划文件 + 假 call。"""
    bind(ap, tmp)
    src = write(tmp, ("plan", "draft", "q.md"), src_text)
    plans = {"P9": {"title": "q", "file": src, "state": "draft",
                    "items": [{"kind": "work", "text": "任务", "task_id": None,
                               "item_status": None}],
                    "created_at": "2026-11-24T00:00:00Z", "finalized_at": "",
                    "closed_at": "", "abort_reason": ""}}
    if extra:
        plans.update(extra)
    io.open(ap.PLANS_FILE, "w", encoding="utf-8").write(
        json.dumps(plans, ensure_ascii=False, indent=2))
    calls = []
    ap.call = lambda base, key, name, arguments: calls.append((name, dict(arguments))) or {
        "task_id": "T-STAGE"}
    return src, calls


def t_finalize_move_impl_present(ap, tmp):
    """机制格：归位登记的三行实现必须各恰有 1 处（实现路径格，判例-29 要的那一格）。

    T0r157：初稿区与执行区物理同层（都在 plans/ 根）⇒ 机制从「跨目录 replace」变成
    「同目录幂等短路 + 台账改写」。锁跟着改指新机制，否则它会去钉一个已不存在的动作。"""
    assert len(impl_lines(ap, DST_MARK)) == 1, "归位目标行数 != 1"
    assert len(impl_lines(ap, SHORT_MARK)) == 1, "同目录短路行数 != 1"
    assert len(impl_lines(ap, MARK_FILE_REWRITE)) == 1, "台账 file 改写行数 != 1"


def t_finalize_clean_same_level_idempotent(ap, tmp):
    """反向对照（干净真源不误伤）：T0r157 合并同层后，finalize 不得搬走计划文件、
    必须改写台账 file、且原文件仍在 plans/ 根。"""
    src, calls = stage_finalize(ap, tmp, "- [ ] a\n? b\n")
    # T0r157 同层布局：执行区与初稿区物理同层（都在 plans 根）。通用夹具 bind()
    # 绑的是旧布局（draft/active 分离），本格先收紧为同层形状再触发 finalize，
    # 否则夹具自身就把原文件搬走了（锁的不是被测代码而是夹具的旧布局）。
    ap.PLAN_ACTIVE_DIR = ap.PLAN_DRAFT_DIR
    ap.cmd_finalize("http://127.0.0.1:1", "k", "P9")
    dst = os.path.join(ap.PLAN_ACTIVE_DIR, "q.md")
    assert os.path.isfile(dst), "归位目标缺失（不该发生）"
    assert os.path.exists(src), "同层归位把原文件弄丢了（SameFileError 的前兆）"
    assert os.path.abspath(src) == os.path.abspath(dst), \
        "T0r157 下初稿与执行区必须同层，实测 src=%s dst=%s" % (src, dst)
    doc = json.loads(io.open(ap.PLANS_FILE, encoding="utf-8").read())
    assert doc["P9"]["state"] == "active", doc["P9"]
    assert doc["P9"]["file"] == dst, doc["P9"]["file"]
    assert any(n == "publish" for n, _ in calls), calls


def t_finalize_mutation_detected(ap, tmp):
    """变异对照（判例-29/30）：把归位目标改指回初稿目录 ⇒ 行为必须变化
    （文件留在初稿侧，不落执行区，台账 file 指向初稿路径）。

    这一格刻意保留**两区分离**的夹具：T0r157 合并同层后 `dst` 与 `src` 是同一个
    字符串，任何「路径相等」式断言都会退化成恒真（POSIX 上 `os.replace(x, x)` 还是
    成功 no-op）⇒ 那把尺就看不出变异。分离夹具下 `replace` 真的搬文件，变异可被观测。"""
    src_text = io.open(TARGET, encoding="utf-8").read()
    mutated = src_text.replace(DST_MARK, "dst = PLAN_DRAFT_DIR / src.name", 1)
    assert mutated != src_text, "变异点没落到代码行（判例-30：不许只改注释）"
    ns = load_variant(src_text, lambda s: s.replace(DST_MARK, "dst = PLAN_DRAFT_DIR / src.name", 1))
    t = tempfile.mkdtemp(dir=tmp)
    draft = os.path.join(t, "plan", "draft")
    active = os.path.join(t, "plan", "active")
    os.makedirs(draft)
    os.makedirs(active)
    f = write(t, ("plan", "draft", "q.md"), "- [ ] a\n? b\n")
    io.open(os.path.join(t, "plans.json"), "w", encoding="utf-8").write(json.dumps(
        {"P9": {"title": "q", "file": f, "state": "draft",
                "items": [{"kind": "work", "text": "任务", "task_id": None,
                           "item_status": None}],
                "created_at": "2026-11-24T00:00:00Z", "finalized_at": "",
                "closed_at": "", "abort_reason": ""}}, ensure_ascii=False))
    ns["PLAN_DRAFT_DIR"] = Path(draft)
    ns["PLAN_ACTIVE_DIR"] = Path(active)
    ns["PLANS_FILE"] = Path(t) / "plans.json"
    ns["call"] = lambda base, key, name, arguments: {"task_id": "T-MUT"}
    ns["cmd_finalize"]("http://127.0.0.1:1", "k", "P9")
    assert os.path.isfile(f), "变异体弄丢了原文件"
    assert not os.path.exists(os.path.join(active, "q.md")), \
        "变异体仍把文件搬进了执行区 ⇒ 锁失效（它在看实现路径而不是代码）"
    doc = json.loads(io.open(os.path.join(t, "plans.json"), encoding="utf-8").read())
    assert doc["P9"]["file"] == f, doc["P9"]["file"]


# ══════════════════════════════════════════════════════════════════

CASES = [
    ("zone-draft", t_zone_draft),
    ("zone-active", t_zone_active),
    ("zone-outside-is-empty", t_zone_outside_is_empty),
    ("zone-traversal-not-draft", t_zone_traversal_not_draft),
    ("parse-two-kinds", t_parse_two_kinds),
    ("parse-ignores-prose-and-done", t_parse_ignores_prose_and_done),
    ("parse-empty-items", t_parse_empty_items),
    ("it-kind-counts", t_it_kind_counts),
    ("drop-refuses-outside-dir", t_drop_refuses_outside_dir),
    ("drop-force-still-needs-items", t_drop_force_still_needs_items),
    ("drop-empty-in-draft", t_drop_empty_in_draft),
    ("drop-happy-path", t_drop_happy_path_records_plan),
    ("drop-argparse-face-wiring", t_drop_argparse_face_wiring),
    ("finalize-move-impl-present", t_finalize_move_impl_present),
    ("finalize-clean-same-level-idempotent", t_finalize_clean_same_level_idempotent),
    ("finalize-mutation-detected", t_finalize_mutation_detected),
]


def run_all():
    loaded = load_autoplan()
    if loaded is None or isinstance(loaded, BaseException):
        print("FATAL: 读不到被测模块 %s（%r）—— 判据无法自证" % (TARGET, loaded))
        return 2
    ap = loaded
    for name, fn in CASES:
        with tempfile.TemporaryDirectory(prefix="t0r30_") as tmp:
            check(name, fn, ap, tmp)
    bad = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print("%s %s%s" % ("PASS" if ok else "FAIL", name,
                           (" | " + detail) if detail and not ok else ""))
    print("Total checks: %d, passed: %d, failed: %d"
          % (len(RESULTS), len(RESULTS) - len(bad), len(bad)))
    if not RESULTS:
        print("FATAL: 一格都没跑到 —— 判据无法自证")
        return 2
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="autoplan.py drop 归位/守卫单测（T0r30）")
    ap.add_argument("--selftest", action="store_true", help="跑本文件自身单测（语义同裸跑）")
    a = ap.parse_args(argv)
    return run_all()


if __name__ == "__main__":
    sys.exit(main())
