# 2026-10-20 副机报告：doctor 检查 4 恒红修复（补根任务 verify）

任务号：T0-slave-doctor-check4-root-verify ｜ 分支：`slave/fix/doctor-check4-root-verify`（base `gitcode/master` @ `34ce658`）｜ 记账：BUG-331 FIXED、BUG-332 OPEN

## 结果摘要

`fist-mbt doctor` 的 `[4/5] 七态机闭环` 长期恒红。根因不是引擎状态机，是 CLI 少一步：**`verify(叶子)` 的向上归并只把根任务推到「待验收」，不代替根任务自己 complete**，而 `archive` 的前置门是 `is_completed()`。doctor 直接 archive 根 ⇒ 必被 `仅已完成任务可归档，当前状态: 待验收` 拒绝。

改动只在 `cmd/cli/main.mbt`：把检查 4 的 8 层嵌套 `Err(_) => false` 抽成私有 `doctor_closed_loop() -> Result[Unit, String]`，补上缺失的 `verify(根)`，每步 Err 带步名上抛，❌ 行改为打印真实原因。改后本机不可复读（见「遗留风险」1），语义面已由实跑取证。

## 证据

全部为本机实跑读数，工具链 moon 0.1.20261016 / moonc v0.10.16+b1a0e846e（`MOONC_OVERRIDE` shim 绕开 `\\?\` 路径 ICE）：

1. **复现**：`node dist/fist-mbt.js doctor` ⇒ `❌ [4/5] 七态机闭环失败` + `4/5 checks 通过`；`echo $?` ⇒ **0**（⇒ BUG-332）。同机 `node dist/fist-mbt.js demo` ⇒ `🎉 七态闭环全绿 ✅`。
2. **定位**（doctor 吞错，转 MCP 面逐步取证）：`temp/doctor4_probe.py` spawn `node dist/fist-mbt.js serve`（`FIST_DB_PATH` 显式改道 `temp/`，遵 BUG-122 隔离针），按 doctor 同序列逐工具调用并打印返回：
   - `verify(叶)` 后 `get(根)` ⇒ `status":"待验收"`；
   - A 支 `archive(根)` ⇒ `仅已完成任务可归档，当前状态: 待验收`；
   - B 支 `verify(根)` ⇒ `已完成` ⇒ `archive(根)` ⇒ `已归档`。
3. **编译判据**：master 上 cmd/cli **根本没被检查**（`src/store` 编译失败使下游整包跳过，main.mbt 诊断 0 条），所以先证明"改了没人编译"这个风险，再摘掉它——把在飞的 BUG-328 适配（17 份 src）临时取进工作树跑 `moon check --target js --json`：`status=success`、`diagnostic_errors=0`、`diagnostic_warnings=1920`（与 BUG-328 单跑逐项相同 ⇒ 本单 warning 增量 0）。main.mbt 全部 3 条诊断都在存量行（code 2 unused `e1`＝检查 1、code 20 deprecated `Show`×2＝检查 5），改动行 0 条。
4. **还原**：临时取进的 src 与顺手被改写的 `*.mbti`（BUG-330 的 `Int`→`Int32` 规范化）全部还原，`git status` 提交面只剩本单 4 份文件。
5. **只读守卫**：`check_mbti_sync` / `check_pkg_imports` / `check_demo_isolation` / `check_tools_sync` = PASS。`check_entry_paths`（docs/SOP.md:44 退役入口）、`check_doc_surface`（USAGE.md 自述 0.3.8 ≠ moon.mod 0.3.9）、`check_scripts_index`（`run_check_t0r21.py` 未登记）、`gen_plugins --check`（13 份插件态漂移）= FAIL，四条在 HEAD 同红；对 bugs.md 那笔追加另做了对照自证——把 `memory/bugs.md` 换回 HEAD 版重跑 `gen_plugins --check`，输出逐字相同 ⇒ 红不是本单引入的形态。
6. `moonfmt.exe cmd/cli/main.mbt -w` 直调通过（不走 `moon fmt`，其自身在本机有 ICE，见 BUG-329）。

## 分析

- 同一份引擎语义在两个 CLI 子命令里给出相反结论（demo 绿 / doctor 红），差异面只有 `verify(根)` 这一步——`main.mbt:264-273` 的 demo 第 7 步本来就是 `verify(根)`→`archive(根)`。仓库里还有一份专门复刻 doctor 的探针 `src/engine/engine_doctor_closed_loop_test.mbt:54-57`，它带 `verify(根)` 且每步 `abort("<步名>: …")`：**同一个缺陷，测试面写对了、CLI 面写漏了**，而 CLI 面把 Err 吞成 Bool，所以它一直红着、没人能看到原因。
- 因此本单交付两件事：把缺的一步补上，并把吞错面拆掉（Err 带步名）。后者是这单不可诊断的成因，不是顺手加的糖。
- 刻意保守的两处：`claim(叶)` 结果照旧丢弃（HEAD 用 `let _ =`，改成硬门会给本检查多加一个失败面）；交付物文案沿用 R10 审计门禁要求的真实交付物，不改。

