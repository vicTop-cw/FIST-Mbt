#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""moonbit 5 项目 DevEco 巡检 cron 驱动 — pidfile 防重入。

owner 指令 2026-12-17：5 个 moonbit 项目（rx-mbt / mcp-watcher / vsql-mbt /
moon-acceptance / sigma-lang）各建一个 60 分钟巡检 cron；pid 存活则跳过本次，
否则启动新实例。

防重入语义（pidfile，非时间锁）：
  - 启动时读 <project>/.devco_patrol.pid；进程存活 ⇒ 跳过（exit 0）。
  - 进程已死（或 pidfile 缺失/非法）⇒ 写本进程 pid，执行巡检，结束后删 pidfile。
  - 与 seekmoon 的时间锁不同：这里按真实进程存活判定，长跑任务不会被时间锁误杀。

巡检内容按项目分两类（owner 指令）：
  - rx-mbt / mcp-watcher / vsql-mbt      ：找 bug 修复完善
  - moon-acceptance / sigma-lang        ：推进打磨优化完善

执行者 = deveco（E:\\Tools\\deveco-cli\\deveco.cmd run），全程 MCP 工具操作。
无弹窗：由外层 hidden.vbs 以 WshShell.Run cmd, 0 拉起，本脚本不新开控制台。

环境变量（可覆盖，不钉死盘符）：
  FIST_AI_ROOT   AI 项目根（默认 E:\\IDEProjects\\AI）
  DEVECO_CLI     deveco CLI 路径（默认 E:\\Tools\\deveco-cli\\deveco.cmd）
