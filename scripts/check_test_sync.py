#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/check_test_sync.py — 测试总数单一真源一致守卫（CI JS 轨）。

唯一真源 = moon test 的实测通过总数（从测试日志或直接参数传入）。

**BUG-50 收口：判据从「白名单存在性」升级为「全量一致性」**
旧版只核对"实测数出现在指定 4 份文档里"，这个形状天然测不到
"第 5 份文档写着别的数"（docs/agent-map.md 曾写着 316 而实测 406 却长绿）。
现在双向判：
  R1 反向扫**全部现状面文档**，凡"测试总数声明"（窄口径，见下）必须 == 实测数，
     否则红；合法的历史数/别的 target 必须在 EXEMPT 表里逐条点名（file, 数, 理由）。
  R2 正向要求 must-carry 文档必须携带实测数（防止有人把声明整段删掉来"消解"违例）。
  R3 防空转：扫描面里必须至少命中 1 条与实测数一致的声明，否则判红
     （文档改写法把正则饿死 = 判据失效，不是"没问题"）。
  R4 豁免表条目必须仍被命中（豁免失效 = 表在说谎）。
  R5 豁免表棘轮：条数只许降不许升（防「记进 EXEMPT 代替改对文档」）。
  R6 quickstart 回显行（`README.md` / `README_EN.md`）：**围栏代码块里也照判** ——
     R1 按设计跳过围栏（放过教学假读数），可这两份文件的 `# → Total tests: N, passed: M`
     就住在围栏里，是用户直接复制的基线；两份都不含回显行 ⇒ 自拒（没抓到 ≠ 没问题）。

窄口径（宁少不误，避免把引文/年份/编号当声明）：
  A) 等值对 N/N（`/`、`／`、`╱` 三种分隔符）且同行出现测试语义关键词
  B) `N 项|个|条 [测试|用例] 全绿|通过|passed`
  C) `total=N`
  D) 日志回显 `Total tests: N, passed: N`（两个数各算一条声明，缺一即红）
  E) `N-test`（如 `1348-test JS suite`；前导不得是字母/数字/点/斜杠/连字符，
     否则 `v0.3.9-test`、`2026-10-21-test-report.md` 这类版本号/日期文件名会被误抓）
  F) `(N aligned`（括号引导的英文对照短语，如 `check_test_sync (1348 aligned ...)`）
不等值对（如 105/104、1986/1997、22/30）一律**不算**声明。

历史记录豁免（按路径类别，不逐条点名）：`memory/`、`reports/`、`CHANGELOG.md`、
`docs/superpowers/plans/`，以及文件名以 `YYYY-MM-DD` 开头的文件 —— 这些是按日期
追加的既成记录，改写它们等于伪造历史。

用法：
  python scripts/check_test_sync.py <moon_test_log>          # 从日志提取 "Total tests: N, passed: N, failed: F"
  python scripts/check_test_sync.py --total 439              # 直接给总数
  python scripts/check_test_sync.py --selftest               # 违例对照：证明本判据会红（含"自洽的谎"型）

任一违例即 FAIL（退出码非 0）。R1 的豁免表条目若已失效（不再命中任何声明）同样 FAIL。

退出码契约（R178，对齐本仓 0/1/2 分档）：
  0 = 现状面声明全部等于实测；
  1 = **违例在场**（R1~R6 任一条，或日志面未全绿 `passed != Total tests` / `failed != 0`）；
  2 = **判据无法自证**（没给 `<moon_test_log>` 也没给 `--total`、日志文件不存在、
      日志里解析不到汇总行、**R6 在 `README.md` / `README_EN.md` 都找不到回显行**）——这三种情况下判据连实测数都没拿到，报 1 就是拿"没跑到"
      冒用"跑出来有缺陷"。R175 实测踩过：漏传实参得 rc=1，被读成一条预存红写进了报告。

**⚠️ rc=0 是两种意思，别只读退出码（N4 / T0r772）**
 rc=0 既可能是「真干净」，也可能是「**有违例但被 BUG-425 降级放行了**」——
 后者的实测形态：stdout 先打印 `FAIL 测试总数一致性守卫…` 列出全部违例，
 然后一行 `ADVISORY 上述 N 条违例不判红（工作树脏）`，**退出码仍是 0**。
 CI 只读 `$?` 会把「25 条真违例被放行」读成绿灯。

 ⇒ 因此本判据**每次判定末尾必打一行机器可读信号**（见 `dirty_tree_marker()`）：

     DIRTY_TREE_DEGRADED released=<N> dirty=<M> strict=<0|1>

 消费口径（CI 侧一行即可）：`released > 0` ⇒ **本轮有 N 条违例没被判红**，
 必须把它当红（或加 `--strict` 复跑）。`dirty` 是当时观测到的脏 `*.mbt` 条数，
 `strict` 记本轮是否走了强制闸。`released=0` ⇒ 没有违例被放行。

**BUG-350**：日志面判绿必须看 passed/failed，不能只取 `Total tests`——否则
`Total tests: 1347, passed: 3, failed: 1344` 这种"几乎全挂"的日志照样 PASS。
现行口径：`passed == Total tests` 且 `failed == 0`；旧格式不写 failed 时只校验 passed==total。

**BUG-382**：口径 E/F 是文档同步时**人工 grep 才发现的两种真实声明形状**
（README_EN 的 `1348-test` 与 `(1348 aligned`）——上一轮守卫对它们完全静默，
"没命中"被读成了"没问题"。补形状同批带反向对照：版本号 `v0.3.9-test` 与日期文件名
`2026-10-21-test-report.md` 不误红（前导字符排除词字符/点/斜杠/连字符）。
同轮的变异自检还抓出**自检层的假绿**：`run_case` 失败时返回 `(None, None)`，而所有调用点都写
`if run_case(...) is None` ⇒ 文档面变异只打印 FAIL 行、`selftest()` 仍一路走到 rc=0。失败路径
改为返回 `None`，并在末尾加一格「退出码传导」把这条形状钉住（旧版下该格当场红）。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
# 判例-25：测试数快照的源码面锚点只有一份真源（scripts/badge_anchor.py），
# 与 check_badge 共用；本尺只**调用**不复制。
import _badge_anchor as badge_anchor  # noqa: E402  (判例-25：锚点单一真源，_ 前缀=内部共享模块)


def anchor_problems(snapshot_path, cwd=None):
    """透传共用模块（`_anchor` 可被自检换成桩，证明本尺确实走了它——判例-29）。"""
    return _anchor.anchor_problems(snapshot_path, cwd=cwd)