## 任务分配记录

- 副机（我）亲自做：用命令自证 → MCP 面逐步取证 → 定根因 → 改 CLI → 编译判据设计（含"下游被跳过"这一陷阱）→ 记账与本报告。
- 无子代理：范围是单文件 + 一次编译验证 + 一次 MCP 探针，分流成本高于收益。

## 资源消耗

- 命令数：约 20 次（2 次 doctor、1 次 demo、3 次 MCP 探针、2 次 `moon check`（各约 40–90s）、1 次 moonfmt、8 次守卫、若干 git 状态核对）。
- 新增一次性脚本 4 份，全部落在 `temp/`（gitignore 面，不进提交）：`doctor4_probe.py`、`raw_probe.py`、`dump_schema.py`、`diag.py`。
- 工作树临时态两次（取进/还原 17 份 src、还原 `*.mbti`），均已复原，`git status` 干净后仅剩本单文件。

## 遗留风险

1. **端到端读数未本机复读**：本机 `moon build`/`moon test` 物理跑不了（BUG-329 缺 `~/.moon/lib/core/_build/js/release/bundle/core.core`，最小工程同样挂）⇒ `dist/fist-mbt.js` 无法重编，「doctor 现在 5/5」交 CI/主机复核。改动是纯 CLI 逻辑，编译面已由证据 3 覆盖。
2. **四条守卫在 HEAD 同红**，本单不修、也不因本单变好；其中 `gen_plugins --check` 的插件态里嵌着账本投影句（`BUG-1~323 … 12 条待修`），本单入账 2 条后该投影比真源更旧 9 条——重新生成插件是独立决策，未夹带。
3. **`verify(根)` 的 `verifier` 用 `"leader"`**：与 demo、引擎探针一致；若日后 `verify` 加权限门（类似 archive 的 human_steward 硬门），doctor 与 demo 要一起改。
4. **BUG-332 未修**：doctor 有失败仍 `exit 0`，`scripts/blackbox/e2e_irm_line.py:383` 的 `doctor=0` 判据是空门。修法（失败数 >0 时 `cli_exit(1)`）会改 CLI 契约并可能触发安装器自动还原分支 ⇒ 只出方案等主机定。
5. **合并冲突面**：`memory/2026-10-20.md` 与 `memory/bugs.md` 尾部与 `slave/fix/moonc-0.10.16-result-api` 是 add/add 与尾追冲突；建议合序 misc(327) → fix(migrate-selftest) → fix(moonc 328) → fix(doctor 331) → docs(326)。

## 后续建议

1. 让 CI 或主机跑一次 `node <构建产物> doctor` 并断言含 `5/5`，把这单的红→绿钉成判据（当前 `moon test` 覆盖不到 CLI 面输出）。
2. 顺势收掉三条存量文档面红（`USAGE.md` 版本、`docs/SOP.md:44` 退役入口、`scripts/run_check_t0r21.py` 登记/删除），各一 PR。
3. 给 `archive` 的前置门补一条负例测试（"待验收不可归档"），把本单的因果锁在引擎测试面，避免下次有人再抄漏一步。
4. 主机侧解绑 BUG-329（随发行包带上 `core/_build/js/release/bundle/core.core`，或把工具链钉回发行时可复现的版本），否则"构建 fist-mbt 命令"这一环在副机只能复用已发布的 `dist/`。

## 超额内容

- 未申请即做：MCP 面 A/B 双支对照探针（除了定位还拿到"补 verify 即绿"的正证据）、`tools/list` schema 落盘（`temp/schemas.json`，发现 `publish` 的 ns 参数名是 `namespace` 而非 `ns`，且自定义 ns 下 `get/plan/verify/archive` 无 ns 入口 ⇒ 跨 ns 单据在 MCP 面不可寻址，未入账，供主机判断是否成单）。
- 未夹带：`.mbti` 的 `Int`→`Int32` 规范化、17 份 src 的 BUG-328 适配、插件再生成——都留在各自的单里。

## 来源

- 本机实跑：`node dist/fist-mbt.js doctor|demo|serve`、`moon check --target js --json`（`temp/check_doc4.json`、`temp/check_doc4b.json`）、`moonfmt.exe`、`scripts/check_*.py`、`scripts/gen_plugins.py --check`。
- 代码面：`cmd/cli/main.mbt`（检查 4、demo 第 7 步）、`src/engine/engine.mbt:495-626`（verify 向上归并 / archive 前置门）、`src/engine/engine_doctor_closed_loop_test.mbt`。
- 记账面：`memory/bugs.md` BUG-331/332、`memory/2026-10-20.md`；关联在飞单 BUG-328/329/330、BUG-122（隔离针约定）。