"""
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime

# 5 个 moonbit 项目 + Nodea（Rust 数据流语言，cargo 验证链）+ 巡检主题分类
# session：每任务固定 sessionId（deveco run -s <id> 续同会话，上下文跨轮累积；
# 首轮会话不存在时脚本自动去掉 -s 裸跑一次，会话建立后后续轮次自动续上）
# 2026-12-19 复核修正：12-18 关停依据的「池空」查的是同名副本库（fist-mbt.db），漏了各项目
# ns 库（vsql-mbt.db 等）——复核发现 vsql-mbt 22 待领取/9 拆分中、待验收多在 12-16~19 更新，
# 巡检一直在干活 ⇒ 恢复三项目；mcp-watcher 无 ns 任务池，保持关停。
# 2026-12-20 owner 指令：先专注一个项目将推进类任务搞定（vsql-mbt：22 待领取 + 9 拆分中）；
# 找 bug/打磨等才是巡检形态——其他项目池清/恢复巡检时再加回。
PROJECTS = [
    {"name": "vsql-mbt",        "theme": "bugfix",    "session": ""},
    {"name": "rx-mbt",          "theme": "bugfix",    "session": "patrol-rx-mbt"},
    # {"name": "mcp-watcher",     "theme": "bugfix",    "session": "patrol-mcp-watcher"},  # 关停：无 ns 任务池（12-19 首轮实测误随队）
    {"name": "moon-acceptance", "theme": "polish",    "session": "patrol-moon-acceptance"},
    {"name": "sigma-plan",      "theme": "polish",    "session": "patrol-sigma-plan"},
    {"name": "Nodea",           "theme": "selfdrive", "session": "patrol-Nodea"},  # Rust 项目，cargo 验证链，自主推进
]

BUGFIX_PROMPT = (
    "使用 fist-mbt MCP 工具领取并处理任务池里 namespace={ns} 的 DevEco 巡检任务"
    "《DevEco 巡检：找 bug 修复完善》（状态待领取）。流程：① task_list 找到并 claim；"
    "② 找本仓 bug 并修复（moon check/build/test 全量定位真实缺陷，每修一处带验证+回归锁）、"
    "修复后完善文档/账本/CHANGELOG；③ execute 写交付摘要后 submit。"
    "验收：全量测试绿 + fmt 门绿。"
    "【特性单兜底】若任务池无《DevEco 巡检》待领取单，但有其他「待领取」特性单"
    "（描述含 G1/G2/... 或引用 PLAN_*.md 计划文档），则改领该特性单：按其 description "
    "与引用的 PLAN 文档对应章节落地（守计划 §范围纪律的不做清单），同样 execute+submit；"
    "特性单完成后回写计划文档勾选。无任何待领取单才空跑退出。"
    "硬性约束：只在本仓工作区内操作，禁止读写仓外路径，禁止开新窗口；"
    "一切临时文件/备份/变异对照样本一律落本仓内 temp/ 目录（如 <本仓>/temp/xxx.bak），"
    "严禁使用系统 %TEMP% 或 C:\\Users\\...\\AppData\\Local\\Temp 等仓外目录——"
    "变异对照测试要在仓内 temp/ 里备份源文件再改，跑完即删。"
)
POLISH_PROMPT = (
    "使用 fist-mbt MCP 工具领取并处理任务池里 namespace={ns} 的 DevEco 巡检任务"
    "《DevEco 巡检：推进打磨优化完善》（状态待领取）。流程：① task_list 找到并 claim；"
    "② 推进：在既有迭代基础上继续完善本仓能力；打磨优化：代码质量/测试覆盖/文档对齐现状；"
    "③ execute 写交付摘要后 submit。验收：全量测试绿 + fmt 门绿。"
    "硬性约束：只在本仓工作区内操作，禁止读写仓外路径，禁止开新窗口；"
    "一切临时文件/备份/变异对照样本一律落本仓内 temp/ 目录（如 <本仓>/temp/xxx.bak），"
    "严禁使用系统 %TEMP% 或 C:\\Users\\...\\AppData\\Local\\Temp 等仓外目录——"
    "变异对照测试要在仓内 temp/ 里备份源文件再改，跑完即删。"
)
# Nodea 是 Rust 数据流语言项目（125 个 .rs），验证链=cargo check/build/test（非 moon）。
# 主题=自主推进：认领 ns=nodea 待领取任务，推进数据流执行器/运行时 spec/测试覆盖/文档对齐。
SELFDRIVE_PROMPT = (
    "使用 fist-mbt MCP 工具自主推进 Nodea 数据流语言项目（Rust，验证链=cargo check/build/test，"
    "非 moon）。流程：① task_list 查看 namespace=nodea 的任务池，认领适合自主推进的任务并 claim；"
    "② 自主推进：数据流图执行器完善、运行时 spec 落地、cargo test 覆盖提升、"
    "NODEA_CORE/RUNTIME_SPEC 文档与代码对齐现状；③ 每完成一处带 cargo test 验证 + 回归；"
    "④ execute 写交付摘要后 submit。验收：cargo check 0 error + cargo test 全绿 + cargo fmt --check 绿"
    " + 本轮改动已 git commit（done 的定义含提交：未提交的改动不算交付，提交信息按 Conventional Commits；只 commit 不 push）。"
    "硬性约束：只在本仓工作区内操作，禁止读写仓外路径，禁止开新窗口；"
    "一切临时文件/备份/变异对照样本一律落本仓内 temp/ 目录（如 <本仓>/temp/xxx.bak），"
    "严禁使用系统 %TEMP% 或 C:\\Users\\...\\AppData\\Local\\Temp 等仓外目录——"
    "变异对照测试要在仓内 temp/ 里备份源文件再改，跑完即删；"
    "注意有其它 agent 可能同步干活，只认领明确属于自主推进的任务，勿碰他人活跃任务。"
)

TIMEOUT_SEC = 2400  # 单项目巡检上限（40 分钟，留 20 分钟给下一轮）


def ai_root():
    return os.environ.get("FIST_AI_ROOT", r"E:\IDEProjects\AI")


# 配额耗尽标记文件：deveco 免费配额是全局共享的（跨所有项目/会话），撞一次墙
# 意味着后续每轮巡检都会空跑撞墙（pidfile 防重入只防并发，不防配额墙）。
# 命中配额错误即写此标记（含重置时刻），后续轮次在重置时刻前直接跳过。
QUOTA_FLAG = os.path.join(
    os.environ.get("FIST_AI_ROOT", r"E:\IDEProjects\AI"),
    "FIST-Mbt", "temp", ".devco_quota_exhausted")
# deveco 配额耗尽的确定性错误特征（逐字来自 CLI 回执，2026-12-18 实测）
QUOTA_ERR_MARKERS = (
    "used up your free quota",
    "free quota for the current cycle",
)
QUOTA_RESET_RE = re.compile(r"reset at (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})")


def quota_exhausted_until():
    """返回配额重置时刻的 datetime；未耗尽/标记无效返回 None。"""
    if not os.path.isfile(QUOTA_FLAG):
        return None
    try:
        with open(QUOTA_FLAG, "r", encoding="utf-8") as f:
            txt = f.read().strip()
        dt = datetime.strptime(txt, "%Y-%m-%d %H:%M:%S")
        # 已过重置时刻 ⇒ 标记失效，清掉（让下轮真跑）
        if datetime.now() >= dt:
            try:
                os.remove(QUOTA_FLAG)
            except OSError:
                pass
            return None
        return dt
    except (ValueError, OSError):
        return None


def mark_quota_exhausted(output):
    """从 deveco 输出里识别配额耗尽，写标记文件（含重置时刻）。返回是否命中。"""
    if not output:
        return False
    if not any(m in output for m in QUOTA_ERR_MARKERS):
        return False
    m = QUOTA_RESET_RE.search(output)
    reset_str = m.group(1) if m else ""
    try:
        os.makedirs(os.path.dirname(QUOTA_FLAG), exist_ok=True)
        with open(QUOTA_FLAG, "w", encoding="utf-8") as f:
            f.write(reset_str or "unknown")
    except OSError:
        pass
    return True


def deveco_cli():
    return os.environ.get("DEVECO_CLI") or r"E:\Tools\deveco-cli\deveco.cmd"


# 执行通道（2026-12-20 owner 指令：统一走 actus 发巡检任务）
#   actus  通道：actus run ai.run '<json>'——vendor 可切 deveco/openseek（额度接力）
#   deveco 通道：直连 deveco.cmd run（旧路径，备用）
RUNNER = os.environ.get("ACTUS_PATROL_RUNNER", "actus")
# ai.run 的 vendor：deveco（免费额度）/ openseek（vsql 奖励 ¥300 付费额度接力）/ ofm（OFM 免费模型粮草接力）
AI_VENDOR = os.environ.get("ACTUS_AI_VENDOR", "deveco")
# vendor 链（owner 指令 2026-12-25②）：deveco→fist-auto→loomy→新渠道
#   deveco 配额尽 → fist-auto（FIST-Mbt 自有网关 svc-freebuff 18643，不拉 atomcode 服务）
#   fist-auto 免费池尽 → loomy（OFM 18900 loomy 渠道 9 模型）
#   loomy 尽 → 才议新渠道（ACTUS_AI_VENDOR env 显式指定）
# fist-auto endpoint：svc-freebuff 18643（FIST-Mbt 自有 OpenAI 兼容网关）
FIST_AUTO_ENDPOINT = os.environ.get("FIST_AUTO_ENDPOINT", "http://127.0.0.1:18643/v1")
# loomy endpoint：OFM standalone 18900（loomy 渠道模型）
OFM_ENDPOINT = os.environ.get("FIST_OFM_ENDPOINT", "http://127.0.0.1:18900/v1")
# vendor 链开关（默认全开；ACTUS_VENDOR_CHAIN=deveco-only 可退回单 deveco）
VENDOR_CHAIN = os.environ.get("ACTUS_VENDOR_CHAIN", "full").lower()


def _probe_vendor_alive(vendor, endpoint, key_env=None, timeout=5):
    """探测 vendor endpoint 是否活（/health 可达）。

    返回 True=活（可用），False=不可达/尽。用于 vendor 链逐级降级判定。
    key_env：Bearer key 的环境变量名（None=无需 key，如 /health）。
    /health 在根路径（非 /v1/health）——endpoint 含 /v1 时剥回根探测（svc-freebuff/OFM 实测）。
    """
    import urllib.request
    import urllib.error
    # /health 在根路径：剥 endpoint 尾部 /v1（http://127.0.0.1:18643/v1 → http://127.0.0.1:18643）
    base = endpoint.rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3].rstrip("/")
    try:
        req = urllib.request.Request(base + "/health", method="GET")
        if key_env:
            key = os.environ.get(key_env, "").strip()
            if key:
                req.add_header("Authorization", "Bearer " + key)
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.status == 200
    except Exception:
        return False


def effective_vendor():
    """巡检 vendor 选择（fallback 链）：deveco→fist-auto→loomy→新渠道（owner 指令②）。

    优先级：
      1. ACTUS_AI_VENDOR env 显式指定（用户意图优先，不自动切）
      2. ACTUS_VENDOR_CHAIN=deveco-only → 单 deveco（退回旧行为）
      3. deveco 配额未耗尽 → deveco（主执行者）
      4. deveco 配额耗尽 + fist-auto 活 → fist-auto（自有网关粮草，不拉 atomcode）
      5. fist-auto 不可达/尽 + loomy 活 → loomy（OFM loomy 渠道）
      6. 全尽 → deveco（撞墙等重置，不无限切；新渠道需 ACTUS_AI_VENDOR env 显式指定）

    返回 (vendor, reason) —— reason 供日志/汇报（为什么选这个 vendor）。
    """
    explicit = os.environ.get("ACTUS_AI_VENDOR", "").strip()
    if explicit:
        return explicit, "env explicit"
    # 退回单 deveco 模式
    if VENDOR_CHAIN == "deveco-only":
        return "deveco", "vendor chain disabled (deveco-only)"
    # quota 检查：deveco 配额是否耗尽
    exhausted_until = quota_exhausted_until()
    if exhausted_until is None:
        return "deveco", "quota available"
    # deveco 配额耗尽 → vendor 链降级：fist-auto → loomy → 撞墙
    # fist-auto（FIST-Mbt 自有网关 svc-freebuff 18643，不拉 atomcode 服务）
    if _probe_vendor_alive("fist-auto", FIST_AUTO_ENDPOINT, "FIST_AUTO_KEY"):
        return "fist-auto", "deveco quota exhausted, fist-auto fallback (svc-freebuff 18643)"
    # loomy（OFM standalone 18900 loomy 渠道 9 模型）
    if _probe_vendor_alive("loomy", OFM_ENDPOINT, "FIST_OFM_KEY"):
        return "loomy", "deveco+fist-auto exhausted, loomy fallback (OFM 18900)"
    # 全尽 → 撞墙等重置（不无限切；新渠道需 ACTUS_AI_VENDOR env 显式指定）
    return "deveco", "all vendors exhausted until %s, waiting for reset" % exhausted_until.strftime("%H:%M")


def actus_cmd():
    return os.environ.get("ACTUS_CLI") or "actus"


# run_project 的参数 ai_root 遮蔽同名函数——actus 仓根在模块级算好
_ACTUS_ROOT = os.path.join(ai_root(), "actus")


def pid_alive(pid):
    """Windows: tasklist 查进程；非 Windows: os.kill(pid, 0)。"""
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            out = subprocess.run(
                ["tasklist", "/FI", "PID eq {}".format(pid), "/NH"],
                capture_output=True, text=True, timeout=15,
                errors="replace",  # tasklist 在中文 Windows 输出 GBK；pid 是 ASCII，替换非法字节不影响判定
            )
            # 进程不存在时 tasklist 输出含 "INFO: No tasks" 或不含该 pid
            return str(pid) in (out.stdout or "")
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def read_pid(pidfile):
    if not os.path.isfile(pidfile):
        return None
    try:
        with open(pidfile, "r", encoding="utf-8") as f:
            return int(f.read().strip())
    except (ValueError, OSError):
        return None


def run_project(proj, ai_root, deveco):
    name = proj["name"]
    theme = proj["theme"]
    workdir = os.path.join(ai_root, name)
    pidfile = os.path.join(workdir, ".devco_patrol.pid")
    logfile = os.path.join(workdir, "temp", "devco_patrol.log")

    if not os.path.isdir(workdir):
        print("[{}] SKIP: 项目目录不存在 {}".format(name, workdir))
        return 0

    # 配额耗尽检测：免费配额全局共享，撞墙后每轮都会空跑。重置时刻前直接跳过。
    until = quota_exhausted_until()
    if until is not None:
        print("[{}] SKIP: deveco 免费配额已耗尽，重置时刻 {} 之前不空跑".format(name, until))
        return 0

    # pidfile 防重入：进程存活则跳过
    old_pid = read_pid(pidfile)
    if old_pid is not None and pid_alive(old_pid):
        print("[{}] SKIP: 上一巡检进程仍存活 (pid={})".format(name, old_pid))
        return 0

    # 写本进程 pid
    os.makedirs(os.path.dirname(logfile), exist_ok=True)
    with open(pidfile, "w", encoding="utf-8") as f:
        f.write(str(os.getpid()))

    if theme == "bugfix":
        prompt = BUGFIX_PROMPT.format(ns=name)
    elif theme == "selfdrive":
        prompt = SELFDRIVE_PROMPT.format(ns=name)
    else:
        prompt = POLISH_PROMPT.format(ns=name)
    os.environ["PYTHONIOENCODING"] = "utf-8"
    sid = proj.get("session", "")
    if RUNNER == "actus":
        # actus 统一通道：ai.run 按 vendor 分发（deveco 免费额度 / openseek 付费接力 / ofm 粮草接力）
        vendor, vendor_reason = effective_vendor()
        params = {"vendor": vendor, "prompt": prompt, "cwd": workdir,
                  "timeout_s": TIMEOUT_SEC}
        # OFM vendor 需注入 endpoint（actus registry _build_ofm 读 ofm_endpoint 参数或 FIST_OFM_ENDPOINT env）
        if vendor == "ofm":
            params["ofm_endpoint"] = OFM_ENDPOINT
        if sid:
            params["session_id"] = sid
        base_cmd = [actus_cmd(), "run", "--yes", "ai.run",
                    json.dumps(params, ensure_ascii=False)]
    else:
        base_cmd = [deveco, "run"]
        if sid:
            base_cmd += ["-s", sid]

    def spawn(with_session):
        if RUNNER == "actus":
            if with_session:
                cmd = list(base_cmd)
            else:
                params = json.loads(base_cmd[-1])
                params.pop("session_id", None)
                cmd = [actus_cmd(), "run", "--yes", "ai.run",
                       json.dumps(params, ensure_ascii=False)]
        else:
            cmd = list(base_cmd) + [prompt] if with_session else [deveco, "run", prompt]
        # actus 的 _repo_root() 靠 cwd 向上探测 libs/ai_cli，项目 cwd 下探测不到——显式注入仓根
        env = dict(os.environ)
        env.setdefault("ACTUS_REPO_ROOT", _ACTUS_ROOT)
        return subprocess.Popen(
            cmd,
            env=env,
            cwd=workdir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            # Windows: CREATE_NO_WINDOW 确保不弹黑窗（外层 vbs 已 vbHide，双保险）
            creationflags=(0x08000000 if os.name == "nt" else 0),
        )

    def run_capture(proc):
        """communicate + 超时杀进程；返回 (out, rc)。"""
        try:
            out, _ = proc.communicate(timeout=TIMEOUT_SEC)
            return out, proc.returncode
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            print("[{}] TIMEOUT after {}s".format(name, TIMEOUT_SEC))
            return out, -1

    try:
        out, rc = run_capture(spawn(with_session=bool(sid)))
        # 首轮固定会话不存在：去掉 -s 回退裸跑一次，会话由 deveco 新建。
        # actus 通道 rc=0 但 ai.run 业务失败（data.status=failed）同样回退。
        low = (out or "").lower()
        biz_fail = '"status": "failed"' in low or "session not found" in low
        if sid and (rc != 0 or biz_fail) and ("session" in low and ("not found" in low or "no such" in low or "unknown" in low)):
            print("[{}] fixed session {} 不存在，回退裸跑重建会话".format(name, sid))
            out, rc = run_capture(spawn(with_session=False))
        with open(logfile, "a", encoding="utf-8") as f:
            f.write("\n=== {} {} rc={} ===\n".format(
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"), theme, rc))
            f.write((out or "")[-4000:])
        # 配额耗尽识别：命中即写标记，后续轮次在重置时刻前跳过（避免反复空跑撞墙）
        if mark_quota_exhausted(out or ""):
            print("[{}] QUOTA-EXHAUSTED: 免费配额耗尽，已写标记（重置时刻前跳过后续轮次）".format(name))
        print("[{}] done rc={} theme={}".format(name, rc, theme))
        return rc if rc >= 0 else 1
    finally:
        # 结束删 pidfile（本轮实例已退出）
        try:
            if os.path.isfile(pidfile):
                cur = read_pid(pidfile)
                if cur == os.getpid():
                    os.remove(pidfile)
        except OSError:
            pass


def main():
    root = ai_root()
    deveco = deveco_cli()
    print("[devco-patrol-cron] {} start".format(
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    if not os.path.isfile(deveco):
        print("FATAL deveco CLI 不存在: {}".format(deveco))
        return 2
    failures = 0
    for proj in PROJECTS:
        try:
            rc = run_project(proj, root, deveco)
            if rc != 0:
                failures += 1
        except Exception as e:  # noqa: BLE001
            print("[{}] EXCEPTION: {}".format(proj["name"], e))
            failures += 1
    print("[devco-patrol-cron] done failures={}".format(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
