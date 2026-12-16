# 公开任务池

本目录是 `fist-mbt/pool/tasks/` 的公开层任务池，随主仓提交。协议、认领冲突处理和
SQLite 导出方式见上级 [`../README.md`](../README.md)。

- `backlog/`：待认领
- `claimed/<machine-id>/`：已认领（移动即锁）
- `done/`：完成/归档
- `failed/`：反复失败，需人工判断
