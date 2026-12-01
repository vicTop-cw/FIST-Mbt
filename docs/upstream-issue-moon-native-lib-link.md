# 上游 issue 草稿：moon 0.1.20261021+ 把带 `cc-link-flags` 的库包当可执行目标链接，全项目 native build 必崩

> 状态：草稿（BUG-527 / 4A）。提交到 moonbitlang/moon 前请按上游模板补环境信息（OS/工具链版本）。
> 本仓跟踪面：`memory/bugs.md` BUG-527；CI native 门（heap-gate + 观测臂）在此期间保护 native 臂。

## 环境

- moon 版本：0.1.20261021（0.1.20261016 同样复现；更早版本行为不同）
- 目标：`moon build --target native`（全项目）
- OS：Linux (WSL ubuntu-22.04) 与 Windows 均崩，形状一致

## 复现

同一棵 `git archive HEAD` 快照树：

```
moon build --target native            → rc=255
  Error: failed to make executable <pkg> (native): /usr/bin/cc -o …/src/core/core.exe …
  /usr/bin/ld: …/Scrt1.o: in function `_start': undefined reference to `main'
  Failed with 44 warnings, 0 errors.  /  Error: failed to run build for target Native
moon build --target native cmd/cli    → rc=0，产物正常
```

## 根因

项目里有大量**库包**（无 `pkgtype(kind:"executable")`）的 `moon.pkg` 带
`options(link: { native: { cc-link-flags: "-lsqlite3" } })`（本仓 16 份带 link 的 pkg 里 13 份是库包）。
新工具链把「带 native link 配置的库包」当作**可执行目标**去链接：生成 `core.exe` 时喂
`crt1.o`/`Scrt1.o` 的 `_start`，而库包没有 `main` ⇒ `undefined reference to main` 必崩。

旧行为（≤0.1.20260920 两代实测）：库包 link 配置只在被可执行目标消费时传递，全项目构建不把库包当目标 ⇒ 不崩。
**形状是既有的，新工具链把它变成了硬失败。**

## 期望行为

- 库包的 `link.native.cc-link-flags` 仅作为**链接参数传递**给最终可执行目标的链接命令，
  不应使库包自身成为链接目标。

## 影响

任何「库需要 native FFI（如 SQLite stub）」的合法工程在全项目 native build 下必崩；
逐包显式点名可执行目标可绕过（`moon build --target native cmd/cli` rc=0），但失去全项目构建能力。

## 本仓临时对策

CI 只构建显式可执行目标 + native 测试臂挂 heap-gate 观测；`cc-link-flags` 保留在库包
（摘掉会让 native 测试可执行文件链接 `sqlite3_*` 失败——`undefined reference to sqlite3_*`）。
