# fist-mbt/pool —— 跨机共享池的**公开层**

> 与 `.fist-mbt/` 的边界：`.fist-mbt/` 是**机器独有、gitignored** 的运行目录；
> `fist-mbt/pool/` 是**随主仓提交、所有机器可见**的公开层。跨机交互只走这里。

## 目录

```
fist-mbt/pool/
  machines.yaml                 # 机器注册表（machines: {}）
  tasks/
    backlog/                    # 待认领
    claimed/<machine-id>/       # 已被某台机器认领（移入即锁，git 冲突即抢单失败）
    done/                       # 已完成/已归档
    failed/                     # 反复打回，需人工判断
```

一个任务 = 一个 `TASK-<id>.yaml` 文件。**不要把 SQLite `.db` 提交进仓**：数据库仍是本机私有，
公开层是它的 YAML 投影（`run_fist_task_pool.py export-db` 生成）。

## 交互流程（两台机器）

```bash
# 0) 任一台机器：先拉最新公开层
git pull --rebase

# A 机发布任务（默认池根就是 fist-mbt/pool）
python scripts/run_fist_task_pool.py publish /tmp/TASK-123.yaml
git add fist-mbt/pool/tasks && git commit -m "task-pool: publish TASK-123" && git push

# B 机认领（先 pull；claim 会把文件移到 claimed/<machine-b>/）
git pull --rebase
python scripts/run_fist_task_pool.py claim TASK-123 machine-b
git add fist-mbt/pool/tasks && git commit -m "task-pool: claim TASK-123 by machine-b" && git push

# A 机下一轮 pull 就能看到 claimed/machine-b/TASK-123.yaml
git pull --rebase
python scripts/run_fist_task_pool.py list --status claimed
```

认领冲突：两台同时 claim 同一任务时，后 push 的会收到 non-fast-forward；
**不要 force push**，`git pull --rebase` 后重新 `list/claim`，以公开层文件状态为准。

## 从本机 SQLite 导出到公开层

```bash
# 把本机任务库（tasks 表）投影成公开 YAML；同一个 id 已存在时默认跳过
python scripts/run_fist_task_pool.py export-db \
  --db "$FIST_DB_PATH" --namespace fist-mbt

# 确认 diff 后再提交
git status --short fist-mbt/pool/tasks
git add fist-mbt/pool/tasks && git commit -m "task-pool: export fist-mbt tasks" && git push
```

## 纪律

- 公开层内容会随主仓公开：**任务描述不得写密钥、token、个人隐私**。需要保密的内容放本机 `.fist-mbt/`，不要 export。
- `claimed/`、`done/`、`failed/` 的移动是唯一状态迁移；不要手改 `status` 字段来绕过目录。
- 池根可用 `--root` 或 `FIST_TASK_POOL_ROOT` 覆盖；默认 = `<repo>/fist-mbt/pool`。
