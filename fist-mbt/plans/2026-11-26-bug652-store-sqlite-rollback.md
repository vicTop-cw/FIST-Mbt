# 单条清欠续做：BUG-652 store_sqlite 事务回滚修复（T0r123）

## 由来
T0r123 是 P19「bughunter-builtin-autonomy-loop」清欠项 T0r118（已完成）的**续做尾单**：
P19 把 BUG-652 立为修复任务派发后即归档，该修复单漏在台账外（全库无引用）。
本计划只做这一件事，让孤儿单重新可追踪、可被派发循环消费。

源缺陷实证（本机直读源码，2026-11-26）：
`src/store/store_sqlite.mbt:285` 与 `:327` 仍是 `ignore(db.prepare("ROLLBACK"))`——
只 prepare 不 execute，事务从不回滚、错误锁存。同函数 BEGIN(:251-259)/COMMIT(:330-338)
是正典写法，两处 ROLLBACK 未对齐。

- [ ] **一：修复 fb_txn 两处 ROLLBACK 并补失败路径回归锁**
  池内真单：`T0r123`（ns=autoplan，status=待领取，priority=中，assignee=空）。
  边界与验收以该单正文为准（只许动 `store_sqlite.mbt` 两处 ROLLBACK +
  `store_fb_test.mbt`；含变异对照必做、`moon fmt` + fmt 门为 0）。
  注意：目标文件当前工作树干净（Marvis 未提交面已不在），归属冲突解除。