def run_fresh(snapshot_path, cwd=None):
    """`--fresh`：判前真跑一次全仓 `moon test --target js`，落快照 + 锚点。返回 (ok, tail)。

    为什么在判据里跑而不是让人记得手跑：`temp/pt27.log` 的 mtime 停在 19:54，
    之后全仓多了 2 个测试没人再跑过 ——「记得手跑」不是机制。
    跑不出真值 ⇒ 调用方走 rc=2（诚实沉默），不拿旧快照冒充现实。
    """
    env_script = Path(str(ROOT)) / "scripts" / "moon_test_env.py"
    if not env_script.is_file():
        return False, "moon_test_env.py 不在：%s" % env_script
    p = subprocess.run([sys.executable, str(env_script), "--target", "js",
                        "--raw-log", snapshot_path],
                       cwd=cwd or str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = (p.stdout or "") + (p.stderr or "")
    tail = "\n".join([x for x in out.strip().splitlines() if "Total tests" in x]
                     or out.strip().splitlines()[-3:])
    if p.returncode != 0:
        return False, tail or ("moon_test_env rc=%d（无输出）" % p.returncode)
    badge_anchor.write_anchor(snapshot_path, cwd=cwd)
    return True, tail


_anchor = badge_anchor

# BUG-58：守卫的“红”必须是判据红。Windows 默认 GBK 控制台下，中文结论里的 ↔ 等字符
# 会让 print 直接 UnicodeEncodeError——拿到 traceback 而不是 verdict，本地就等于“守卫不可信”。
# 统一把 stdout/stderr 钉成 UTF-8（CI 在 Linux UTF-8 下是无损 no-op）。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------- BUG-425
# 读数面与原文面必须**同源**。
#   · 读数面 = 调用方传入的 `--total N`（通常来自刚跑完的**工作树** `moon test`）
#   · 原文面 = 现状面 .md（写的是**已提交态**）
# 工作树脏时两者天然不同源 ⇒ 本判据会「制造假红」而不是「检测漂移」。
# 处置：脏则**降级为 advisory**（rc 仍 0，但打印 WARN 并点名脏文件）。
# 三道闸禁止它变成「永远绿」：`--strict` / `CI=true` / 被检文档自身在脏清单里。
STRICT_ENV = "CI"

# N4 / T0r772：降级的机器可读信号行标记（见模块 docstring 的「rc=0 是两种意思」段）。
# 为什么是常量而不是散在 print 里的字面量：CI 侧 grep 的是这个串，selftest 也断言这个串，
# 散写会让「改了输出文案」与「改了契约」分不开（判例-25 同型：锚点必须单一真源）。
DIRTY_TREE_DEGRADED_MARKER = "DIRTY_TREE_DEGRADED"


def dirty_mbt_files(porcelain_text=None, cwd=None):
    """工作树里未提交/未跟踪的 *.mbt（只读）。

    为什么用 `git status --porcelain` 而非比 mtime：mtime 会被 checkout/touch 误触发
    （判例-21「stat-dirty 噪声 ≠ 真变更」）。

    `porcelain_text` 是**注入面**：自检用它摆夹具，否则在干净 CI 上
    `dirty_mbt_files()` 恒返回空列表 ⇒ `all(...)` 对空列表恒 True ⇒ 该格假绿
    （本仓判例-30 同族：判据要能被证明「真的在看」）。
    """
    if porcelain_text is None:
        try:
            pr = subprocess.run(
                ["git", "status", "--porcelain", "--", "*.mbt"],
                cwd=cwd or str(ROOT), capture_output=True,
            )
        except OSError:
            return []
        porcelain_text = (pr.stdout or b"").decode("utf-8", "replace")
    files = []
    for ln in porcelain_text.splitlines():
        if len(ln) > 3:
            path = ln[3:].strip()
            if path.endswith(".mbt"):
                files.append(path)
    return files


def dirty_docs_overlap(dirty_paths):
    """第三闸：被检文档**自身**在脏清单里 ⇒ 这种红是真信号，不许被 advisory 盖掉。

    为什么必须单列这一闸：若 `docs/ARCHITECTURE.md` 自己就是未提交改动，
    那「文档 1463 vs 实测 1532」的对比**真实有效**，降级会把它变成假绿。
    """
    for p in dirty_paths:
        if not p.endswith(".md"):
            continue
        if p.startswith("docs/") or "/" not in p:
            return p
    return None


def advisories(dirty_paths, strict=False):
    """返回 advisory 理由列表（空 = 不降级）。三道闸依次判。"""
    if strict:
        return []                       # 闸 1：--strict，任何脏都照常判红
    if os.environ.get(STRICT_ENV, "").strip().lower() in ("true", "1", "yes"):
        return []                       # 闸 2：CI 上工作树应干净，脏即异常
    if not dirty_paths:
        return []                       # 干净 ⇒ 无需降级
    if dirty_docs_overlap(dirty_paths):
        return []                       # 闸 3：被检文档自身脏 ⇒ 真信号
    return list(dirty_paths)            # 其余 ⇒ advisory


class AdvisoryVerdict:
    """BUG-425 降级判决：`warn_paths`（要点名的脏文件）+ `rc`（run() 该返回的码）。"""

    __slots__ = ("warn_paths", "rc")

    def __init__(self, warn_paths, rc):
        self.warn_paths = warn_paths
        self.rc = rc

    def __repr__(self):
        return "AdvisoryVerdict(warn=%r, rc=%r)" % (self.warn_paths, self.rc)
# ------------------------------------------------------------ /BUG-425


# R2 必须携带实测数的文档（口径来源：本轮实测它们确实携带，不是许愿清单）
MUST_CARRY = [
    "README.md",
    "AGENTS.md",
    "docs/deliverable.md",
    "docs/agent-map.md",
    "scripts/scoring_rubric.md",
]

# R6 quickstart 回显面：用户**直接复制**命令与期望输出的两份文件。
# 与 R1 的区别只有一条且必须说清：R1 按设计跳过围栏代码块（放过教学假读数），
# 而这两份文件的回显行就住在围栏里 ⇒ 必须含围栏照判（2026-12-25：README_EN.md
# 的 `# → Total tests: 2067, passed: 2067` 曾落后 136 项而全仓守卫全绿）。
QUICKSTART_DOCS = ["README.md", "README_EN.md"]

# R1 豁免表：(相对路径用 / 分隔, 被豁免的数字, 理由)。条目失效即红。
# 2026-10-01：四条 `317`（native 轨旧数）豁免全部删除——那四条声明已被本轮实测读数替换
# （AGENTS.md / README.md / README_EN.md / ARCHITECTURE.md 现在写的都是「WSL native 572/572，但干净树必崩，见 BUG-133」），
# 保留豁免就会撞 R4「条目已失效」。
#
# ── R79 棘轮：`EXEMPT` 条目数只许降不许升 ──────────────────────────────────
# 实测基准（R79 首跑计数）= **27 条**。为什么需要这个常量见 `judge()` 里 R5 那段注释：
# **本判据是仓里唯一「有 EXEMPT 表却没有棘轮」的那一个**（88 个 check_*.py 里 14 个带棘轮）。
# ⇒ 没有棘轮时，「记进 EXEMPT」比「把文档数字改对」省事 ⇒ 表会静默变胖 ⇒ 判据越来越不查。
#
# ⚠️ **只许下调**：删豁免（因为文档已改对）时把本值同步改小。
#    **要上调必须写明理由**：这个数为什么**必须**是历史数（不是「我懒得改文档」）。
EXEMPT_CEILING = 32
EXEMPT = [
    ("docs/deliverable.md", "233", "R43 交付行的当轮实测数（交付清单逐行是各轮记录）"),
    ("docs/polish-plan.md", "148", "标题自述「初稿」的规划快照，描述的是当时的底子"),
    ("docs/features/F008-evolve.md", "148", "已勾 `- [x] AC-2` 是该特性轮的验收记录，非现状断言"),
    ("BACKLOG.md", "295", "done 行的 R107 当轮实测数（待办队列的历史列，不是现状断言）"),
    # 2026-10-13：下面六条是本轮把本判据跑在**干净树**（=CI 检出面）时暴露的合法历史数/局部读数。
    # 判据自述（docstring L12）明确 prescribe：「合法的历史数/别的 target 必须在 EXEMPT 表里逐条点名」，
    # 故按机制登记而不是去改写历史行。前五条在 BACKLOG 的 done 行里（与上面 295 那条同型：待办队列的
    # 历史列）；第六条是日期快照型规划文档（与 docs/polish-plan.md 的 148 同型）。
    # 另注：`86`/`23`/`62` 三条本就不是「全量测试总数」声明（分别是单包读数与脚本自检面读数），
    # 属判据窄口径的过度捕获面——登记豁免是**不误伤**，收窄正则那条另议（改判据影响面更大，留 owner）。
    ("BACKLOG.md", "811", "L11 done 行的对表翻账当轮**全量**实测数（该轮真跑出过 811；改写成今日 807 即伪造一次没发生的测量）"),
    ("BACKLOG.md", "737", "L12 done 行（scoring.mbt 落地那轮）的 JS 全量当轮实测数"),
    ("BACKLOG.md", "86", "L47 done 行里 `moon test --target js src/router` 的**单包**读数（非全量总数声明）"),
    ("BACKLOG.md", "23", "L48 done 行里 `check_py_stdout_encoding --selftest` 的 CI 面自检读数（脚本自检面，非全量测试）"),
    ("BACKLOG.md", "62", "L48 done 行里同一步 --all 面的自有读数（脚本自检面，非全量测试）"),
    ("docs/improvement-plan-20261010.md", "737", "日期快照型规划文档里的当轮 JS 读数（与 docs/polish-plan.md 的 148 同型）"),
    # 2026-10-02（BUG-134 那笔把 JS 轨从 572 推到 573）：下面四条是 **native 轨**在 2026-10-01 WSL 的实测读数。
    # 它们不是"忘了同步"——native 本轮没复跑，把 572 改成 573 等于伪造一次没发生过的测量；
    # 而且这四句的主张本身就带着「干净树必崩、见 BUG-133」的限定，改数会把限定一起改没。
    ("AGENTS.md", "572", "Native 后端 2026-10-01 WSL 实测数（同句自述「工作树带既往构建残留时」，JS 轨另一条已同步到实测）"),
    ("ARCHITECTURE.md", "572", "要点 1 里「Native 端 2026-10-01 WSL 实测同为 572/572」那一半，同行 JS 端已等于实测"),
    ("README.md", "572", "「Native 后端」条目的 2026-10-01 WSL 实测数（JS 后端条目另写，已等于实测）"),
    ("README_EN.md", "572", "Native 轨 2026-10-01 WSL 读数（同句写明 with build residue + BUG-133 限定）"),
    # 2026-10-14（本轮把全站从 737→1033 收口时登记的合法非全量读数）：
    # 判据自述 prescribe「合法的历史数/别的 target 必须在 EXEMPT 表里逐条点名」。逐条判性质后：
    #  - atgc-selfdrive-demo / evolve 两处 807：**该轮交付当时的全量读数**（文档正文是那一轮的交付叙述，
    #    非现状断言面——与 docs/polish-plan.md 的 148、improvement-plan 的 737 同型）
    #  - F094 的 12、BACKLOG L36 的 50：**单包读数**（`moon test <某包>` 的局部数，不是全量总数）
    #  - BACKLOG L16 的 807：pending 行「决定：现在不建」里引述的**当时背景数**（非现状断言）
    #  四处都不是"忘了同步"——改写成 1033 等于把历史行改成本轮的读数，伪造一次当时没发生的测量。
    ("BACKLOG.md", "807", "L16 pending 行（native 侧自驱巡检，owner 决定不建）里引述的当时背景数"),
    ("BACKLOG.md", "50", "L36 done 行里 Omega gate 策略自定义那轮的**单包**读数（非全量总数声明）"),
    ("docs/atgc-selfdrive-demo.md", "807", "该轮交付叙述里的当轮全量读数（交付记录，非现状断言面）"),
    ("docs/evolve.md", "807", "同型交付叙述：那轮改动后的当轮全量读数（非现状断言面）"),
    ("docs/features/F094-multi-butler-file-binds-positioning.md", "12", "F094 定位文档里该特性轮的**单包**读数（非全量总数声明）"),
    # 2026-10-21（R32 现状面收口：把 AGENTS/README/README_EN/ARCHITECTURE/README.mbt/SOP/
    # agent-map/deliverable/scoring_rubric 的 17 处旧数（1058/1112/1108/1260）全部改成实测 1302 之后，
    # 现状面只剩下面三条——逐条判性质，它们都不是"忘了同步"：
    ("README.md", "77", "里程碑表 `M8 | 2026-09` 行的当轮读数（同行自带日期=历史叙述，改写即伪造一次没发生的测量）"),
    ("README.md", "162", "里程碑表 `Engine 回归 | 2026-10-17` 行里 `moon test --target js src/engine` 的**单包**读数（非全量总数声明）"),
    ("docs/SHIP-PLAN-BLACKBOX-v2.md", "1058", "文首自述「日期：2026-09-28 ｜ v1.0」并挂「现状指针：本文件是 v0.3.0-beta 期的计划面记录」的规划快照（与 docs/improvement-plan-20261010.md 的 737 同型）"),

    # 2026-10-24（R186，统帅裁决 A）：`docs/probe-authoring.md` 是 δ 的《探针写作规范》，
    # 里面这些数字是**故意红的教学示例**——用来演示「探针必须能红，而断言恒真就是假绿」。
    # 它们住在正文表格/行文里（不在围栏代码块内，所以围栏豁免照不到），
    # R1 会把它们当成「项目自述测试总数」，于是**文档越忠实地演示错误，判据越红**。
    #
    # 为什么选「逐条 EXEMPT」而不是让 δ 改写法（统帅裁决）：
    # ① 判据已能跳过围栏块，但这些读数不在块里；要挪就得改他人文档；
    # ② EXEMPT 是**诚实的**：明确说「这份文档里的测试数是教学示例，不是项目自述」。
    # 三个数字各登记一次（206 出现在两处、102 与 205 各一处），
    # 配一格自证 `probe-authoring-exempt-is-active`（见 selftest）防「误豁免」：
    # 该文件里出现**别的**数字时仍必须红。
    ("docs/probe-authoring.md", "206",
     "**教学示例，故意红**：δ《探针写作规范》里演示假绿的示例读数（`206/206 全绿` 而读数一行没出），"
     "不是项目自述测试数；改它等于抹掉这份规范的教学价值"),
    ("docs/probe-authoring.md", "102",
     "**教学示例，故意红**：同文档里「测试名完整可见（102/102）」的举例读数，非项目自述"),
    ("docs/probe-authoring.md", "205",
     "**教学示例，故意红**：同文档日志回显示例里的 `passed: 205`（与 206 配对演示 runner 截断），非项目自述"),

    # 2026-10-25（判例-39，统帅裁决）：**判例正文里的「病历数字」属于历史面，不得随现状更新**。
    # `scripts/README.md` 里 `check_badge` / `moon_test_env` 两条的说明中，`1455` 是**判例-25 的病历原文**
    # （「快照停在 1455、而现状 1457，判据却 PASS 绿 —— 这就是本单的病灶」）。
    # 判例的价值在于记录「当时是什么样、我们怎么发现的」：把病历史上的旧数字改成 1457，
    # 等于说「当时就已经是 1457」⇒ 后人读不出「为什么要有这条判例」。与 reports/ 历史面同一条律。
    # 粒度说明：EXEMPT 的键是 `(文件, 数字)`，不是 `(文件:行)`；豁免理由里点名是哪几行，
    # 配一格自证 `judge-script-readme-casefile-exempt`（见 selftest）钉住「同一文件里出现**别的**
    # 旧数仍必须红」——豁免是给「这个数」的，不是给「这个文件」的。
    ("scripts/README.md", "1455",
     "**判例-25 的病历原文**（`check_badge.py` / `moon_test_env.py` 两条说明里）："
     "「快照停在 1455 而现状 1457，判据却 PASS 绿」是本单的病灶记录；"
     "改成 1457 即伪造病历史（判例-39：判例正文的旧数字不得随现状更新）"),

    # 2026-10-29（T0r6 后收口）：把现状面刷到实测 1904 时暴露的一条**历史测量记录**。
    # 判据自述 prescribe「合法的历史数必须在 EXEMPT 表里逐条点名」，故按机制登记而非改写历史行。
    ("scripts/README.md", "1835",
     "`check_mcp_stdio_purity.py` 条目里记录的 R33 当轮实测（moon test 1835/1835/0 全绿而 MCP 仍不可用）——"
     "那是该判据的**病历读数**（判例-39 同型），改写成 1904 等于说当时就已经是 1904"),

    # 2027-01-01（run 1157 链 Test-count guard 收口）：6 条局部/跨仓读数登记。
    # 全部与既有豁免同族（单包/跨仓/判据自指误捕获）——逐条判性质，不是"忘了同步"：
    # 改写成 2241 等于伪造一次没发生的测量（判例-39 同律）。
    ("docs/warning-ledger.md", "97",
     "L78「覆盖率 97/97 = 100.0%」的 **warnings 面读数**（`check_warning_ledger` 现算核对面，非测试总数声明）——"
     "97/97 是 Warning 块计数，与 `moon test` 测试总数两个量纲"),
    ("PLAN_DEP_REUSE_20261223.md", "655",
     "L105 门禁「server 655/655 全绿」是**单包读数**（`moon test src/server` 局部，同 BACKLOG 86/50/62 族）"),
    ("PLAN_TRIGGER_ORCHESTRATION_20261224.md", "83",
     "L252 基线「vsql 83/83 终态率 100%」是**跨仓读数**（vsql-mbt 兄弟仓包级，非本仓全量总数声明）"),
    ("docs/known-boundaries.md", "2067",
     "L95/L126 是 2026-10 冲刺期的**历史叙述快照**（「这些是最后冲刺阶段要补的硬伤」语境）——"
     "改写历史叙述等于伪造当时状态（判例-39 同型）"),
    # docs/AGENTS-mcp-inventory.md 的 `count_total=10+N` 不登记豁免：RX_TOTAL 前导排除
    # 只挡 `count_total=` 不挡裸 `total=10` ⇒ 它**任何文档里都不命中**（实测 collect_claims=[]），
    # 登记了必被 R4 判「豁免失效」。它是工具描述计数公式、根本不是测试总数声明，
    # 正解是收窄正则（判据自述已预告「收窄正则留 owner」）而非养一条死豁免。
]

# 历史记录类别：整路径豁免（按日期追加，改写即伪造历史）
HISTORY_DIR_PREFIXES = ("memory/", "reports/", "docs/superpowers/plans/")
HISTORY_FILES = ("CHANGELOG.md",)
HISTORY_DATED_NAME = re.compile(r"^\d{4}-\d{2}-\d{2}")

SEP = r"[/／╱]"
RX_PAIR = re.compile(rf"(?<!\d)(\d{{2,5}})\s*{SEP}\s*(\d{{2,5}})(?!\d)")
RX_ITEMS = re.compile(
    r"(?<!\d)(\d{2,5})\s*(?:项|个|条)?\s*(?:测试|用例|测试项)?\s*(?:全绿|已通过|全部通过|通过|passed)",
    re.I,
)
# 前导排除 `_`/字母：`count_total=10+N`（工具描述里的自定义规则计数）不是
# 测试总数声明，裸 `total\s*=` 会把它当现状面声明（实测 docs/AGENTS-mcp-inventory.md:92）。
RX_TOTAL = re.compile(r"(?<![A-Za-z_])total\s*=\s*(\d{2,5})", re.I)
# D) 日志回显形状 `Total tests: N, passed: N`（README 的自检示例行就是这个形状；
#    只认 A~C 会漏掉它，本轮实测靠 check_badge 才抓到 ⇒ 补进同一判据口径）
RX_LOG = re.compile(r"Total tests:?\s*(\d{2,5})\s*[,,]\s*passed:?\s*(\d{2,5})", re.I)
# E) `1348-test`（README_EN:86 的正文形状）。前导排除词字符/点/斜杠/连字符：
#    `v0.3.9-test` 是版本号、`2026-10-21-test-report.md` 是日期文件名，都不是总数声明。
RX_HYPHEN = re.compile(r"(?<![\w./-])(\d{2,5})-tests?\b", re.I)
# F) `(1348 aligned`（README_EN:112 的对照句）。只认括号引导，散句里的 "N aligned" 不收。
RX_ALIGN = re.compile(r"\(\s*(\d{2,5})\s+aligned\b", re.I)
RX_KEY = re.compile(r"(测试|用例|全绿|passed|test)", re.I)


def is_history(rel: str) -> bool:
    """按日期追加的历史记录面：不参与一致性判定。"""
    if rel in HISTORY_FILES:
        return True
    if rel.replace("\\", "/").startswith(HISTORY_DIR_PREFIXES):
        return True
    return bool(HISTORY_DATED_NAME.match(Path(rel).name))


def tracked_docs():
    """git 跟踪的 .md 清单（BUG-68：枚举器必须从"仓库跟踪了什么"派生，不能手写元组）。

    手写清单必然落后于新增文档 —— 本轮实测 ARCHITECTURE.md（写着 317 全绿）与
    README.mbt.md（写着 307/307）都在跟踪清单里、却都不在扫描面里，全仓无人判。
    git 不可用/清单为空时**拒绝出绿灯**（判据无法自证绝不报绿，与 cl7 同口径）。
    """
    try:
        r = subprocess.run(
            ["git", "-C", str(ROOT), "ls-files", "-z", "--", "*.md"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except Exception as e:  # git 不在 PATH 等
        print(f"FATAL 无法调用 git ls-files（{e}）—— 拒绝在无枚举时出绿灯")
        raise SystemExit(2)
    if r.returncode != 0:
        print(f"FATAL git ls-files 退出码 {r.returncode}：{r.stderr.strip()[:200]}")
        raise SystemExit(2)
    files = [x.replace("\\", "/") for x in (r.stdout or "").split("\0") if x.strip()]
    if len(files) < 20:
        print(f"FATAL 只枚举到 {len(files)} 份跟踪 .md（<20 视为枚举失效）")
        raise SystemExit(2)
    return files


def current_docs():
    """现状面文档集合 = 跟踪清单 − 历史面（memory/reports/…，见 is_history）。"""
    return sorted(set(tracked_docs()))


def enumerator_gaps(swept, tracked):
    """R5：扫描面相对"仓库到底跟踪了什么"漏掉了哪些现状文档。

    BUG-68 的形状就是这里漏的：手写元组永远落后于新增文档（ARCHITECTURE.md 写着 317 全绿、
    README.mbt.md 写着 307/307，两份都在 git 跟踪清单里，却都不在扫描面里 ⇒ 全仓无人判）。
    判据与扫描面取自**两条独立路径**（一条走 git，一条走文档遍历），所以扫描面被重新
    收窄时这里会红，而不是跟着一起闭眼。
    """
    s = set(swept)
    return [
        f for f in tracked
        if f not in s and not is_history(f) and (ROOT / f).is_file()
    ]


def collect_claims(text: str):
    """从一份文档正文里抽出"测试总数声明"（窄口径）。返回 [(数字, 形状, 行号)]。

    **2026-10-24 新增：围栏代码块内的行不算"项目自述"**

    背景：δ 入库的 `docs/probe-authoring.md`（《探针写作规范》）被 R1 判红，
    但其中住在 ``` 代码块里的那几处（`Total tests: 206, passed: 206, failed: 0`）
    **是教学示例**——正是"故意造出来的假读数"，用来演示「探针必须能红」。

    修法**只动这一条**：跳过 ```` ``` ```` / `~~~` 围住的块内行。

    **为什么不做更激进的收法（三种都实测过，全部反向破坏，留档防复发）**：
      · 抹掉全部行内反引号 ⇒ AGENTS.md 里「实测 `moon test …` = **572/572**」的
        `moon test` 被一起吃掉 → RX_KEY 不命中 → 该真读数从采集面消失 →
        对应 EXEMPT 判「失效」(R4 红)，**且真漂移同时看不见**；
      · `N/N` 要求全量语境词 ⇒ 教学句压住了，但 EXEMPT 表十几条历史读数全失去命中 → 8→10 条红；
      · 只抹「含数字的反引号片段」⇒ 同样 8→10 条红。
    围栏块是**最无争议的边界**：正文里的真实主张从不出现在代码块内。
    """
    hits = []
    in_fence = False
    for ln, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if not RX_KEY.search(line):
            continue
        for m in RX_PAIR.finditer(line):
            if m.group(1) == m.group(2):
                hits.append((m.group(1), "N/N", ln))
        for m in RX_ITEMS.finditer(line):
            hits.append((m.group(1), "N 全绿/通过", ln))
        for m in RX_TOTAL.finditer(line):
            hits.append((m.group(1), "total=N", ln))
        for m in RX_LOG.finditer(line):
            hits.append((m.group(1), "日志回显 tests", ln))
            hits.append((m.group(2), "日志回显 passed", ln))
        for m in RX_HYPHEN.finditer(line):
            hits.append((m.group(1), "N-test", ln))
        for m in RX_ALIGN.finditer(line):
            hits.append((m.group(1), "(N aligned", ln))
    return hits




# ── `--fix-dry-run`：只建议、不落盘（判例-63 的产物）────────────────────────────
#
# ## 为什么**没有** `--fix`（写盘版）
#
# 2026-10-26 实测事故：第一版 `--fix` 直接写盘，一次误伤 **19 个文档 / 40+ 处数字** ——
# 把 `572/572`（native 面）、`811/737/807/295/50/86/62`（BACKLOG 历史读数）、
# `77/162/1058` 全当成了「JS 测试总数」改成 1463。
#
# 根因不是笔误，是**权限级别搞错了**：
#   `collect_claims()` 报出的 `num` 是「行内**任意**带 测试/test/全绿 关键词的数字」，
#   **不是「总数」**。`judge()` 用它只读报红——让人去看，是对的；
#   但拿它**写盘**就是灾难，因为「像声明的数字」和「该改的数字」不是同一集合。
#
# ⇒ **判据「报红让人看」与「自动改」是两种权限级别。**
#   本工具只做前者：把「我认为该改哪几处、为什么」摆出来，**由人落最后一笔**。
#   连 `--force` 都不提供（人工确认挡不住自动化误判：一屏 21 条会让人条件反射按 y）。
#
# ## 语义面判别（第二次误伤的防线）
#
# 同一份文件里，「测试总数」至少有三个面：
#   · JS 面   `moon test --target js` / 「JS 后端」/ 「JS 端」     ⇒ 该改
#   · native 面 `moon test --target native` / 「Native 后端」      ⇒ **绝不改**（572 ≠ 1463）
#   · 其它    工具数 / 守卫数 / 电池格数 / 历史里程碑读数          ⇒ **绝不改**
#
# 判不准时**必须显式说不确定**（`[?]`），不许猜 —— 见 `classify_claim_context()`。

# native 语境标记：出现即判定「这个数字属于 native 面」
RX_NATIVE_CTX = re.compile(
    r"--target\s+native|Native\s*后端|native\s*后?端|native\s+track|WSL",
    re.I)
# JS 语境标记：出现才可能判定「这个数字属于 JS 面」
RX_JS_CTX = re.compile(
    r"--target\s+js|JS\s*后端|JS\s*端|JS\s*target|JS\s+backend",
    re.I)


def classify_claim_context(line: str):
    """判断一行里的「测试总数」到底属于哪个面。返回 (verdict, reason)。

    verdict:
      "js"     → `[✓]` 明确是 JS 面，建议改
      "native" → `[✗]` 明确是 native 面，**建议不改**
      "?"      → `[?]` 判不准（既无 JS 标记也无 native 标记，或两者都有），**建议人看**

    **判不准时返回 `?` 而不是猜 js** —— 这是本工具与事故版最根本的区别：
    事故版在 `RX_KEY` 命中（只要行里有个「测试」字）就当成总数，等于**默认猜 js**。
    """
    has_native = bool(RX_NATIVE_CTX.search(line))
    has_js = bool(RX_JS_CTX.search(line))
    if has_native and has_js:
        return ("?", "该行同时含 native 与 JS 语境 ⇒ 分不清这个数属于哪个面")
    if has_native:
        return ("native", "该行含 native 语境（`--target native` / 「Native 后端」）⇒ native 面 ≠ JS 面，建议不改")
    if has_js:
        return ("js", "该行含 JS 语境（`--target js` / 「JS 后端」）")
    return ("?", "该行既无 JS 标记也无 native 标记 ⇒ 无法判断这个数属于哪个面，需人看")


def scan_fix_candidates(total: str, docs_dir=None):
    """扫全仓，产出**建议清单**（不落盘）。返回 [(rel, ln, old, shape, verdict, reason, line)]。

    三道边界与判据共用同一份判据（不另立一套）：
      ① `is_history()` 判真 ⇒ 跳过（`reports/` / `memory/` / `docs/superpowers/plans/` / CHANGELOG）
      ② `collect_claims()` 已跳过围栏代码块
      ③ 只收 `collect_claims()` 认出的声明形态（叙述句本来就不在其中）
      ④ **`EXEMPT` 表里已点名豁免的 `(文件, 数字)` ⇒ 跳过** ——
         这一条是 2026-10-26 第二轮实测补的：判据已 PASS（EXEMPT 生效）时本工具仍报 41 处，
         全是 `BACKLOG.md` / `docs/probe-authoring.md`（教学示例）等**已被豁免的历史读数**。
         **建议清单不检查豁免 ⇒ 人会把已豁免的当该改的**，正是"建议本身在制造噪声"。
      ⑤ 语义面判别（`classify_claim_context`）—— native 面/说不清的一律不建议改。
    """
    root = Path(docs_dir) if docs_dir else Path(".")
    out = []
    exempt_pairs = {(f, n) for f, n, _ in EXEMPT}
    for rel in tracked_docs():
        if is_history(rel):
            continue
        try:
            text = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        src_lines = text.splitlines()
        for num, shape, ln in collect_claims(text):
            if num == total:
                continue
            if (rel, num) in exempt_pairs:      # ④ 已豁免 ⇒ 不是待办
                continue
            line = src_lines[ln - 1] if 0 <= ln - 1 < len(src_lines) else ""
            verdict, reason = classify_claim_context(line)
            out.append((rel, ln, num, shape, verdict, reason, line.strip()))
    return out


def print_suggestions(total: str):
    """把建议清单打成人能读的形式。**只打印，不落盘。**"""
    items = scan_fix_candidates(total)
    if not items:
        print(f"SUGGEST 无需改动：现状面已全部等于实测 {total}")
        return 0, 0
    ok_n = q_n = 0
    for rel, ln, old, shape, verdict, reason, line in items:
        if verdict == "js":
            mark, ok_n = "[✓]", ok_n + 1
        elif verdict == "native":
            mark = "[✗]"
        else:
            mark, q_n = "[?]", q_n + 1
        print(f"SUGGEST {rel}:{ln}  {old} → {total}  {mark} {reason}")
        print(f"        （形态 {shape}）{line[:110]}")
    print("")
    print(f"合计 {len(items)} 处：可改 [✓] {ok_n} / 待判 [?] {q_n} / "
          f"native 面不动 [✗] {len(items) - ok_n - q_n}")
    print("本工具**不落盘**。请人工核 [✓] 那几处；[?] 需先判定语义面再改；[✗] 一律不动。")
    return ok_n, q_n



def judge(total: str, docs: dict, sweep: list, must_carry: list, exempt: list):
    """纯判定：docs = {相对路径: 正文}。返回 (问题列表, 命中数, 使用掉的豁免条目集合)。"""
    problems = []
    used = set()
    agree = 0
    for rel in sweep:
        text = docs.get(rel)
        if text is None or is_history(rel):
            continue
        for num, shape, ln in collect_claims(text):
            if num == total:
                agree += 1
                continue
            hit = [i for i, (f, n, _) in enumerate(exempt) if f == rel and n == num]
            if hit:
                used.update(hit)
                continue
            problems.append(
                f"R1 {rel}:{ln} 声明测试总数 {num}（{shape}）≠ 实测 {total}"
                f"；要么改文档，要么在 EXEMPT 里点名理由"
            )
    for rel in must_carry:
        text = docs.get(rel)
        if text is None:
            problems.append(f"R2 必须携带实测数的文档不存在：{rel}")
            continue
        nums = {n for n, _, _ in collect_claims(text)}
        if total not in nums:
            problems.append(f"R2 {rel} 未出现实测总数 {total} 的声明")
    if agree == 0:
        problems.append(
            f"R3 防空转：现状面里没有任何一条声明等于实测 {total}"
            "（正则饿死或文档改写≠没有问题）"
        )
    for i, (f, n, why) in enumerate(exempt):
        if i not in used:
            problems.append(f"R4 豁免条目已失效（{f} 里不再有 {n} 的声明）：{why}")
    # ── R6 quickstart 回显行：围栏里也照判（2026-12-25 新增，BUG-553 形状）────────
    # 为什么要单立一支：`collect_claims` 按设计跳过围栏代码块（那是为了放过
    # `docs/probe-authoring.md` 里**故意造出来**的教学假读数），可 README 的
    # quickstart 回显行也住在围栏里 ⇒ 它同时被 R1 放过、又被 `check_badge` 只盯
    # README.md（README_EN.md 没人管）。实测：README_EN.md 的
    # `# → Total tests: 2067, passed: 2067` 落后 136 项而全仓守卫全绿。
    # 这两份文件是用户**直接复制命令**的地方，错数就是错基线 ⇒ 单列一支、含围栏照判；
    # 只收 `Total tests: N, passed: M` 这一种形状（别把教学示例的地盘也收进来）。
    qs_hits = 0
    for rel in QUICKSTART_DOCS:
        text = docs.get(rel)
        if text is None:
            continue
        for ln, line in enumerate(text.splitlines(), 1):
            for m in RX_LOG.finditer(line):
                qs_hits += 1
                a, b = m.group(1), m.group(2)
                if a != total or b != total:
                    problems.append(
                        f"R6 {rel}:{ln} quickstart 回显 {a}/passed {b} ≠ 实测 {total}"
                        f"（围栏里的回显行是用户直接复制的基线，必须与实测同步）"
                    )
    if qs_hits == 0:
        problems.append(
            "R6 自拒：README.md / README_EN.md 都没有 `Total tests: N, passed: M` 回显行"
            "—— 没抓到声明不等于没有问题（两份文件都读不到或都被改写）"
        )
    #
    # 为什么需要（R79 实测）：本仓 88 个判据里 **只有本判据有 EXEMPT 表却没有棘轮**
    # （另外 14 个带棘轮的判据都有 `CEILING` / 上限判据）。**没有棘轮的豁免表会静默变胖** ——
    # 而「把它记进 EXEMPT」比「把文档里的数字改对」省事得多 ⇒ 人会本能地走省事那条路
    # ⇒ 豁免表慢慢吸收本该同步的声明，判据看起来一直在跑、实际上越来越不查。
    #
    # ⚠️ 与 R4 互补而不是重复：R4 抓「失效的豁免」（登记了但那个数已不在文档里），
    #    R5 抓「**新增的**豁免」（表变胖）。R4 对表变胖完全无感。
    if len(exempt) > EXEMPT_CEILING:
        problems.append(
            f"R5 豁免表超出棘轮上限：{len(exempt)} 条 > {EXEMPT_CEILING} 条"
            "（棘轮只许降不许升）—— 新加的豁免要么删掉（把文档数字改对），"
            "要么先在本行上调上限并在提交信息里说清为什么这个数**必须**是历史数"
        )
    return problems, agree, used


def advisory_verdict(dirty_paths, strict=False):
    """BUG-425：把「脏工作树 ⇒ 降级」的**判决**抽成可测的纯函数。

    返回 `AdvisoryVerdict(warn_paths, rc)`：
      · `warn_paths` 非空 ⇒ 要打印 WARN 并点名这些文件
      · `rc` 就是 `run()` 该返回的码：**降级时 0**（不判红），否则 1（照常判红）

    **为什么必须抽出来（判例-29「机制格 ≠ 实现路径格」）**：
    原先降级逻辑内联在 `run()` 里，自检只能测纯函数 `advisories()`——
    把 `run()` 里那段 `if _adv: ... return 0` **整段删掉**，`advisories()` 的锁**照样全绿**
    （它测的是纯函数，降级发生在另一处）。抽出本函数后，
    「删掉降级 ⇒ 本函数 rc 变 1 ⇒ 锁 2 必红」这条对照才成立。
    """
    adv = advisories(dirty_paths, strict=strict)
    if not adv:
        return AdvisoryVerdict([], 1)      # 不降级 ⇒ 违例照常红
    return AdvisoryVerdict(list(adv), 0)   # 降级 ⇒ rc 0


def dirty_tree_marker(released: int, dirty_count: int, strict: bool = False) -> str:
    """BUG-425 降级的**机器可读信号行**（N4 / T0r772）。

    **为什么必须是单独一行、且每次判定都打**：降级原先只表现为几行自然语言 WARN +
    `ADVISORY 上述 N 条违例不判红（工作树脏）`。要把它接进 CI 只能 grep 中文句子，
    于是「没 grep 到」「文案改了」「本轮没降级」三件事长得一模一样 ⇒ 25 条真违例在
    脏工作树下被静默放行、CI 仍读成绿灯（本轮实测复现，见 T0r772 交付记录）。

    `released`：**本轮被降级放行掉的违例条数**（0 = 没有东西被放行）；
    `dirty`：当时观测到的脏 `*.mbt` 条数（脏≠放行，给人看上下文）；
    `strict`：本轮是否走了强制闸（`--strict` / `CI=true`）。

    为什么**保留 rc=0**（不把它改成 rc=3）：BUG-425 的既定设计就是「脏树不判红」，
    改成红会把那笔修复退回原样（读数面与原文面不同源时制造假红）。本尺要修的是
    **「静默放行」**，不是「降级」本身 ⇒ 放行必须留下可被 CI 机器消费的痕迹，退出码语义不变。
    """
    return "%s released=%d dirty=%d strict=%d" % (
        DIRTY_TREE_DEGRADED_MARKER, released, dirty_count, 1 if strict else 0)


def print_advisory(verdict, total):
    """打印 BUG-425 的 WARN 块（点名脏文件）。"""
    if not verdict.warn_paths:
        return
    _adv = verdict.warn_paths
    print("")
    print(f"WARN 工作树有 {len(_adv)} 个未提交/未跟踪的 *.mbt —— 本格不判红（BUG-425）")
    print(f"     why：读数面 = 工作树实测 {total}；原文面 = 已提交态文档；两者不同源，")
    print("          此刻的红可能是「文档落后于在途工作」，不是「文档写错了数」。")
    print(f"     点名脏文件（前 20 条 / 共 {len(_adv)} 条）：")
    for _p in _adv[:20]:
        print(f"       · {_p}")
    if len(_adv) > 20:
        print(f"       …（共 {len(_adv)} 条）")
    print("     强制确认走 `--strict`；CI 上的红不受此影响（CI 工作树应干净）。")


def report(total: str, problems: list, agree: int, live_n: int,
           dirty: list, strict: bool = False) -> int:
    """判定结果的**全部输出 + 退出码**（`run()` 只负责取数）。

    **为什么把这段从 `run()` 里拆出来**：降级动作与 N4 信号行都必须能被 `--selftest`
    **单独驱动**（判例-29：测了纯函数 `advisories()` 不等于测了「打法」这条实现路径）。
    但它们要驱动 `run()` 就必须读仓库现状面（`current_docs()` / `dirty_mbt_files()` /
    `judge()`）⇒ 自检就不再是合成夹具（`check_selftest_hermetic` 的 R 档棘轮会当场越线）。
    拆成「取数」与「打法」两半后，自检只喂**合成入参**就能走完整的打印/退出码路径，
    两条性质同时成立：**实现路径被测到** + **不碰真仓库**。

    注意 `dirty` 是**观测事实**（这一刻有几个脏 `*.mbt`），`released` 是**后果**
    （几条违例被放行）。两者必须分开报 —— 只有 dirty 会让人以为「脏就等于放行」，
    只有 released 又会让人看不出「本轮是在脏树上跑的」（脏树上本判据输入面本就不同源）。
    """
    if problems:
        print(f"FAIL 测试总数一致性守卫（实测 {total}，扫描 {live_n} 份现状文档，"
              f"{agree} 条声明一致）：")
        for p in problems:
            print(f"  - {p}")
        # BUG-425：脏工作树 ⇒ 读数面与原文面不同源 ⇒ 降级为 advisory（rc 仍 0）
        veto = advisory_verdict(dirty, strict=strict)
        print_advisory(veto, total)
        released = 0
        if veto.warn_paths:
            print(f"ADVISORY 上述 {len(problems)} 条违例不判红（工作树脏）；确认要红请加 --strict")
            released = len(problems)
        # N4：不管降级与否都打印信号行，且**放在最后**——CI 取最后一行即可，不必认中文文案。
        print(dirty_tree_marker(released, len(dirty), strict=strict))
        return veto.rc
    print(f"PASS 测试总数单一真源一致：实测 {total}；扫描现状面 {live_n} 份文档，"
          f"{agree} 条声明全部等于实测；must-carry {len(MUST_CARRY)} 份齐全；"
          f"豁免 {len(EXEMPT)} 条全部有效")
    print(dirty_tree_marker(0, len(dirty), strict=strict))
    return 0


R6_FATAL_PREFIX = "R6 自拒"


def r6_fatal(problems):
    """自拒条目筛选（纯函数）：机制格之外还要有**实现路径格**（判例-29）——
    只断言「judge 会产出自拒条目」证明不了「run() 真的按 rc=2 处置它」。"""
    return [p for p in problems if p.startswith(R6_FATAL_PREFIX)]


def run(total: str, strict: bool = False) -> int:
    sweep = current_docs()
    docs = {}
    for rel in sweep:
        p = ROOT / rel
        if p.is_file():
            docs[rel] = p.read_text(encoding="utf-8", errors="replace")
    problems, agree, _ = judge(total, docs, sweep, MUST_CARRY, EXEMPT)
    # R6 自拒（rc=2，不冒用违例档）：两份 quickstart 都没有回显行 ⇒ 判据没读到被检面。
    # 报 1 会被读成「文档写错了数」，而真实情况是「判据没找到可判的东西」——两回事（R178 同族）。
    fatal = r6_fatal(problems)
    if fatal:
        print("FATAL 判据无法自证：")
        for p in fatal:
            print(f"  - {p}")
        return 2
    live = [r for r in sweep if not is_history(r)]
    dirty = dirty_mbt_files()
    return report(total, problems, agree, len(live), dirty, strict=strict)


# ---------------------------------------------------------------- selftest
# 判据必须先证明它会红。每个变体指名"必须出现哪一条问题"，只要求 rc≠0 会被
# "被别的检查顺手拦住"的假通过骗过。
def _pair(n):
    return f"全量 `moon test --target js` = {n}/{n}"


def selftest() -> int:
    total = "439"
    # 2026-10-02（BUG-134 那笔）：现状面里 **JS 轨 = 实测数**、**native 轨 = 2026-10-01 WSL 旧数 572**，
    # 两条主张共存。夹具照这个形状写（否则 EXEMPT 的四条 native 条目在夹具里就是"失效豁免"，
    # R4 会当场判 baseline-clean 不绿 —— 那是设计，不是噪声）。
    native_old = "572"
    # 2026-10-21（R32）：夹具必须跟着 EXEMPT 表长——上一轮登记了 BACKLOG 的 807/50、
    # atgc-selfdrive-demo/evolve 的 807、F094 的 12 却没在夹具里写出对应声明，
    # baseline-clean 当场被 R4 判红（"豁免失效"）。这一轮的三条新豁免同样各写一条。
    base = {
        "README.md": _pair(total) + "\n> Native 后端" + _pair(native_old) + "（工作树带构建残留时）；干净树同一命令必崩，见 BUG-133"
        + "\n| M8 | 2026-09 | 36+ MCP 工具 + 77/77 测试 |"
        + "\n| Engine 回归 | 2026-10-17 | `moon test --target js src/engine` 162/162 全绿 |"
        # R6 quickstart 回显行（真实 README 就住在围栏里，夹具同样写进围栏）
        + "\n```\nmoon test --target js  # → Total tests: %s, passed: %s, failed: 0\n```"
        % (total, total),
        "AGENTS.md": _pair(total) + "\n> Native 后端" + _pair(native_old) + "，干净树必崩（BUG-133），不据任何旧数宣称双端同版全绿",
        "docs/deliverable.md": f"测试 **{total} 项全绿**\n| 43 测试数单一真源 | 当轮实测（233/233 全绿）|",
        "docs/agent-map.md": f"**{total} 项全绿**",
        "scripts/scoring_rubric.md": f"（{total} 全绿）",
        "docs/polish-plan.md": "已 148 全绿却 continue-on-error",
        "docs/features/F008-evolve.md": "- [x] AC-2: `moon test --target js` 全量 148/148 无回归",
        # 豁免表条目必须在夹具里各有一条声明——否则 R4 会判"豁免失效"（这是设计，不是噪声）
        # 2026-10-01：四条 native 旧数（317）豁免已随现状声明一起改掉，夹具里不再出现"另一套数"的 native 句
        "README_EN.md": "the native track measured " + native_old + "/" + native_old + " tests on WSL but dies on a clean tree (BUG-133)"
        + "\n```\nmoon test --target js -j 1     # → Total tests: %s, passed: %s, failed: 0\n```"
        % (total, total),
        "ARCHITECTURE.md": "JS 端 439/439 全绿；Native 端 572/572（WSL，带构建残留的工作树），干净树必崩 ⇒ 不当门槛",
        "BACKLOG.md": (
            "done(R107 那轮 295/295 全绿)\n"
            "done(翻账全量测试 811/811 全绿)\n"
            "done(单包 `src/router` 测试 86/86 全绿)\n"
            "done(脚本自检面测试 CI 面 23/23、--all 面 62/62 全绿)\n"
            "done(另一 done 行 JS 全量测试 737/737 全绿)\n"
            "pending(native 侧自驱巡检行引述当时全量测试背景数 807/807)\n"
            "done(Omega gate 策略自定义那轮单包测试 50/50 全绿)"
        ),
        # 2026-10-21（R32）补齐的三条既有豁免声明面（真实文档里数还在，只是夹具此前没写过）
        "docs/atgc-selfdrive-demo.md": "该轮交付叙述：全量测试 807/807 全绿（非现状断言面）",
        "docs/evolve.md": "同型交付叙述：那轮改动后全量测试 807/807 全绿",
        "docs/features/F094-multi-butler-file-binds-positioning.md": "F094 定位文档：该特性轮单包测试 12/12 全绿",
        "docs/SHIP-PLAN-BLACKBOX-v2.md": "| moon test JS 后端 | **1058/1058 全绿** | 计划面快照（文首带日期）|",
        # 本轮新登记的 EXEMPT 条目必须在夹具里各有声明（R4 的设计如此，见上），
        # 否则 baseline-clean 会因"豁免失效"而红。此份供 improvement-plan 的 737 那条用。
        "docs/improvement-plan-20261010.md": "日期快照型规划文档：当轮 JS 全量测试 737/737 全绿（非现状断言）",
        # R186：`docs/probe-authoring.md` 的三条教学示例豁免（206/102/205）必须在夹具里有声明，
        # 否则 R4「豁免条目已失效」会让 baseline-clean 恒红 —— 实测正是这样被抓出来的。
        "docs/probe-authoring.md": (
            "得 **206/206 全绿** 而读数一行没出（教学示例：故意造的假绿）\n"
            "但**测试名完整可见**（102/102）\n"
            "Total tests: 206, passed: 205, failed: 1\n"),
        # 判例-39：`scripts/README.md` 的 1455 是判例-25 的病历原文；豁免条目同样必须在夹具里有声明，
        # 否则 R4「豁免条目已失效」会让 baseline-clean 恒红（与上面 R186 那组同一设计）。
        # 措辞要带测试语义关键词（窄口径 A 要求 `N/N` 同行出现「测试/全绿/通过/passed」），
        # 否则 collect_claims 根本收不到 ⇒ 声明白写、R4 恒红（实测踩过一次）。
        "scripts/README.md": "判例-25 的病历原文：快照停在测试 **1455/1455** 全绿，而现状 1457，判据却 PASS；另 `check_mcp_stdio_purity` 条目记 R33 那轮 `moon test` 1835/1835/0 全绿（病历读数）",
        # 2027-01-01（run 1157 链 Test-count guard 收口）：本轮新登记的 6 条局部/跨仓豁免
        # 必须在夹具里各有声明（R4 设计如此，见上各轮注释），否则 baseline-clean 恒红。
        # 措辞按窄口径设计：warning-ledger 97 是 warnings 面量纲——`N/N` 必须紧跟测试语义词，
        # 中间隔「= 100.0%（」会让 collect_claims 收不到（实测：「97/97 = 100.0%（…」→[]，
        # 「97/97 测试面…」→[('97','N/N')]）；PLAN 655/83 是单包/跨仓读数（N/N 形）；
        # known-boundaries 2067 是历史叙述（N 全绿 形）。
        # docs/AGENTS-mcp-inventory 的 count_total=10 不写夹具：它任何文档都不命中（前导排除），
        # 豁免已随 R4 死条目一并删除（见 EXEMPT 表注释）。
        "docs/warning-ledger.md": "moon check 测试 warnings 面合计 97/97（check_warning_ledger 现算核对）",
        "PLAN_DEP_REUSE_20261223.md": "门禁：moon test src/server 包级全绿（655/655 全绿，包级读数非全量总数）",
        "PLAN_TRIGGER_ORCHESTRATION_20261224.md": "基线：vsql 包测试 83/83 全绿（跨仓读数，非本仓全量总数）",
        "docs/known-boundaries.md": "moon test 全绿（2067 全绿）——2026-10 冲刺期历史叙述快照，红的是工程纪律面守卫",
        "docs/other.md": "无关文字：测试 105/104 是引文，1986/1997 是年份",
        "memory/2026-09-26.md": "当日记录写 406/406（历史面豁免）",
        "reports/2026-09-26-x.md": "报告写 406/406（历史面豁免）",
    }
    sweeps = sorted(base) + ["CHANGELOG.md", "docs/superpowers/plans/2026-09-24-p.md",
                             "docs/echo.md"]
    # 判例-39：`scripts/README.md` 必须进扫描面——否则夹具里那条 1455 病历声明根本不被读到，
    # R4 会判「豁免条目失效」，baseline-clean 恒红（实测踩过：加了声明但没加扫描面 = 白加）。
    if "scripts/README.md" not in sweeps:
        sweeps.append("scripts/README.md")
        sweeps.sort()
    base["CHANGELOG.md"] = "v0.2.5 时 406/406"
    base["docs/superpowers/plans/2026-09-24-p.md"] = "当时仍 148/148"
    # 日志回显形状（D）：README 的自检示例行，本轮实测只有 check_badge 抓到 ⇒ 纳入同一口径
    base["docs/echo.md"] = "moon test --target js  # → Total tests: %s, passed: %s, failed: 0" % (
        total, total)
    done = [0]

    def run_case(name, docs, want=None, want_none=None, exempt=None, quiet=False):
        ex = exempt if exempt is not None else EXEMPT
        probs, agree, _ = judge(total, docs, sweeps, MUST_CARRY, ex)

        def fail(msg):
            # BUG-382：失败必须返回单个 None——调用点写的是 `is None`。
            # 旧版返回 (None, None) 使之永不成立，变异只打印 FAIL 行、rc 仍是 0。
            if not quiet:
                print(f"SELFTEST FAIL [{name}] {msg}")
            return None

        if want is None and want_none is None:
            if probs:
                return fail(f"期望全绿实际 {probs}")
            done[0] += 1
            print(f"  ok  {name}")
            return agree, probs
        if want is not None and not any(want in p for p in probs):
            return fail(f"期望命中 «{want}» 实际 {probs or '无违例'}")
        if want_none is not None and any(want_none in p for p in probs):
            return fail(f"不该命中 «{want_none}» 实际 {probs}")
        done[0] += 1
        print(f"  ok  {name}")
        return agree, probs

    print("SELFTEST 违例对照（每条要求命中自己指名的问题，基准那份必须 rc=0）")
    # 0) 枚举器自证（BUG-69）：自检的手写夹具永远测不到"扫描面漏文件"，
    #    所以这一条**不调 judge**，直接考 current_docs()/enumerator_gaps 本身。
    live_now = current_docs()
    enum_fail = []
    for must in ("ARCHITECTURE.md", "README.mbt.md"):
        if must not in live_now:
            enum_fail.append(f"扫描面又漏了 {must}（本轮实测的两份漏网文档）")
    narrow = [
        x for x in live_now
        if "/" in x and not x.startswith(
            ("docs/", "scripts/", "templates/", "plugins/"))
    ]
    gaps = enumerator_gaps(narrow, live_now)
    if "ARCHITECTURE.md" not in gaps:
        enum_fail.append("把扫描面收窄成只带子目录的文档后，差集判据没报出 ARCHITECTURE.md ⇒ 它是装饰")
    if enumerator_gaps(live_now, live_now):
        enum_fail.append("全量扫描面自报漏文件 ⇒ 两条路径没对齐，判据会恒红")
    if enum_fail:
        print("SELFTEST FAIL（枚举器层）：")
        for f in enum_fail:
            print("  - " + f)
        return 1
    done_enum = len(live_now)
    print(f"  ok  R0-enumerator（现状面 {done_enum} 份，含曾漏面的两份；收窄夹具能被抓）")

    # 1) 基准：现状面全一致 + 豁免有效 + 历史面不参与
    baseline = run_case("baseline-clean", dict(base))
    if baseline is None:
        print("SELFTEST FAIL 基准夹具本身不绿，后面的对照无意义")
        return 2
    agree, probs = baseline
    if agree < len(MUST_CARRY):
        print(f"SELFTEST FAIL 基准命中数 {agree} < must-carry 份数 {len(MUST_CARRY)}（正则没吃到声明）")
        return 2
    # 2) 第 5 份文档写旧数（BUG-50 的原始形状）→ 必须红
    d = dict(base)
    d["docs/agent-map.md"] = "**316 项全绿**（旧数）"
    if run_case("R1 stale-in-5th-doc", d, want="R1 docs/agent-map.md") is None:
        return 1
    # 2b) 反向对照：工具描述里的 `count_total=10+N` 不是测试总数声明（前导下划线排除），
    #     不许把它当旧数判红（实测 docs/AGENTS-mcp-inventory.md:92 的误报形状）。
    d = dict(base)
    d["docs/agent-map.md"] = d["docs/agent-map.md"] + " 且 `count_total=10+N`"
    if run_case("R1 count_total-not-a-declaration", d) is None:
        return 1
    # 3) must-carry 文档删掉声明 → 不能靠"不提"来消解违例
    d = dict(base)
    d["README.md"] = "这里没有测试数，只有 native 旧数 317/317"
    if run_case("R2 must-carry-removed", d, want="R2 README.md") is None:
        return 1
    # 4) 整面改写把正则饿死 → 防空转必须红
    d = {k: "本文件不含任何数字声明（改写法）" for k in base}
    if run_case("R3 anti-noop", d, want="R3") is None:
        return 1
    # 5) 豁免条目失效（文档里的旧数被改掉了，表还留着）→ 必须红
    d = dict(base)
    d["docs/polish-plan.md"] = "初稿快照已更新为 " + _pair(total)
    if run_case("R4 stale-exemption", d, want="R4 豁免条目已失效") is None:
        return 1

    # 6) R186：`docs/probe-authoring.md` 的教学读数被豁免**且**那豁免是**窄**的
    #    ⑥-a 已登记的教学数字（206/102/205）⇒ 不该红（否则豁免没生效，5 条红照旧）
    d = dict(base)
    d["docs/probe-authoring.md"] = (
        "得 **206/206 全绿** 而读数一行没出\n"
        "但**测试名完整可见**（102/102）\n"
        "Total tests: 206, passed: 205, failed: 1\n")
    if run_case("R186 teaching-numbers-exempted", d, want=None) is None:
        return 1
    #    ⑥-b 同一文件里出现**别的**数字 ⇒ 必须照常报红。
    #    这一格是**防误豁免**的关键：确保 EXEMPT 是「按数字点名」而不是「按文件全免」。
    #    若哪天有人把这条改成文件级豁免，本格立刻红。
    d = dict(base)
    d["docs/probe-authoring.md"] = "全仓 **999/999 全绿**（这个数字不在豁免表里）"
    if run_case("R186 unlisted-number-in-teaching-doc-still-red", d,
                want="R1 docs/probe-authoring.md") is None:
        return 1
    #    ⑥-c（判例-39）`scripts/README.md` 的病历数字 1455 已豁免，同一文件里**别的**旧数仍必须红。
    #    两格成对：豁免真的按「数字」生效（不是按文件全免），且豁免不是「整份 README 都放行」。
    #    注意：`d = dict(base)` 只覆盖该文件，别的豁免条目声明仍在 ⇒ 不会触发 R4。
    d = dict(base)
    d["scripts/README.md"] = "判例-25 的病历：快照停在测试 **1455/1455** 全绿，而现状 1457；`check_mcp_stdio_purity` 记 **1835/1835** 全绿（在豁免表里）"
    if run_case("judge-script-readme-casefile-exempt", d, want=None) is None:
        return 1
    d = dict(base)
    d["scripts/README.md"] = (
        "判例-25 的病历：测试 **1455/1455** 全绿；另 `check_mcp_stdio_purity` 条目记 **1835/1835** 全绿（在豁免表里）；还有一条 **1234/1234** 全绿（不在豁免表里）")
    if run_case("casefile-exempt-is-not-file-wide", d,
                want="R1 scripts/README.md") is None:
        return 1
    # 6) 假阳性对照：不等值对（引文/年份/编号）不得被当声明
    d = dict(base)
    d["docs/other.md"] = "工具 105/104 漂移、1986/1997 论文、BUG-22/30 编号、测试相关文字"
    if run_case("no-false-positive-on-quotes", d, want=None) is None:
        return 1
    # 7)「自洽的谎」型：把实测数整批改写成另一个数并同步扩豁免表 ——
    #    只有"must-carry 里出现非实测且未点名的声明"这一层能抓住，验证它真的会红
    d = dict(base)
    d["README.md"] = _pair("500") + "\n317/317"
    d["AGENTS.md"] = _pair("500")
    d["docs/deliverable.md"] = "**500 项全绿**"
    d["docs/agent-map.md"] = "**500 项全绿**"
    d["scripts/scoring_rubric.md"] = "（500 全绿）"
    lie = EXEMPT + [("docs/deliverable.md", "500", "谎：自称历史数")]
    if run_case("self-consistent-lie", d, want="R2 README.md", exempt=lie) is None:
        return 1
    # 8) 日志回显形状（D）里的旧数必须被抓（本轮 README 自检行就是靠这条补进来的口径红的）
    d = dict(base)
    d["docs/echo.md"] = "moon test --target js  # → Total tests: 400, passed: 400, failed: 0"
    if run_case("D-log-echo-shape", d, want="R1 docs/echo.md") is None:
        return 1
    # 8b) BUG-382：README_EN 的两种真实声明形状，上一轮守卫对它们完全静默（人工 grep 才补齐）
    d = dict(base)
    d["docs/echo.md"] = "one command re-runs the 999-test JS suite"
    if run_case("E-hyphen-prose-shape", d, want="R1 docs/echo.md") is None:
        return 1
    d = dict(base)
    d["docs/echo.md"] = "check_test_sync (999 aligned — sweeps every current-state doc)"
    if run_case("F-aligned-prose-shape", d, want="R1 docs/echo.md") is None:
        return 1
    # 反向对照：版本号与日期文件名里也含 "N-test" 子串，不是测试总数声明
    d = dict(base)
    d["docs/other.md"] = "版本 v0.3.9-test 与文件 2026-10-21-test-report.md 都不是总数声明"
    if run_case("E/F-reverse-controls", d, want=None) is None:
        return 1
    # 8c) R6 quickstart 回显行（2026-12-25 新增）：围栏里的回显行必须与实测同步。
    #     变异对照：把 README_EN 的围栏回显改成旧数 ⇒ 必红（这正是仓里曾发生的形状：
    #     README_EN 停在 2067 而实测 2203，R1 因围栏豁免看不见、check_badge 只盯 README.md）。
    d = dict(base)
    d["README_EN.md"] = d["README_EN.md"].replace(
        "Total tests: %s, passed: %s" % (total, total),
        "Total tests: 2067, passed: 2067")
    if run_case("R6 quickstart-echo-stale-in-fence", d, want="R6 README_EN.md") is None:
        return 1
    #     反向对照：围栏里是**教学示例**（docs/probe-authoring.md 那种）但不在 quickstart 面 ⇒ 不判
    d = dict(base)
    d["docs/probe-authoring.md"] = d["docs/probe-authoring.md"] + (
        "```\nTotal tests: 999, passed: 999, failed: 0\n```\n"
        "（上面这个 999 是教学示例，故意造的假读数）\n")
    if run_case("R6 teaching-echo-not-quickstart", d, want=None) is None:
        return 1
    #     自拒对照：两份 quickstart 的回显行都被删掉 ⇒ 判据不许当绿灯
    d = dict(base)
    for rel in ("README.md", "README_EN.md"):
        d[rel] = d[rel].split("```")[0]
    if run_case("R6 quickstart-echo-missing-selfrefuse", d, want="R6 自拒") is None:
        return 1
    #     实现路径格（判例-29）：自拒条目必须真被 `r6_fatal()` 挑出来（run() 据此回 rc=2），
    #     而普通违例不许被它误挑（否则 R1 的一条文档漂移会被读成「判据自拒」）。
    if not r6_fatal(["R6 自拒：两份文件都没有回显行"]):
        print("SELFTEST FAIL [R6 自拒-routing] r6_fatal 挑不出自拒条目 → run() 会回 rc=1 冒用违例档")
        return 1
    if r6_fatal(["R1 README.md:1 声明 400 ≠ 实测 439"]):
        print("SELFTEST FAIL [R6 自拒-routing] r6_fatal 把普通违例当自拒 → 真漂移会被误报成判据坏了")
        return 1
    # 9) 日志面判绿（BUG-350）：只看 Total tests 会把"几乎全挂"的日志判绿 —— 三条对照必须成立：
    #    a) passed=3/failed=1344 必判不绿；b) 全绿必放行；c) 旧格式缺 failed 时仍按 passed==total 判。
    log_checks = [
        ("LOG-mostly-failed",
         "Total tests: 1347, passed: 3, failed: 1344", True),
        ("LOG-all-green",
         "Total tests: 1347, passed: 1347, failed: 0", False),
        ("LOG-old-format-passed-short",
         "Total tests: 1347, passed: 3", True),
        ("LOG-old-format-green",
         "Total tests: 1347, passed: 1347", False),
        ("LOG-kv-shape-failed",
         "total=1347 passed=3 failed=1344", True),
    ]
    for name, synth, must_fail in log_checks:
        counts = parse_log_counts(synth)
        why = log_not_green(counts) if counts is not None else "解析不到计数"
        if must_fail != (why is not None):
            print(f"SELFTEST FAIL [{name}] 期望{'不绿' if must_fail else '全绿'}，实际 {why or '全绿'}")
            return 1
        done[0] += 1
        print(f"  ok  {name}")
    if parse_log_counts("no summary line at all") is not None:
        print("SELFTEST FAIL [LOG-no-summary] 无汇总行却解析出了计数")
        return 1
    done[0] += 1
    print("  ok  LOG-no-summary")
    # 10) 入口级锁：纯函数会判不等于 main() 接了这条判据——直接起真入口跑两份日志，
    #     否则把 main 里的 log_not_green 调用删掉，上面九格仍然全绿（自证式假绿）。
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        p_fail = Path(td) / "fail.log"
        p_fail.write_text(
            "Total tests: 1347, passed: 3, failed: 1344\n", encoding="utf-8")
        # 判例-25/32：加了锚点前置之后，本格必须**先过锚点面**才考得到「日志未全绿」，
        # 否则它静默改考前面那一步（A 前置把 E 格串味的同一形状，实测踩过一次）。
        badge_anchor.write_anchor(str(p_fail))
        r = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), str(p_fail)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 1 or "未全绿" not in out:
            print(f"SELFTEST FAIL [LOG-entry-fail] 入口对近乎全挂的日志未判红：rc={r.returncode} out={out!r}")
            return 1
        done[0] += 1
        print("  ok  LOG-entry-fail")
        p_ok = Path(td) / "ok.log"
        p_ok.write_text(
            "Total tests: 1347, passed: 1347, failed: 0\n", encoding="utf-8")
        badge_anchor.write_anchor(str(p_ok))  # 同上：先过锚点面，本格才考得到文档面
        r = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), str(p_ok)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if "未全绿" in out or "无法从参数/日志解析测试总数" in out:
            print(f"SELFTEST FAIL [LOG-entry-green] 全绿日志被日志面误判：{out!r}")
            return 1
        done[0] += 1
        print("  ok  LOG-entry-green")
        # R178 分档入口锁：调用形状/输入面缺失必须落 rc=2，不许冒用 1——消费者只会把 1 读成
        # 「测试总数守卫判红」，R175 实测就这么差点把一次漏传实参写成一条假预存红。
        # 另一侧由上面 LOG-entry-fail 那格钉住（已从 rc!=0 收紧成 rc!=1）。
        r = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 2 or "REJECT" not in out:
            print(f"SELFTEST FAIL [REJECT-no-arg] 无实参应 rc=2 并点名 REJECT："
                  f"rc={r.returncode} out={out[:160]!r}")
            return 1
        done[0] += 1
        print("  ok  REJECT-no-arg")
        p_missing = Path(td) / "does-not-exist.log"
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(p_missing)],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 2 or "REJECT" not in out or "Traceback" in out:
            print(f"SELFTEST FAIL [REJECT-missing-log] 日志读不到应 rc=2 且不崩："
                  f"rc={r.returncode} out={out[:160]!r}")
            return 1
        done[0] += 1
        print("  ok  REJECT-missing-log")
        p_notal = Path(td) / "no-summary.log"
        p_notal.write_text("moon test \u8dd1\u5b8c\u4e86\n", encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(p_notal)],
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 2 or "REJECT" not in out:
            print(f"SELFTEST FAIL [REJECT-no-summary] 日志无汇总行应 rc=2："
                  f"rc={r.returncode} out={out[:160]!r}")
            return 1
        done[0] += 1
        print("  ok  REJECT-no-summary")
        # R207：**拼错的旗标必须由判据自己拒绝**，不许降级成「当日志路径解析」。
        # 为什么值得单独一格：`--stirct` 走旧形状时 rc **也是 2**（报「测试日志不存在：--stirct」），
        # 与真拒绝**退出码相同、只有文案不同** ⇒ 只断言 rc=2 的锁根本分不开这两件事，
        # 而分不开的那一侧正是「强制闸被静默摘掉」（判例-34：报错指向 ≠ 病因所在）。
        # 因此本格断言三件事：rc=2 / 点名「未知旗标」 / **不许**出现被当路径的文案。
        r = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--stirct", str(p_ok)],
            capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        if r.returncode != 2 or "未知旗标" not in out or "--stirct" not in out:
            print(f"SELFTEST FAIL [REJECT-unknown-flag] 拼错的 --stirct 应被点名为未知旗标并 rc=2："
                  f"rc={r.returncode} out={out[:200]!r}")
            return 1
        if "测试日志不存在" in out:
            print(f"SELFTEST FAIL [REJECT-unknown-flag] 旗标被降级当成日志路径解析"
                  f"（这正是旧缺陷的形状）：out={out[:200]!r}")
            return 1
        done[0] += 1
        print("  ok  REJECT-unknown-flag")
        # N4：降级的**机器可读信号行**。两段考：① 纯函数的**契约形状**（CI 侧 grep 的就是它，
        # 所以 released/dirty/strict 三个字段一个都不许掉）；② `run()` 这条**实现路径**上
        # 无论降级与否都必须打，且 `released` 是**条数**不是布尔（判例-29：只测纯函数
        # 不等于测到 run()；判例-37：只断言"有输出"不等于断言到了内容）。
        _pure = dirty_tree_marker(25, 7)
        if _pure != "DIRTY_TREE_DEGRADED released=25 dirty=7 strict=0":
            print(f"SELFTEST FAIL [dirty-tree-marker-contract] 契约形状不对：{_pure!r}")
            return 1
        if dirty_tree_marker(0, 3, strict=True) != "DIRTY_TREE_DEGRADED released=0 dirty=3 strict=1":
            print("SELFTEST FAIL [dirty-tree-marker-contract] strict 位没反映强制闸")
            return 1
        # 变异对照（判例-30）：`released` 一旦退化成布尔或常数 0，下面这两条断言必红。
        for _n in (1, 25):
            if f"released={_n} " not in dirty_tree_marker(_n, 1) + " ":
                print(f"SELFTEST FAIL [dirty-tree-marker-contract] released={_n} 没有被原样写出"
                      f"（退化成布尔/常数？）：{dirty_tree_marker(_n, 1)!r}")
                return 1
        import contextlib as _ctx
        import io as _io
        _saved_ci = os.environ.pop(STRICT_ENV, None)   # 闸 2：CI 上脏树照常判红，会盖掉要考的那条路径
        try:
            # 只喂**合成入参**（不碰 current_docs/dirty_mbt_files/judge）⇒ 走完 report() 的
            # 全线打印与退出码路径，而输入面完全是人造的（check_selftest_hermetic 的 R 档要求）。
            _syn_problems = ["合成违例 A：docs/X.md 声明 999/999，实测 1",
                             "合成违例 B：docs/Y.md 声明 888/888，实测 1"]

            def _report_lines(strict_flag, dirty_list, problems):
                buf = _io.StringIO()
                with _ctx.redirect_stdout(buf):
                    rc = report("1", problems, 0, 2, dirty_list, strict=strict_flag)
                return rc, [ln for ln in buf.getvalue().splitlines() if ln.strip()]

            rc, lines = _report_lines(False, ["temp/fake_dirty.mbt"], _syn_problems)
            if rc != 0:
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] 脏树非 strict 应 rc=0，实际 {rc}")
                return 1
            m = re.match(r"^DIRTY_TREE_DEGRADED released=(\d+) dirty=(\d+) strict=(\d+)$",
                         lines[-1] if lines else "")
            if not m:
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] 最后一行不是信号行："
                      f"{(lines[-1] if lines else '<无输出>')!r}")
                return 1
            if int(m.group(1)) != len(_syn_problems):
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] released 应等于被放行的违例条数"
                      f"{len(_syn_problems)}，实际 {lines[-1]!r}")
                return 1
            if int(m.group(2)) != 1 or int(m.group(3)) != 0:
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] dirty/strict 位不对：{lines[-1]!r}")
                return 1
            rc2, lines2 = _report_lines(True, ["temp/fake_dirty.mbt"], _syn_problems)
            if rc2 != 1:
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] strict 下应 rc=1，实际 {rc2}")
                return 1
            m2 = re.match(r"^DIRTY_TREE_DEGRADED released=(\d+) dirty=(\d+) strict=(\d+)$",
                          lines2[-1] if lines2 else "")
            if not m2 or int(m2.group(1)) != 0 or int(m2.group(3)) != 1:
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] strict 分支没打 released=0/strict=1："
                      f"{(lines2[-1] if lines2 else '<无输出>')!r}")
                return 1
            # 全绿分支（problems 为空）也必须打信号行 —— 否则 CI 在「本轮无违例」时拿不到读数，
            # 会把「没打」与「没降级」混成同一件事（同 N4 的存在理由）。
            rc3, lines3 = _report_lines(False, [], [])
            if rc3 != 0 or not lines3 or not lines3[-1].startswith("DIRTY_TREE_DEGRADED released=0 "):
                print(f"SELFTEST FAIL [dirty-tree-marker-emitted] 全绿分支没打 released=0 信号行："
                      f"rc={rc3} {(lines3[-1] if lines3 else '<无输出>')!r}")
                return 1
        finally:
            if _saved_ci is not None:
                os.environ[STRICT_ENV] = _saved_ci
        done[0] += 1
        print("  ok  dirty-tree-marker-contract+emitted")
        # 实现路径格（判例-29/30）：**运行时注入**，不是模式串匹配源码
        # （模式串自己就在文件里 ⇒ 自指假绿）。把共用模块的 anchor_problems 换成抛异常版，
        # 断言本尺的透传函数真的调到它——若有人又复制一份锚点，这格必绿 ⇒ 立刻现形。
        _saved = badge_anchor.anchor_problems

        def _boom(snapshot_path, cwd=None):
            raise RuntimeError("注入：共用锚点模块被调用了")

        try:
            badge_anchor.anchor_problems = _boom
            got_inject = False
            try:
                anchor_problems(os.path.join(td, "inj.log"))
            except RuntimeError as exc:
                got_inject = "注入" in str(exc)
        finally:
            badge_anchor.anchor_problems = _saved
        if not got_inject:
            print("SELFTEST FAIL [ANCHOR-INJECT] 注入桩后本尺没走共用模块"
                  "（自己复制了一份锚点？判例-29）")
            return 1
        done[0] += 1
        print("  ok  ANCHOR-INJECT")
    # 退出码传导锁（BUG-382）：上一批变异已实测——E/F 两格打印了 FAIL 行，但 selftest 仍返回 0，
    # 因为 run_case 失败时返回 (None, None)、调用点的 `is None` 永不成立。这里直接考失败路径的形状。
    q = run_case("rc-propagation-probe", dict(base), want="R1 不存在的路径", quiet=True)
    if q is not None:
        print("SELFTEST FAIL [rc-propagation] run_case 失败路径返回 %r（应为 None）"
              " ⇒ 调用点的 `is None` 不成立，变异不会改变退出码" % (q,))
        return 1
    done[0] += 1
    print("  ok  rc-propagation")

    # ── `--fix-dry-run` 四格（判例-63：**写盘类工具的 selftest 必须用真实语料**）─────
    #
    # 为什么这四格和旧的三格不同：旧三格**全部用合成句**（`"测试 **1460/1460** 全绿"`），
    # 于是它们证明了「我设计的输入能被我处理」，**没有证明「真实语料里不会误伤」**。
    # 2026-10-26 第一版 `--fix` 就是这么误伤 19 文件 40+ 处的：写盘版被合成句自证「通过」，
    # 一碰真实文档就把 native 面的 572 与历史读数 811/737/807 当成 JS 总数改写。
    #
    # ⇒ 下面每一格都从**真实文件**取行（`git show HEAD:AGENTS.md`），不是编的。
    FIX_TOTAL = "1463"

    def _real_line(rel, needle):
        """从真实文件的 HEAD 版本里取第一行含 needle 的行（真实语料，非合成）。"""
        try:
            import subprocess as _sp
            txt = _sp.run(["git", "show", "HEAD:" + rel], capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout
        except Exception:
            return ""
        for ln in txt.splitlines():
            if needle in ln:
                return ln
        return ""

    # 格 A（**真实语料**）：真实 AGENTS.md 的 native 那行（含 `--target native` + `572/572`）
    #   ⇒ 必须判 native ⇒ 建议不改。这是事故那一处的回归锁。
    _nat = _real_line("AGENTS.md", "moon test --target native")
    if not _nat:
        print("SELFTEST FAIL [fix-real-native-line-is-not-js] 取不到真实 AGENTS.md 的 native 行"
              "（判据输入面缺失，拒绝出结论）")
        return 1
    _v, _why = classify_claim_context(_nat)
    if _v != "native":
        print("SELFTEST FAIL [fix-real-native-line-is-not-js] 真实 native 行被判成 %r（应 native）"
              " ⇒ 会重演「572 → 1463」那次误伤。行：%s" % (_v, _nat[:100]))
        return 1
    # 真实 AGENTS.md 的 JS 那行必须判 js（成对反例：不能一棍子全判 ?/native）
    _js = _real_line("AGENTS.md", "moon test --target js")
    if not _js:
        print("SELFTEST FAIL [fix-real-native-line-is-not-js] 取不到真实 AGENTS.md 的 JS 行")
        return 1
    _v2, _ = classify_claim_context(_js)
    if _v2 != "js":
        print("SELFTEST FAIL [fix-real-native-line-is-not-js] 真实 JS 行被判成 %r（应 js）"
              " ⇒ 现状面改不动。行：%s" % (_v2, _js[:100]))
        return 1
    done[0] += 1
    print("  ok  fix-real-native-line-is-not-js")

    # 格 B（**变异对照**，判例-29/30）：把「native 语境识别」删掉 ⇒ 格 A 必红。
    # 这才是证明格 A 不是恒绿装饰的方式 —— 单独断言「判对了」证明不了它真在看。
    _saved = globals()["RX_NATIVE_CTX"]
    try:
        globals()["RX_NATIVE_CTX"] = re.compile(r"(?!)")   # 恒不匹配 = 变异掉 native 识别
        _v_mut, _ = classify_claim_context(_nat)
    finally:
        globals()["RX_NATIVE_CTX"] = _saved
    if _v_mut == "native":
        print("SELFTEST FAIL [fix-native-veto-is-live] 变异掉 native 识别后仍判 native ⇒ 本格恒绿")
        return 1
    # 且恢复后必须回到 native（证明变异确实只在这格生效）
    if classify_claim_context(_nat)[0] != "native":
        print("SELFTEST FAIL [fix-native-veto-is-live] 恢复 RX_NATIVE_CTX 后判不回 native")
        return 1
    done[0] += 1
    print("  ok  fix-native-veto-is-live")

    # 格 C：**无任何落盘路径**（判例-63 的硬要求：连 --force 都不给）。
    # 直接断言模块级不存在写盘函数 —— 旧版有 `run_fix()`，本版必须没有。
    for _gone in ("run_fix", "fix_claims"):
        if hasattr(globals().get("__main__"), _gone) or _gone in globals():
            print("SELFTEST FAIL [fix-has-no-write-path] 仍存在写盘函数 %r ⇒ 有人可以绕过 dry-run" % _gone)
            return 1
    _src_txt = Path(__file__).read_text(encoding="utf-8")
    _suggest_zone = _src_txt.split("def scan_fix_candidates")[1].split("def judge")[0]
    if "open(" in _suggest_zone:
        print("SELFTEST FAIL [fix-has-no-write-path] 建议面里出现 open( ⇒ 可能落盘")
        return 1
    done[0] += 1
    print("  ok  fix-has-no-write-path")

    # 格 D：历史面在 `scan_fix_candidates` 里被跳过（与 judge 同一判据 is_history）
    for _p in ("reports/x.md", "memory/2026-01-01.md", "docs/superpowers/plans/p.md", "CHANGELOG.md"):
        if not is_history(_p):
            print("SELFTEST FAIL [fix-skips-history] is_history(%r) 判 False ⇒ 历史门失守" % _p)
            return 1
    for _p in ("README.md", "AGENTS.md", "docs/SOP.md", "scripts/scoring_rubric.md"):
        if is_history(_p):
            print("SELFTEST FAIL [fix-skips-history] is_history(%r) 误判为历史 ⇒ 现状面看不到" % _p)
            return 1
    done[0] += 1
    print("  ok  fix-skips-history")

    # ---- BUG-425：advisory 三闸（读數面/原文面同源）----
    def _bug425():
        # ⚠️ **这一格必须先自己管住环境**（BUG-511，CI 实测形状）：`STRICT_ENV` 的名字就叫 `CI`，
        # 在 GitHub Actions 上**进函数时它已经是 true** ⇒ 闸 2 把锁 1–3 的输入直接吞掉，
        # `bug425-dirty-advisory-lists-files` 必红；本机 Windows 没有这个变量 ⇒ 同一格全绿。
        # 也就是说旧写法测的是「我这台机器没设那个变量」，不是三闸本身（判例-33/35 同族：
        # 探针在不同环境给不同答案，先怀疑探针）。
        # 第二个坑更隐蔽：旧锁 4 用 `del os.environ[STRICT_ENV]` 收尾 ⇒ 在 CI 上它**把 runner 的 CI 变量删了**，
        # 后面每一格都跑在被这一格改过的环境里，还会传染给它 spawn 的子进程。⇒ 现在：存原值、按格设值、按原值还原，
        # 并加一格「还原有没有真的发生」。
        _saved = os.environ.get(STRICT_ENV)
        try:
            os.environ.pop(STRICT_ENV, None)
            # 锁 1：干净工作树 ⇒ 不降级
            if advisories([]) != []:
                return "bug425-clean-no-advisory"
            # 锁 2：脏工作树 ⇒ 降级且**点名全部脏文件**
            _d = ["src/a.mbt", "src/b.mbt"]
            if advisories(_d) != _d:
                return "bug425-dirty-advisory-lists-files"
            # 锁 3：**被检文档自身脏 ⇒ 不降级**（第三闸，防「脏」盖掉真信号）
            if advisories(["docs/ARCHITECTURE.md"]) != []:
                return "bug425-dirty-doc-not-degraded"
            # 锁 4（变异对照 / 判例-29）：CI 环境下**必须不降级**
            os.environ[STRICT_ENV] = "true"
            if advisories(_d) != []:
                return "bug425-ci-never-degrades"
            # 锁 4b（实现路径格）：闸 2 也必须真的作用到 rc 上——只测纯函数的话，
            # 把 run() 里那段降级改掉，锁 4 照样绿（判例-29 的原始形状）。
            if advisory_verdict(_d).rc != 1:
                return "bug425-ci-must-keep-rc1"
            os.environ.pop(STRICT_ENV, None)
            # 锁 5：--strict 环境下**必须不降级**
            if advisories(_d, strict=True) != []:
                return "bug425-strict-never-degrades"
            # 锁 6：**注入面**只认 *.mbt（不把 .md/.py 算进来）
            #   —— 用假 porcelain 文本，避免「干净 CI 上返回空列表 ⇒ all() 恒 True」的假绿
            _fake = "\n".join([" M src/a.mbt", " M docs/x.md", "?? scripts/y.py"]) + "\n"
            _got = dirty_mbt_files(porcelain_text=_fake)
            if _got != ["src/a.mbt"]:
                return "bug425-only-mbt-got-%r" % (_got,)
            # 锁 7（**变异对照·实现路径格**，判例-29）：降级**动作**必须真的落在 rc 上。
            #   前 6 格测的都是纯函数 advisories()——把 run() 里那段降级整段删掉，它们**照样全绿**
            #   （判例-29 的原始形状：机制格 ≠ 实现路径格）。本格直接断言 advisory_verdict().rc：
            #     · 脏 ⇒ rc **必须**是 0（降级生效）
            #     · 干净/闸生效 ⇒ rc **必须**是 1（违例照常红）
            #   删掉降级那段（让脏也回 1）⇒ 本格必红。
            if advisory_verdict(_d).rc != 0:
                return "bug425-dirty-must-degrade-rc0"
            if advisory_verdict(_d).warn_paths != _d:
                return "bug425-dirty-must-name-files"
            if advisory_verdict([]).rc != 1:
                return "bug425-clean-must-keep-rc1"
            if advisory_verdict(_d, strict=True).rc != 1:
                return "bug425-strict-must-keep-rc1"
        finally:
            if _saved is None:
                os.environ.pop(STRICT_ENV, None)
            else:
                os.environ[STRICT_ENV] = _saved
        # 锁 8（还原自证）：改过环境就得按原值改回去——`del` 不是「还原」，是「删掉宿主的东西」
        if os.environ.get(STRICT_ENV) != _saved:
            return "bug425-env-not-restored"
        return None
    _bad = _bug425()
    if _bad:
        print("SELFTEST FAIL [%s] BUG-425 advisory 三闸失守" % _bad)
        return 1
    done[0] += 1
    print("  ok  bug425-advisory-three-gates")

    # 12) BUG-456 实现路径格（判例-29 + **判例-30**）：`--fresh` 无 log_path 时必须**自取默认路径**。
    #     为什么是**静态读源码**而不是真跑：真跑要 `moon test` 全仓（分钟级），
    #     塞进 --selftest 会让每一次「门的门」都变成两分钟 —— 尺子会被人绕过。
    #     ⚠️ **判例-30 的正面教训（我第一版就踩了）**：模式串**自己就在本函数的注释里**，
    #     裸 `in` 断言于是恒绿（变异真代码后注释仍命中）。修法 = **行首锚定 + 带换行**：
    #     注释里那串前面是 `：` 后面是 ` 这一行`，构造不出 `"\n    if fresh and not args:\n"`。
    _src = Path(__file__).read_text(encoding="utf-8")
    _needle = "\n    if fresh and not args:\n"
    if _needle not in _src:
        print("SELFTEST FAIL [bug456-fresh-default-path] "
              "`--fresh` 无 log_path 的默认路径分支不见了（判据输入面又变成人手填）")
        return 1
    if 'temp/check_test_sync_fresh.log' not in _src:
        print("SELFTEST FAIL [bug456-fresh-default-path] 默认快照路径不见了")
        return 1
    done[0] += 1
    print("  ok  bug456-fresh-default-path")

    print(f"SELFTEST PASS {done[0]} 个变体各自命中自己指名的判据（计数由 run_case 实测累加，非手写）")
    return 0


def parse_log_counts(log):
    """从 moon test 日志解析 (total, passed, failed)。failed 缺省 None（旧格式未写）。"""
    m = re.search(
        r"Total tests:?\s*(\d+)\s*,\s*passed:\s*(\d+)(?:\s*,\s*failed:\s*(\d+))?",
        log,
    )
    if m is None:
        m = re.search(
            r"total=(\d+) passed=(\d+)(?: failed=(\d+))?", log)
    if m is None:
        return None
    failed = int(m.group(3)) if m.group(3) is not None else None
    return int(m.group(1)), int(m.group(2)), failed


def log_not_green(counts):
    """日志面判绿（BUG-350）：返回 None=全绿；否则返回不绿的原因。"""
    total, passed, failed = counts
    bad = []
    if passed != total:
        bad.append(f"passed={passed} != Total tests={total}")
    if failed is not None and failed != 0:
        bad.append(f"failed={failed} != 0")
    return "，".join(bad) if bad else None


def main():
    raw_args = sys.argv[1:]
    if raw_args == ["--selftest"]:
        return selftest()
    # ── R207：判据必须**拒绝未知旗标**（白名单 + 未知即拒）──────────────────────
    #
    # 旧形状：本尺**根本没有旗标概念**——任何 "-" 开头的 token 都落进 `args` 被当日志路径，
    # 于是 `--totl 1983`（拼错）得到的是 `REJECT 测试日志不存在：--totl` rc=2：
    #   · 报错指向**另一个名字**（把 flag 当路径），排查方向全错；
    #   · 更坏的一种是 `--stirct`：它既不生效、也不报错 ⇒ **强制闸被静默摘掉**，
    #     而被破坏的正是本尺唯一能给 CI 的那道闸（BUG-425 三闸里的闸 1）。
    #
    # ⇒ 判据读不懂的调用形状必须由**判据自己**报错，不许降级成「当路径解析」。
    #   这与 R178 同一条律：读不懂 ≠ 没问题，也不许借用别人的错误码说别的话。
    KNOWN_FLAGS = ("--selftest", "--strict", "--fresh", "--fresh-if-stale",
                   "--total", "--fix-dry-run", "--fix")
    unknown_flags = [a for a in raw_args if a.startswith("-") and a not in KNOWN_FLAGS]
    if unknown_flags:
        print("REJECT 未知旗标：%s" % "、".join(unknown_flags))
        print("       本尺接受的旗标：%s" % " / ".join(KNOWN_FLAGS))
        print("       其余位置只接受一个 moon test 日志路径（或 `--total <N>`）。")
        print("       为什么硬拒：判据读不懂的调用形状必须由判据报错 —— 降级成"
              "「当日志路径解析」会把拼写错误伪装成「文件不存在」（R207）。")
        return 2
    # 同一族守卫：`--total` **给<｜hy_place▁holder▁no▁813｜>值/位置不对**时必须明确拒，不许落到
    # 「把它当路径」或「静默忽略这一段、用另一个输入面偷偷跑出结论」。
    if "--total" in raw_args:
        _ti = raw_args.index("--total")
        _val_missing = _ti + 1 >= len(raw_args) or raw_args[_ti + 1].startswith("-")
        if _ti != 0 or _val_missing:
            print("REJECT `--total` 的调用形状不对：`--total <N>` 必须成对且处于首位"
                  "（实测到 --total 位于第 %d 个实参%s）" %
                  (_ti + 1, "、且缺值" if _val_missing else ""))
            print("       为什么硬拒：旧实现遇到这种形状会**静默换输入面**"
                  "（把它当日志路径，或忽略这一段去跑另一个分支），结论所属的输入面说不清（判例-16）。")
            return 2
    # R25（判例-25/33）：`--fresh` = 判前真跑一次全仓，跑完重写快照 + 源码面锚点。
    # BUG-425 闸 1：--strict 强制不许降级
    strict = "--strict" in raw_args
    raw_args = [a for a in raw_args if a != "--strict"]
    fresh = "--fresh" in raw_args
    # R109（BUG-498）：`--fresh-if-stale` = 「快照已同源就不重跑」（供电池里两把尺共享一次全仓）。
    # ⚠️ 它**不改 `--fresh` 的语义** —— 显式 `--fresh` 仍无条件真跑。
    if_stale = "--fresh-if-stale" in raw_args
    fresh = fresh or if_stale
    args = [a for a in raw_args if a not in ("--fresh", "--fresh-if-stale")]
    # `--fix-dry-run`：**只建议、不落盘**（判例-63）。
    # 旧名 `--fix`（写盘版）在 2026-10-26 实测误伤 19 文件 40+ 处 ⇒ 已删除，**不留任何落盘路径**。
    # 若有人仍敲 `--fix`，必须明确告诉他「这个功能已改为只建议」，不能静默当成 dry-run
    # （静默降级会让人以为文件已经改好了）。
    if "--fix" in args:
        print("REJECT `--fix`（写盘版）已废弃：它在 2026-10-26 实测误伤 19 个文档 40+ 处数字"
              "（把 native 面的 572 与历史读数 811/737/807 当成 JS 总数改写）。")
        print("       改用 `--fix-dry-run`：只列出建议与理由，**不落盘**，由人落最后一笔（判例-63）。")
        return 2
    do_fix = "--fix-dry-run" in args
    args = [a for a in args if a != "--fix-dry-run"]
    total = None
    # BUG-456：`--fresh` 允许**不带 log_path** —— 自己挑默认快照路径再去真跑。
    # 旧行为：`--fresh` 只在「已经给了 log_path」的分支里生效 ⇒ 裸敲 `--fresh` 直接
    #   `REJECT 无法从参数/日志解析测试总数`（我实测过一次），等于「真跑」这个能力
    #   **必须先知道一个文件路径才能用** —— 而路径不该是人的负担（判据输入面应自取）。
    if fresh and not args:
        args = ["temp/check_test_sync_fresh.log"]
    if args and args[0] == "--total" and len(args) >= 2:
        total = int(args[1])
    elif args:
        log_path = Path(args[0])
        # BUG-456：`--fresh` 的真跑必须**先于**「文件必须存在」检查 ——
        # 否则裸敲 `--fresh` 时默认快照路径还不存在 ⇒ 直接 REJECT，
        # 等于「真跑」这个能力先要知道一个已存在的文件才能用（顺序反了）。
        if fresh:
            # ── R109 · 「快照已新鲜就不重跑」（BUG-498）─────────────────────
            #
            # **为什么加这个分支**：电池里 `check_badge --fresh` 与 `check_test_sync --fresh`
            # **各自独立跑一次全仓** ⇒ 两次 ~8 分钟 = **~16 分钟**，这是电池跑不完的主因之一
            # （R61/63/66/68/69/71/79/81/108 连续 9 轮实测跑不完 ⇒ 终止）。
            #
            # 而它们**吃的是同一份快照**（`temp/pt27.log` + `.src` 锚点）⇒
            # **前一把跑完后，后一把看到的已经是新鲜快照** ⇒ 再跑一次是纯重复。
            #
            # **只在 `--fresh-if-stale` 下生效**（不是改 `--fresh` 的语义）：
            # 显式 `--fresh` 仍**无条件**真跑（那是它的契约：证明「文档 == 现实」）。
            #
            # ⚠️ 「新鲜」的判据是**源码面锚点同源**（判例-25 的同一把尺），不是 mtime。
            # ⚠️ 锚点读不到 / 不同源 ⇒ 照旧真跑（**不拿旧快照冒充现实**）。
            if if_stale and log_path.is_file():
                probs, _info = anchor_problems(str(log_path))
                if not probs:
                    print("FRESH-SKIP 快照源码面锚点已同源（%s）⇒ 跳过重跑（共享前一把的产物）"
                          % log_path)
                    fresh = False
        if fresh:
            ok, tail = run_fresh(str(log_path))
            print("FRESH 真跑全仓：%s" % ("成功" if ok else "失败"))
            for ln in tail.splitlines():
                print("  " + ln)
            if not ok:
                print("REJECT --fresh 跑不出真值（rc≠0）⇒ rc=2，不拿旧快照冒充现实")
                return 2
        if not log_path.is_file():
            print(f"REJECT 测试日志不存在：{args[0]}（判据输入面缺失，拒绝出结论）")
            return 2
        # 判例-25：与 check_badge 共用同一份源码面锚点（scripts/_badge_anchor.py）。
        # 没有这一关，「换个人只跑本尺」照样会被旧快照骗绿——那正是判例-25 的病灶。
        aprobs, _ainfo = anchor_problems(str(log_path))
        if aprobs:
            for _k, t in aprobs:
                print(t)
            return 2
        log = log_path.read_text(encoding="utf-8", errors="replace")
        counts = parse_log_counts(log)
        if counts is None:
            print("REJECT 无法从参数/日志解析测试总数")
            return 2
        why = log_not_green(counts)
        if why:
            print(f"FAIL 测试日志未全绿：{why}（BUG-350：只取 Total tests 会把几乎全挂的日志判绿）")
            return 1
        total = counts[0]
    if total is None:
        print("REJECT 无法从参数/日志解析测试总数")
        return 2
    if do_fix:
        ok_n, q_n = print_suggestions(str(total))
        # 只建议、不落盘；判据本身照常复判，把「现在红不红」如实说清
        print("")
    return run(str(total), strict=strict)


if __name__ == "__main__":
    sys.exit(main())
