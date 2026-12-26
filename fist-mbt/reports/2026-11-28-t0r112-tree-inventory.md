# T0r112 全树体积分层清单 — E:/IDEProjects/AI

- **任务**：T0r112（namespace=autoplan，源单 P18），管家派发 2026-11-28，执行身份 workbuddy
- **性质**：纯只读盘点——零修改、零删除、零提交；唯一落盘为本报告（+ 超 500 行时的 CSV 明细）
- **排除口径**：`.git` / `node_modules` / `_build` / `target` / `__pycache__` / `.venv`（遍历不进入；`_build` 等另列参考行）
- **体积口径**：1MB = 1,048,576 字节；四档 `>100MB` / `10–100MB` / `1–10MB` / `<1MB`（按单文件计）
- **扫描方式**：Python 3.13.14 os.scandir；follow_symlinks=False，符号链接不计数；耗时 56.1s，跳过链接 10 个，异常 7 处
- **仓判定**：目录含 `.git`（目录或 worktree 指针文件）即为仓；仅识别一级子目录，共 **25 仓**；非仓顶层目录见附录

## 1. 一层：各仓总览（按体积降序）

| # | 仓 | 总体积（排除口径） | 文件数 | 占比 |
|---|---|---|---|---|
| 1 | Tnr | 8.99 GiB | 59367 | 38.7% |
| 2 | Pentad | 6.10 GiB | 12108 | 26.3% |
| 3 | lang-zone | 2.24 GiB | 13506 | 9.6% |
| 4 | vq | 2.10 GiB | 6400 | 9.1% |
| 5 | FIST-Mbt | 1.09 GiB | 29406 | 4.7% |
| 6 | vools | 1.04 GiB | 14987 | 4.5% |
| 7 | NPU-Tnr-test | 714.3 MB | 10221 | 3.0% |
| 8 | 兹 | 452.2 MB | 7162 | 1.9% |
| 9 | cann-samples | 133.2 MB | 1537 | 0.6% |
| 10 | Actus | 114.4 MB | 61233 | 0.5% |
| 11 | cann-ops-competitions | 112.5 MB | 8589 | 0.5% |
| 12 | mcpconftest | 35.3 MB | 4871 | 0.1% |
| 13 | Tnr_p0 | 24.4 MB | 968 | 0.1% |
| 14 | dsh-our-free-model | 24.1 MB | 622 | 0.1% |
| 15 | fistcode | 22.2 MB | 1117 | 0.1% |
| 16 | rx-mbt | 18.0 MB | 1165 | 0.1% |
| 17 | Nodea | 17.8 MB | 193 | 0.1% |
| 18 | sigma-lang | 12.8 MB | 1154 | 0.1% |
| 19 | fist-models | 10.0 MB | 186 | 0.0% |
| 20 | mcp-watcher | 5.9 MB | 326 | 0.0% |
| 21 | QRFlux | 4.7 MB | 220 | 0.0% |
| 22 | Claude-BugHunter | 4.5 MB | 369 | 0.0% |
| 23 | vsql-mbt | 4.1 MB | 995 | 0.0% |
| 24 | fist-evidence | 2.7 MB | 184 | 0.0% |
| 25 | ops-math | 410 KB | 52 | 0.0% |
| | **合计（25 仓）** | **23.24 GiB** | **236938** | 100% |

## 2. 二层：各仓一级子目录（按体积降序；参考行单列）

### 2.1 `Tnr`（合计 8.99 GiB / 59367 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| .worktrees | 5.72 GiB | 43502 |
| temp | 1.57 GiB | 2326 |
| cargo_tmp | 1.30 GiB | 1274 |
| cann_contest | 181.2 MB | 2694 |
| build | 85.8 MB | 34 |
| context | 33.5 MB | 1 |
| dist | 26.6 MB | 4 |
| .atomcode | 20.0 MB | 342 |
| (根文件) | 15.8 MB | 115 |
| DEMO | 9.3 MB | 134 |
| src | 8.3 MB | 133 |
| _probe | 5.8 MB | 874 |
| tql | 3.3 MB | 354 |
| .fist-mbt | 3.2 MB | 18 |
| fuzz | 3.1 MB | 5018 |
| tests | 2.6 MB | 308 |
| .agent_history | 2.2 MB | 6 |
| progress-reports | 2.2 MB | 439 |
| hello-usage | 1.6 MB | 6 |
| scripts | 1.5 MB | 430 |
| prompts | 1.1 MB | 454 |
| docs | 994 KB | 32 |
| SYNTAX | 987 KB | 57 |
| reports | 941 KB | 76 |
| memory | 915 KB | 7 |
| obsolete | 498 KB | 27 |
| crates | 433 KB | 18 |
| arch-plan | 344 KB | 27 |
| workbuddy | 321 KB | 50 |
| benches | 318 KB | 54 |
| corpus | 305 KB | 276 |
| .fist-perf | 267 KB | 43 |
| .workbuddy | 256 KB | 29 |
| examples | 208 KB | 36 |
| DEMO_backup_20260815-102303 | 182 KB | 16 |
| .fist | 143 KB | 2 |
| .fist-b3 | 142 KB | 7 |
| .fist-b2 | 134 KB | 7 |
| _acl_recovery | 111 KB | 5 |
| .codeartsdoer | 104 KB | 10 |
| patches | 102 KB | 4 |
| benchmarks | 78 KB | 4 |
| bench_py | 65 KB | 18 |
| plans | 60 KB | 5 |
| coding_memory | 52 KB | 1 |
| deliverables | 45 KB | 2 |
| README | 45 KB | 10 |
| .deploy-public | 29 KB | 1 |
| .trae | 29 KB | 1 |
| EIDEProjectsAITnr | 29 KB | 1 |
| artifacts | 20 KB | 10 |
| Gen_Prompts | 15 KB | 3 |
| mem | 15 KB | 19 |
| .codebuddy | 14 KB | 1 |
| bench | 13 KB | 13 |
| conv_8a469272c33c4d73b1040d9d7a6e3cc6 | 12 KB | 2 |
| .audit | 11 KB | 2 |
| contest | 10 KB | 7 |
| .cargo | 2 KB | 1 |
| .cluster | 1 KB | 1 |
| .github | 1 KB | 1 |
| registry | 1 KB | 6 |
| todo | 1 KB | 1 |
| .office-claw | 834 B | 1 |
| .pytest_cache | 542 B | 4 |
| prompt_attachment | 493 B | 1 |
| .freebuff | 37 B | 1 |
| .arts | 33 B | 1 |
| .screenshots | 0 B | 0 |

### 2.2 `Pentad`（合计 6.10 GiB / 12108 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| backup | 5.87 GiB | 37 |
| .codegraph | 122.1 MB | 3 |
| .fist-night | 87.5 MB | 10372 |
| reports | 12.8 MB | 803 |
| .cluster | 4.6 MB | 202 |
| (根文件) | 4.2 MB | 82 |
| crates | 1.8 MB | 98 |
| SYNTAX | 1.8 MB | 36 |
| .codeartsdoer | 1.0 MB | 65 |
| memory | 919 KB | 15 |
| Gen_Prompts | 704 KB | 122 |
| .fist-mbt | 592 KB | 6 |
| .fist-advance-20260926 | 193 KB | 3 |
| ARCH-PLAN | 184 KB | 23 |
| DEMO | 167 KB | 40 |
| workbuddy | 135 KB | 8 |
| .workbuddy | 86 KB | 12 |
| omega | 81 KB | 4 |
| corpus | 36 KB | 8 |
| scripts | 36 KB | 16 |
| bench | 32 KB | 105 |
| PROJECT-SPEC | 31 KB | 6 |
| ARCHIVE | 25 KB | 16 |
| fist-mbt | 17 KB | 4 |
| Obsolete | 10 KB | 1 |
| .codebuddy | 9 KB | 2 |
| .atomcode | 9 KB | 6 |
| versions | 6 KB | 2 |
| templates | 4 KB | 5 |
| tools | 3 KB | 1 |
| workspace | 3 KB | 2 |
| skills | 503 B | 1 |
| .freebuff | 37 B | 1 |
| .arts | 33 B | 1 |

### 2.3 `lang-zone`（合计 2.24 GiB / 13506 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| TEMP | 641.4 MB | 6286 |
| _probes | 562.6 MB | 1140 |
| CY | 380.2 MB | 916 |
| DEMO | 267.3 MB | 1371 |
| backup | 250.3 MB | 55 |
| FIND_BUG | 133.9 MB | 267 |
| .fist-night | 13.1 MB | 260 |
| plugin | 11.6 MB | 789 |
| div-tools | 10.2 MB | 196 |
| src | 5.0 MB | 180 |
| docs | 3.8 MB | 37 |
| (根文件) | 1.9 MB | 87 |
| .fist-loop-20260927 | 1.1 MB | 834 |
| tests | 1.0 MB | 89 |
| .fist-mbt | 922 KB | 10 |
| .fist-explore-cron | 838 KB | 78 |
| memory | 818 KB | 25 |
| SYNTAX | 591 KB | 43 |
| .fist-wf-20260926 | 458 KB | 159 |
| .atomcode | 339 KB | 8 |
| .codeartsdoer | 301 KB | 28 |
| .fist-loop-20260928 | 296 KB | 5 |
| bootstrap | 290 KB | 46 |
| .fist-perf-20261008 | 283 KB | 125 |
| lz_builtins | 281 KB | 30 |
| workbuddy | 260 KB | 38 |
| Reports | 205 KB | 18 |
| IR | 188 KB | 11 |
| Gen_Prompts | 171 KB | 43 |
| .fist-hunt-20260926 | 151 KB | 73 |
| .workbuddy | 129 KB | 21 |
| templates | 114 KB | 11 |
| .codebuddy | 61 KB | 8 |
| std | 59 KB | 52 |
| lz-infer | 55 KB | 10 |
| progress-reports | 45 KB | 5 |
| PROBE | 42 KB | 45 |
| scripts | 27 KB | 13 |
| LZSTD | 26 KB | 7 |
| ERROR_BUG | 25 KB | 26 |
| benchmark | 23 KB | 12 |
| BENCH | 22 KB | 7 |
| PROJECT-SPEC | 17 KB | 6 |
| .hermes | 16 KB | 1 |
| lz_source | 15 KB | 1 |
| RUST | 14 KB | 22 |
| .trae-html-share-packages | 13 KB | 1 |
| history-work | 11 KB | 3 |
| .resultverify | 7 KB | 1 |
| fixed | 6 KB | 2 |
| .arts | 5 KB | 2 |
| .trae | 5 KB | 1 |
| .github | 1 KB | 1 |
| .freebuff | 37 B | 1 |
| .probe | 0 B | 0 |
| .screenshots | 0 B | 0 |
| fist-mbt | 0 B | 0 |
| josn_parse | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| target | 3.89 GiB | 10702 |

### 2.4 `vq`（合计 2.10 GiB / 6400 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| data | 963.3 MB | 13 |
| sparksql-exe | 386.2 MB | 2424 |
| apps | 274.9 MB | 1159 |
| zed-portable | 259.7 MB | 14 |
| (根文件) | 128.8 MB | 58 |
| crates | 32.9 MB | 67 |
| backup | 27.1 MB | 14 |
| temp | 21.3 MB | 317 |
| .git.heal_bak | 14.9 MB | 104 |
| docs | 13.1 MB | 1374 |
| legacy | 12.3 MB | 262 |
| .git.corrupt_bak | 10.7 MB | 34 |
| metastore_db | 3.9 MB | 170 |
| .fist-loop | 1.6 MB | 94 |
| Gen_Prompts | 1.1 MB | 74 |
| Auto_Code | 447 KB | 38 |
| .fist-mbt | 404 KB | 7 |
| deliverables | 301 KB | 35 |
| scripts | 277 KB | 42 |
| .workbuddy | 221 KB | 19 |
| .codeartsdoer | 165 KB | 8 |
| workbuddy | 154 KB | 17 |
| tools | 124 KB | 6 |
| skills | 97 KB | 32 |
| memory | 80 KB | 1 |
| .pytest_cache | 45 KB | 4 |
| spec | 37 KB | 4 |
| templates | 29 KB | 5 |
| .cargo | 590 B | 1 |
| test-results | 45 B | 1 |
| .atomcode | 19 B | 2 |
| .screenshots | 0 B | 0 |
| packages | 0 B | 0 |
| spark-warehouse | 0 B | 0 |
| _meta | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| target | 15.71 GiB | 27070 |

### 2.5 `FIST-Mbt`（合计 1.09 GiB / 29406 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| .Fist-Mbt | 425.9 MB | 2873 |
| temp | 281.1 MB | 3867 |
| .qoder | 178.6 MB | 17008 |
| _release | 54.2 MB | 13 |
| (根文件) | 40.2 MB | 42 |
| .atomcode | 25.6 MB | 334 |
| .mooncakes | 23.4 MB | 2221 |
| _archive | 19.3 MB | 208 |
| Nodea | 17.8 MB | 193 |
| services | 17.2 MB | 7 |
| reports | 9.0 MB | 1346 |
| scripts | 7.0 MB | 250 |
| dist | 6.3 MB | 2 |
| src | 4.7 MB | 483 |
| memory | 3.6 MB | 78 |
| docs | 1.1 MB | 130 |
| %SystemDrive% | 966 KB | 4 |
| .agents | 851 KB | 37 |
| vendor | 801 KB | 19 |
| fist-mbt | 288 KB | 58 |
| plugins | 196 KB | 76 |
| .codeartsdoer | 149 KB | 9 |
| templates | 134 KB | 13 |
| .fist | 132 KB | 1 |
| cmd | 112 KB | 21 |
| .github | 106 KB | 9 |
| .trae | 80 KB | 8 |
| atgc-old | 77 KB | 11 |
| web | 43 KB | 4 |
| tmp_r2draft | 37 KB | 8 |
| patches | 36 KB | 3 |
| .opencode | 32 KB | 5 |
| .workbuddy | 27 KB | 4 |
| website | 26 KB | 3 |
| agents | 18 KB | 12 |
| atgc | 17 KB | 7 |
| _fist_meta_prompts | 17 KB | 1 |
| .githooks | 13 KB | 3 |
| .freebuff-services | 12 KB | 7 |
| packaging | 11 KB | 6 |
| tests | 10 KB | 7 |
| .trae-html-share-packages | 7 KB | 1 |
| .dsh | 5 KB | 6 |
| assets | 1 KB | 2 |
| _proj_lang-zone | 955 B | 1 |
| .office-claw | 839 B | 1 |
| .commissar | 392 B | 1 |
| omega | 253 B | 2 |
| .freebuff | 37 B | 1 |
| backup | 0 B | 0 |
| backups | 0 B | 0 |
| logs | 0 B | 0 |
| origin | 0 B | 0 |
| _scratch | 0 B | 0 |
| _scratch-rounds | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 550.3 MB | 4417 |
| _build/native | 283.3 MB | 1736 |
| _build/js | 241.4 MB | 2172 |
| _build/publish | 20.3 MB | 1 |
| _build/wasm-gc | 4.8 MB | 503 |
| _build/wasm | 59 KB | 1 |
| target | 9 KB | 4 |

### 2.6 `vools`（合计 1.04 GiB / 14987 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| .venv36 | 456.7 MB | 5004 |
| bridges | 355.1 MB | 3800 |
| dll32 | 145.6 MB | 1845 |
| xl | 20.8 MB | 62 |
| actus | 19.3 MB | 1479 |
| fist-mbt | 11.5 MB | 344 |
| vools | 7.4 MB | 283 |
| build | 7.2 MB | 249 |
| (根文件) | 5.4 MB | 33 |
| pyk | 4.9 MB | 232 |
| .fist-va | 4.8 MB | 6 |
| metastore_db | 3.9 MB | 176 |
| .AI | 3.5 MB | 149 |
| .fist-mbt | 3.1 MB | 41 |
| backup | 2.5 MB | 6 |
| dist | 2.5 MB | 1 |
| tests | 2.5 MB | 573 |
| rx | 2.0 MB | 101 |
| rhop | 1.9 MB | 192 |
| temp | 1.6 MB | 67 |
| .pytest_cache | 1.5 MB | 6 |
| .fist | 1.3 MB | 3 |
| output | 1.2 MB | 15 |
| memory | 838 KB | 10 |
| _meta | 626 KB | 10 |
| docs | 397 KB | 53 |
| analysis | 315 KB | 20 |
| .atomcode | 193 KB | 11 |
| archive | 181 KB | 19 |
| .ruff_cache | 102 KB | 32 |
| dev_tools | 86 KB | 21 |
| changelog | 81 KB | 31 |
| dev-tools | 77 KB | 12 |
| %TEMP% | 67 KB | 1 |
| vools-clip | 52 KB | 29 |
| vools.egg-info | 50 KB | 6 |
| benchmark | 46 KB | 10 |
| .workbuddy | 46 KB | 7 |
| .trae | 43 KB | 1 |
| autopypi | 39 KB | 10 |
| examples | 35 KB | 5 |
| .github | 24 KB | 4 |
| tests_concurrent | 22 KB | 1 |
| scripts | 12 KB | 5 |
| reports | 9 KB | 2 |
| .idea | 8 KB | 8 |
| actions | 8 KB | 1 |
| Find_BUG | 707 B | 1 |
| spark-warehouse | 591 B | 4 |
| .mdbuild | 504 B | 1 |
| .vscode | 223 B | 1 |
| __persist__ | 114 B | 3 |
| .freebuff | 37 B | 1 |
| .tools | 0 B | 0 |

### 2.7 `NPU-Tnr-test`（合计 714.3 MB / 10221 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| inbox | 707.0 MB | 7663 |
| outbox | 5.6 MB | 2178 |
| tnr_snapshot | 1.5 MB | 359 |
| (根文件) | 140 KB | 14 |
| scripts | 16 KB | 6 |
| docs | 8 KB | 1 |

### 2.8 `兹`（合计 452.2 MB / 7162 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| backup | 236.7 MB | 417 |
| zhi | 170.6 MB | 3889 |
| temp | 11.0 MB | 1313 |
| .agent_history | 8.6 MB | 1 |
| (根文件) | 5.7 MB | 97 |
| .bench-perf | 5.7 MB | 66 |
| out | 2.7 MB | 556 |
| .fist-v152 | 1.3 MB | 14 |
| docs | 1.2 MB | 86 |
| %SystemDrive% | 967 KB | 4 |
| .fist-v149 | 953 KB | 9 |
| .fist-v151 | 923 KB | 8 |
| memory | 799 KB | 13 |
| .fist-v155 | 679 KB | 31 |
| .fist-v154b | 565 KB | 32 |
| .fist-v153 | 542 KB | 21 |
| .fist-v154 | 405 KB | 26 |
| .fist-v027 | 367 KB | 8 |
| .atomcode | 336 KB | 7 |
| DEMO | 226 KB | 277 |
| .fist-v029 | 179 KB | 5 |
| .pytest_cache | 171 KB | 5 |
| .fist-v144 | 158 KB | 17 |
| .fist-v150 | 150 KB | 8 |
| SYNTAX | 129 KB | 25 |
| obsolete | 126 KB | 10 |
| .workbuddy | 120 KB | 7 |
| Gen_Prompts | 120 KB | 23 |
| Reports | 101 KB | 21 |
| .fist-v028 | 88 KB | 6 |
| ARCH-PLAN | 79 KB | 8 |
| .fist | 69 KB | 16 |
| .fist-v019 | 68 KB | 9 |
| .fist-v020 | 67 KB | 8 |
| .fist-v021 | 67 KB | 17 |
| .fist-v025 | 56 KB | 5 |
| .fist-v024 | 56 KB | 4 |
| coding_memory | 52 KB | 1 |
| ARCHIVE | 52 KB | 7 |
| .fist-v022 | 47 KB | 3 |
| PLAN | 24 KB | 3 |
| STD | 24 KB | 13 |
| .fist-allmodes | 24 KB | 5 |
| .fist-bugfix-r84 | 18 KB | 8 |
| .fist-bugfix-r120 | 15 KB | 9 |
| scripts | 13 KB | 8 |
| .fist-bugfix-r123 | 10 KB | 3 |
| .fist-bugfix-r122 | 10 KB | 5 |
| vscode-extension | 8 KB | 5 |
| .fist-bugfix-r121 | 7 KB | 2 |
| 子目录 | 5 KB | 4 |
| WENYAN | 4 KB | 6 |
| .codebuddy | 3 KB | 1 |
| .fist-bugfix-r124 | 3 KB | 3 |
| bin | 3 KB | 4 |
| todo | 1 KB | 1 |
| .office-claw | 834 B | 1 |
| prompt_attachment | 493 B | 1 |
| ADVISE | 0 B | 0 |
| ISSUES | 0 B | 0 |
| NVIDIA Corporation | 0 B | 0 |
| workbuddy | 0 B | 0 |

### 2.9 `cann-samples`（合计 133.2 MB / 1537 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| Samples | 133.0 MB | 1491 |
| (根文件) | 119 KB | 14 |
| scripts | 33 KB | 4 |
| cmake | 21 KB | 7 |
| .gitcode | 18 KB | 9 |
| .ci | 13 KB | 6 |
| tests | 11 KB | 4 |
| .agents | 8 KB | 1 |
| docs | 7 KB | 1 |
| third_party | 0 B | 0 |

### 2.10 `Actus`（合计 114.4 MB / 61233 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| _meta | 85.7 MB | 25488 |
| artifacts | 7.7 MB | 14993 |
| .merge-vools | 5.6 MB | 19905 |
| Find_BUG | 4.8 MB | 217 |
| backup | 4.3 MB | 20 |
| actions | 1.8 MB | 171 |
| tests | 1.6 MB | 181 |
| (根文件) | 921 KB | 26 |
| docs | 579 KB | 48 |
| engine | 468 KB | 86 |
| memory | 319 KB | 8 |
| .fist-mbt | 312 KB | 2 |
| templates | 106 KB | 52 |
| contracts | 43 KB | 4 |
| plans | 40 KB | 4 |
| scripts | 21 KB | 3 |
| reports | 16 KB | 9 |
| desktop | 13 KB | 4 |
| .actus | 7 KB | 2 |
| .workbuddy | 6 KB | 2 |
| .gitcode | 5 KB | 1 |
| .github | 3 KB | 1 |
| .e2e | 3 KB | 1 |
| .atomcode | 300 B | 3 |
| _tmp_u1_check | 63 B | 1 |
| .freebuff | 37 B | 1 |
| .pytest_cache | 0 B | 0 |

### 2.11 `cann-ops-competitions`（合计 112.5 MB / 8589 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| 03_university | 66.8 MB | 5399 |
| 04_tasks | 39.7 MB | 1994 |
| 01_official | 5.9 MB | 1178 |
| submit_code | 57 KB | 2 |
| (根文件) | 48 KB | 8 |
| tasklist | 33 KB | 2 |
| .gitcode | 5 KB | 2 |
| 05_honor | 4 KB | 3 |
| 02_enterprise | 2 KB | 1 |

### 2.12 `mcpconftest`（合计 35.3 MB / 4871 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| temp | 18.5 MB | 2913 |
| .mooncakes | 10.9 MB | 1732 |
| backup | 3.7 MB | 2 |
| (根文件) | 984 KB | 22 |
| _release | 425 KB | 3 |
| src | 311 KB | 26 |
| docs | 148 KB | 15 |
| private | 123 KB | 3 |
| scripts | 78 KB | 14 |
| specs | 53 KB | 57 |
| mcpconftest-report | 28 KB | 3 |
| output | 28 KB | 3 |
| cmd | 24 KB | 8 |
| corpus | 20 KB | 56 |
| tests | 10 KB | 3 |
| laws | 10 KB | 1 |
| mcpconftest-demo-report | 10 KB | 3 |
| .github | 4 KB | 2 |
| memory | 2 KB | 4 |
| .gitcode | 2 KB | 1 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 121.1 MB | 1125 |
| _build/native | 81.9 MB | 619 |
| _build/js | 38.7 MB | 501 |
| _build/publish | 232 KB | 1 |

### 2.13 `Tnr_p0`（合计 24.4 MB / 968 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| DEMO | 9.3 MB | 70 |
| src | 5.1 MB | 91 |
| (根文件) | 5.0 MB | 23 |
| SYNTAX | 860 KB | 52 |
| tests | 551 KB | 64 |
| obsolete | 495 KB | 27 |
| docs | 454 KB | 27 |
| tql | 421 KB | 128 |
| crates | 416 KB | 17 |
| arch-plan | 287 KB | 22 |
| corpus | 249 KB | 205 |
| workbuddy | 241 KB | 43 |
| progress-reports | 222 KB | 37 |
| build | 167 KB | 5 |
| examples | 156 KB | 34 |
| scripts | 125 KB | 22 |
| reports | 88 KB | 4 |
| benchmarks | 78 KB | 4 |
| benches | 65 KB | 14 |
| plans | 60 KB | 5 |
| deliverables | 49 KB | 2 |
| README | 45 KB | 10 |
| fuzz | 26 KB | 15 |
| artifacts | 20 KB | 10 |
| mem | 14 KB | 17 |
| .codebuddy | 13 KB | 1 |
| bench | 13 KB | 13 |
| patches | 3 KB | 1 |
| .github | 1 KB | 1 |
| .cargo | 1 KB | 1 |
| hello-usage | 404 B | 3 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| target | 5.59 GiB | 12089 |

### 2.14 `dsh-our-free-model`（合计 24.1 MB / 622 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| packages | 7.9 MB | 91 |
| vendor | 6.6 MB | 167 |
| docs | 6.0 MB | 130 |
| scripts | 1.6 MB | 132 |
| src | 883 KB | 66 |
| (根文件) | 838 KB | 14 |
| worker | 117 KB | 8 |
| feed | 53 KB | 2 |
| .trae-html-share-packages | 46 KB | 1 |
| catalog | 16 KB | 3 |
| .github | 14 KB | 4 |
| adapter | 3 KB | 2 |
| locale | 556 B | 2 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| node_modules | 31 KB | 12 |

### 2.15 `fistcode`（合计 22.2 MB / 1117 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| crates | 14.4 MB | 541 |
| site | 2.7 MB | 57 |
| docs | 1.9 MB | 146 |
| extensions | 1.7 MB | 196 |
| webui | 1.1 MB | 89 |
| (根文件) | 222 KB | 12 |
| scripts | 124 KB | 19 |
| evals | 58 KB | 30 |
| docker | 17 KB | 7 |
| .github | 16 KB | 2 |
| packages | 14 KB | 5 |
| .superpowers | 5 KB | 1 |
| .atomcode | 4 KB | 6 |
| examples | 4 KB | 4 |
| .cargo | 588 B | 2 |

### 2.16 `rx-mbt`（合计 18.0 MB / 1165 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| sqlite | 4.1 MB | 11 |
| fist-mbt | 2.8 MB | 150 |
| .atomcode | 2.7 MB | 33 |
| .fist-mbt | 2.5 MB | 18 |
| .mooncakes | 2.0 MB | 525 |
| test-suit | 857 KB | 118 |
| registry-import-test | 647 KB | 74 |
| rhop | 526 KB | 37 |
| .codeartsdoer | 501 KB | 77 |
| rx | 362 KB | 23 |
| (根文件) | 224 KB | 10 |
| rhop_task | 215 KB | 11 |
| scripts | 194 KB | 13 |
| temp | 154 KB | 3 |
| docs | 127 KB | 5 |
| monitor | 59 KB | 11 |
| memory | 24 KB | 1 |
| tests | 16 KB | 16 |
| cmd | 12 KB | 9 |
| demo | 4 KB | 5 |
| .github | 2 KB | 2 |
| probe_sqlite_run | 2 KB | 4 |
| .vscode | 543 B | 1 |
| src | 515 B | 1 |
| .githooks | 473 B | 2 |
| rhop_native_test | 308 B | 3 |
| .arts | 33 B | 1 |
| .repos | 0 B | 0 |
| backup | 0 B | 0 |
| competition | 0 B | 0 |
| rhop_list_test | 0 B | 1 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 228.6 MB | 2756 |
| _build/native | 87.7 MB | 836 |
| _build/wasm | 72.1 MB | 1223 |
| _build/js | 66.0 MB | 692 |
| _build/publish | 2.6 MB | 1 |

### 2.17 `Nodea`（合计 17.8 MB / 193 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| (根文件) | 15.9 MB | 39 |
| src | 645 KB | 28 |
| SYNTAX | 455 KB | 42 |
| .fist-mbt | 196 KB | 3 |
| _archive | 164 KB | 17 |
| .aider.tags.cache.v4 | 152 KB | 1 |
| tests | 131 KB | 12 |
| .codeartsdoer | 69 KB | 8 |
| .atomcode | 68 KB | 10 |
| DEMO | 23 KB | 26 |
| fist-mbt | 18 KB | 2 |
| .fist-explore-cron | 14 KB | 1 |
| scripts | 2 KB | 2 |
| .workbuddy | 2 KB | 1 |
| .freebuff | 37 B | 1 |
| examples | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| target | 993.6 MB | 5224 |

### 2.18 `sigma-lang`（合计 12.8 MB / 1154 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| (根文件) | 8.2 MB | 28 |
| impl | 1.0 MB | 63 |
| _archive | 1007 KB | 234 |
| .mooncakes | 964 KB | 213 |
| tools | 567 KB | 421 |
| spec | 304 KB | 23 |
| docs | 122 KB | 17 |
| dist | 102 KB | 2 |
| corpus | 94 KB | 57 |
| tests | 90 KB | 12 |
| web | 62 KB | 1 |
| archive | 50 KB | 3 |
| evolution | 46 KB | 6 |
| backup | 42 KB | 11 |
| build | 41 KB | 1 |
| test_proj | 17 KB | 14 |
| .codebuddy | 15 KB | 1 |
| history | 15 KB | 12 |
| .github | 14 KB | 4 |
| examples | 13 KB | 4 |
| logs | 12 KB | 12 |
| bench | 8 KB | 2 |
| std | 8 KB | 3 |
| .atomcode | 3 KB | 3 |
| memory | 2 KB | 1 |
| .githooks | 473 B | 2 |
| cmd | 458 B | 3 |
| .freebuff | 37 B | 1 |
| _avatar_test | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 5.1 MB | 150 |
| _build/wasm | 4.8 MB | 113 |
| _build/wasm-gc | 192 KB | 33 |

### 2.19 `fist-models`（合计 10.0 MB / 186 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| agents | 5.2 MB | 34 |
| data | 3.9 MB | 21 |
| par_gateway | 205 KB | 13 |
| .fist-mbt | 156 KB | 38 |
| tests | 150 KB | 14 |
| .atomcode | 96 KB | 12 |
| providers | 88 KB | 12 |
| reports | 73 KB | 9 |
| (根文件) | 65 KB | 8 |
| fist-mbt | 62 KB | 11 |
| logs | 23 KB | 2 |
| templates | 10 KB | 1 |
| .pytest_cache | 10 KB | 5 |
| tokensaver | 7 KB | 1 |
| par | 4 KB | 3 |
| .codeartsdoer | 183 B | 1 |
| .freebuff | 37 B | 1 |

### 2.20 `mcp-watcher`（合计 5.9 MB / 326 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| sqlite | 4.2 MB | 18 |
| .fist-mbt | 393 KB | 67 |
| .atomcode | 199 KB | 31 |
| temp | 197 KB | 34 |
| workbuddy | 168 KB | 16 |
| action | 151 KB | 29 |
| config | 87 KB | 5 |
| scheduler | 78 KB | 8 |
| .codeartsdoer | 78 KB | 11 |
| index | 64 KB | 16 |
| (根文件) | 63 KB | 11 |
| fist-mbt | 56 KB | 12 |
| cmd | 56 KB | 6 |
| output | 41 KB | 2 |
| watch | 36 KB | 8 |
| .workbuddy | 28 KB | 4 |
| tests | 28 KB | 20 |
| util | 17 KB | 7 |
| rule | 17 KB | 7 |
| scripts | 16 KB | 5 |
| cron | 12 KB | 4 |
| competition | 5 KB | 1 |
| ext | 2 KB | 3 |
| .arts | 33 B | 1 |

### 2.21 `QRFlux`（合计 4.7 MB / 220 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| (根文件) | 3.5 MB | 42 |
| src | 899 KB | 113 |
| memory | 86 KB | 6 |
| scripts | 77 KB | 9 |
| .codeartsdoer | 69 KB | 8 |
| reports | 67 KB | 17 |
| cmd | 49 KB | 7 |
| web | 34 KB | 5 |
| competition | 11 KB | 1 |
| .atomcode | 11 KB | 7 |
| docs | 8 KB | 2 |
| .github | 2 KB | 1 |
| .githooks | 473 B | 2 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 87.2 MB | 609 |
| _build/native | 52.1 MB | 253 |
| _build/js | 30.0 MB | 192 |
| _build/wasm-gc | 3.7 MB | 142 |
| _build/wasm | 1.2 MB | 18 |

### 2.22 `Claude-BugHunter`（合计 4.5 MB / 369 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| skills | 1.9 MB | 106 |
| docs | 920 KB | 83 |
| assets | 828 KB | 14 |
| engine | 222 KB | 43 |
| cbh | 142 KB | 4 |
| scripts | 137 KB | 18 |
| (根文件) | 128 KB | 13 |
| tests | 83 KB | 26 |
| eval | 68 KB | 16 |
| commands | 59 KB | 15 |
| research | 44 KB | 10 |
| mcp | 25 KB | 2 |
| .github | 24 KB | 16 |
| .claude-plugin | 3 KB | 2 |
| .githooks | 507 B | 1 |

### 2.23 `vsql-mbt`（合计 4.1 MB / 995 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| .mooncakes | 3.3 MB | 798 |
| .atomcode | 365 KB | 3 |
| tests | 99 KB | 130 |
| .fist-mbt | 67 KB | 8 |
| out | 49 KB | 2 |
| analyze | 39 KB | 10 |
| (根文件) | 31 KB | 9 |
| core | 28 KB | 8 |
| reports | 22 KB | 2 |
| adapters | 21 KB | 6 |
| emit | 18 KB | 7 |
| dialect | 11 KB | 7 |
| .github | 916 B | 1 |
| examples | 571 B | 2 |
| .githooks | 473 B | 2 |
| docs | 0 B | 0 |

参考行（已排除出上表主统计）：

| 参考目录 | 体积 | 文件数 |
|---|---|---|
| _build | 103.8 MB | 1873 |
| _build/js | 41.1 MB | 920 |
| _build/wasm | 32.1 MB | 495 |
| _build/native | 30.3 MB | 420 |
| _build/wasm-gc | 102 KB | 34 |

### 2.24 `fist-evidence`（合计 2.7 MB / 184 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| backup | 1.6 MB | 11 |
| sandboxes | 750 KB | 111 |
| 实验 | 225 KB | 40 |
| (根文件) | 77 KB | 7 |
| stories | 44 KB | 10 |
| tools | 12 KB | 4 |
| cases | 5 KB | 1 |

### 2.25 `ops-math`（合计 410 KB / 52 文件）

| 一级子目录 | 体积 | 文件数 |
|---|---|---|
| math | 218 KB | 33 |
| (根文件) | 192 KB | 19 |

## 3. 三层：各仓 TOP20 大文件（仓内路径，按体积降序）

### 3.1 `Tnr`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmfa0hwge-11temv7-7eyxw5ipi6i0nbbkslslkmfjx/dep-graph.bin | 159.3 MB |
| 2 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmg4bn6mx-19xr1zu-eb7mxymh8l91tcavxi26xpbep/dep-graph.bin | 158.7 MB |
| 3 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmfa0hwge-11temv7-7eyxw5ipi6i0nbbkslslkmfjx/query-cache.bin | 126.6 MB |
| 4 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmg4bn6mx-19xr1zu-eb7mxymh8l91tcavxi26xpbep/query-cache.bin | 126.5 MB |
| 5 | cargo_tmp/tg2/debug/deps/tnr-000858c7aca89807.pdb | 94.3 MB |
| 6 | build/errors.jsonl | 54.3 MB |
| 7 | .worktrees/union-verify/temp/rlibtest/libtnr_copy.rlib | 35.4 MB |
| 8 | temp/aot_backup_0023/libtnr.rlib | 35.1 MB |
| 9 | context/officeclaw_4f8ec83597ac90b853b6cb06_context/offload/MessageSummaryOffloader_02be6ea88422495cba217781bab86864.json | 33.5 MB |
| 10 | cargo_tmp/tg2/debug/deps/tnr-000858c7aca89807.exe | 25.8 MB |
| 11 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmg4bn6mx-19xr1zu-eb7mxymh8l91tcavxi26xpbep/efriuzbbhcgxehopfqd7wx8s6.o | 24.8 MB |
| 12 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmfa0hwge-11temv7-7eyxw5ipi6i0nbbkslslkmfjx/efriuzbbhcgxehopfqd7wx8s6.o | 24.8 MB |
| 13 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmg4bn6mx-19xr1zu-eb7mxymh8l91tcavxi26xpbep/2bighfij7sjlyhk64o2qssmax.o | 17.4 MB |
| 14 | cargo_tmp/tg2/debug/incremental/tnr-0dnp8mg2vmveu/s-hnmfa0hwge-11temv7-7eyxw5ipi6i0nbbkslslkmfjx/2bighfij7sjlyhk64o2qssmax.o | 17.4 MB |
| 15 | cann_contest/problems/bns_perf16m/input/case0/x.bin | 16.0 MB |
| 16 | cann_contest/problems/bns_perf16m/output/golden_case0/golden_y.bin | 16.0 MB |
| 17 | cann_contest/problems/gns_perf16m/output/golden_case0/golden_y.bin | 16.0 MB |
| 18 | cann_contest/problems/gn_vstats/input/case0/x.bin | 16.0 MB |
| 19 | cann_contest/problems/gn_vstats/output/golden_case0/golden_y.bin | 16.0 MB |
| 20 | cann_contest/problems/gns_perf16m/input/case0/x.bin | 16.0 MB |

### 3.2 `Pentad`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/Pentad__fist-night.zip | 4.60 GiB |
| 2 | backup/fist-night_archive.zip | 1.20 GiB |
| 3 | .codegraph/codegraph.db | 122.1 MB |
| 4 | backup/fist-night.zip | 30.3 MB |
| 5 | backup/Pentad__.codegraph.zip | 28.2 MB |
| 6 | .fist-night/p5c_big.exe | 17.0 MB |
| 7 | fist-mbt.db | 3.7 MB |
| 8 | backup/.fist-night.zip | 2.8 MB |
| 9 | backup/_fist-night__r18_before_tree_.fist-night.zip | 2.8 MB |
| 10 | backup/_fist-night__r17adv_base_tree_.fist-night.zip | 2.1 MB |
| 11 | .fist-night/pentad-night-20261023.db-wal | 1.9 MB |
| 12 | backup/_fist-night__lockswap_r14polish_.fist-night.zip | 1.1 MB |
| 13 | .fist-night/log_r8_fmtdebt.txt | 997 KB |
| 14 | .codeartsdoer/.codebase/file-index.db | 768 KB |
| 15 | backup/Pentad__.cluster.zip | 760 KB |
| 16 | memory/bugs.md | 684 KB |
| 17 | .fist-night/_closeout_backup_20261021/bugs.md.crlf.bak | 631 KB |
| 18 | .fist-night/_r19_gap_r3repo.txt | 583 KB |
| 19 | .fist-night/_r19_gap_r2repo.txt | 579 KB |
| 20 | .fist-night/_eval_probed.rs | 513 KB |

### 3.3 `lang-zone`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/lang-zone__.codegraph.zip | 156.6 MB |
| 2 | backup/.fist-loop-20260927.zip | 21.7 MB |
| 3 | backup/.fist-wf-20260926.zip | 10.7 MB |
| 4 | backup/.fist-perf-20261008.zip | 10.6 MB |
| 5 | backup/lang-zone__fist-wf-20260926.zip | 9.5 MB |
| 6 | backup/_fist-wf-20260926.zip | 9.5 MB |
| 7 | backup/fist-wf-20260926.zip | 9.5 MB |
| 8 | backup/_fist-perf-20261008.zip | 9.4 MB |
| 9 | backup/fist-perf-20261008.zip | 9.3 MB |
| 10 | plugin/lz-zed/grammar/src/parser.c | 6.5 MB |
| 11 | DEMO/lz_std/string.pdb | 3.2 MB |
| 12 | TEMP/cy-round/demo/lz_std/string.pdb | 3.2 MB |
| 13 | TEMP/cy-round/demo/lz_std/list.pdb | 3.2 MB |
| 14 | DEMO/lz_std/list.pdb | 3.2 MB |
| 15 | DEMO/lz_std/math.pdb | 3.2 MB |
| 16 | TEMP/cy-round/demo/lz_std/math.pdb | 3.2 MB |
| 17 | div-tools/probes/p4b_unicode.pdb | 3.2 MB |
| 18 | div-tools/probes/p25_long_or.pdb | 3.2 MB |
| 19 | _probes/esc_chars.pdb | 3.2 MB |
| 20 | FIND_BUG/lib_json/debug/json.pdb | 3.1 MB |

### 3.4 `vq`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | data/vq.db | 321.3 MB |
| 2 | data/vq.db.bak-20261113 | 254.7 MB |
| 3 | data/vq.db.bak-24dot1-20261113-205244 | 254.7 MB |
| 4 | zed-portable/Zed.exe | 248.0 MB |
| 5 | apps/api/data/chroma_db/chroma.sqlite3 | 186.5 MB |
| 6 | data/snapshots/vq-20261106_122042.db | 128.5 MB |
| 7 | sparksql-exe/docker/ctx/jdk8.tar.gz | 98.3 MB |
| 8 | zed-portable.zip | 88.9 MB |
| 9 | sparksql-exe/python/p0_clip.log | 81.3 MB |
| 10 | sparksql-exe.zip | 39.2 MB |
| 11 | sparksql-exe/runtime/python311/Lib/site-packages/numpy/.libs/libopenblas.FB5AE2TYXYH2IJRDKGDGQ3XBKLKTF43H.gfortran-win_amd64.dll | 34.0 MB |
| 12 | sparksql-exe/python/_run/p0_clip.out.log | 23.2 MB |
| 13 | crates/vq-pyo3/vq_pyo3/vq_pyo3.cp313-win_amd64.pyd | 22.4 MB |
| 14 | apps/api/data/chroma_db/266089bb-8d8a-4790-b84a-6c7285419798/data_level0.bin | 19.2 MB |
| 15 | backup/vq__.git.heal_bak.zip | 14.9 MB |
| 16 | sparksql-exe/pkgs311/numpy-1.23.2-cp311-cp311-win_amd64.whl | 14.0 MB |
| 17 | backup/vq__.git.corrupt_bak.zip | 10.7 MB |
| 18 | .git.corrupt_bak/objects/pack/pack-57c8900294cd95c80dc2ae5ef5f4a782faa912ac.pack | 10.6 MB |
| 19 | .git.heal_bak/objects/e2/6f3ee8ba8379a4c23bf778d0fff01fa3a954a0 | 10.6 MB |
| 20 | sparksql-exe/archive/debug/_dl/py/python-3.13.14-embed-amd64.zip | 10.5 MB |

### 3.5 `FIST-Mbt`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | .Fist-Mbt/data/webai-chrome-profile/optimization_guide_model_store/43/63922A0C010C80A5/C28AE5E929177EAF/model.tflite | 35.1 MB |
| 2 | .Fist-Mbt/data/webai-chrome-profile/component_crx_cache/da8f8e65aab6802421f5bfc3140a74e45e21d8c39b302ac03edba1a511b7649f | 23.2 MB |
| 3 | .Fist-Mbt/data/webai-chrome-profile/WasmTtsEngine/20261110.1/bindings_main.wasm | 22.8 MB |
| 4 | .Fist-Mbt/data/webai-chrome-profile/component_crx_cache/1090c5d6881985c042370d506e15f1db1d0a88bfb7e9602a9202fac421098eb3 | 21.9 MB |
| 5 | .Fist-Mbt/data/webai-chrome-profile/WidevineCdm/4.10.3112.0/_platform_specific/win_x64/widevinecdm.dll | 21.9 MB |
| 6 | _release/native/fist-mbt | 20.2 MB |
| 7 | _release/native/fist-mbt.exe | 20.0 MB |
| 8 | fist-mbt.db | 19.6 MB |
| 9 | .Fist-Mbt/data/fist-mbt.db | 17.0 MB |
| 10 | server.log | 16.1 MB |
| 11 | .Fist-Mbt/db/fist-mbt.db | 13.7 MB |
| 12 | .Fist-Mbt/tmp/backups/db-before-dist-rebuild-20261016/fist-mbt.db | 10.7 MB |
| 13 | .Fist-Mbt/data/webai-chrome-profile/CertificateRevocation/10922/crl-set | 9.1 MB |
| 14 | .Fist-Mbt/data/webai-chrome-profile/component_crx_cache/168cb1c2dd82ef9601502b9cb3b31d333b8736eef8cb76caf72a9fa432681722 | 9.1 MB |
| 15 | .Fist-Mbt/data/webai-chrome-profile/CertificateRevocation/10925/crl-set | 9.1 MB |
| 16 | .Fist-Mbt/data/webai-chrome-profile/CertificateRevocation/10924/crl-set | 9.1 MB |
| 17 | services/fist-web-agent/fist-web-agent.exe | 8.7 MB |
| 18 | services/fist-web-agent/fist-web-agent-linux-amd64 | 8.4 MB |
| 19 | .Fist-Mbt/data/webai-chrome-profile/Default/Cache/Cache_Data/data_3 | 8.0 MB |
| 20 | dist/fist-mbt.js | 6.3 MB |

### 3.6 `vools`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | .venv36/Lib/site-packages/pypandoc/files/pandoc.exe | 102.5 MB |
| 2 | .venv36/Lib/site-packages/numpy/.libs/libopenblas.WCDJNK7YVMPZQ2ME2ZZHJJRJ3JIKNDB7.gfortran-win_amd64.dll | 32.8 MB |
| 3 | bridges/vools/bridge/freebasic/compiler/bin/libexec/gcc/x86_64-w64-mingw32/9.3.0/cc1.exe | 22.4 MB |
| 4 | bridges/vools/bridge/freebasic/compiler/bin/libexec/gcc/i686-w64-mingw32/9.3.0/cc1.exe | 22.2 MB |
| 5 | dll32/dist/vools_dll32-0.9.0-py3-none-any.whl | 16.5 MB |
| 6 | .venv36/Lib/site-packages/pyspark/jars/scala-compiler-2.11.12.jar | 14.9 MB |
| 7 | .venv36/Lib/site-packages/pyspark/jars/breeze_2.11-0.13.2.jar | 14.4 MB |
| 8 | .venv36/Lib/site-packages/pyspark/jars/spark-core_2.11-2.4.3.jar | 12.9 MB |
| 9 | .venv36/Lib/site-packages/pyspark/jars/hive-exec-1.2.1.spark2.jar | 11.0 MB |
| 10 | .venv36/Lib/site-packages/pyspark/jars/spark-catalyst_2.11-2.4.3.jar | 9.7 MB |
| 11 | .venv36/Lib/site-packages/pyspark/jars/spire_2.11-0.13.0.jar | 9.7 MB |
| 12 | .venv36/Lib/site-packages/pyspark/jars/spark-sql_2.11-2.4.3.jar | 9.4 MB |
| 13 | .venv36/Lib/site-packages/pyspark/jars/kubernetes-model-4.1.2.jar | 9.0 MB |
| 14 | xl/build/lib/vools/xl/_dlls/libxl.dll | 8.9 MB |
| 15 | xl/vools/xl/_dlls/libxl.dll | 8.9 MB |
| 16 | bridges/vools/bridge/freebasic/compiler/lib/win64/libgcc.a | 8.1 MB |
| 17 | .venv36/Lib/site-packages/pyspark/jars/hadoop-hdfs-2.7.3.jar | 7.9 MB |
| 18 | .venv36/Lib/site-packages/pyspark/jars/spark-mllib_2.11-2.4.3.jar | 7.7 MB |
| 19 | bridges/vools/bridge/freebasic/compiler/expand/bin/32/gdb.exe | 7.5 MB |
| 20 | bridges/vools/bridge/freebasic/compiler/expand/bin/64/gdb.exe | 7.3 MB |

### 3.7 `NPU-Tnr-test`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | inbox/20261029_183754_gns_perf16m_2/problem/input/case0/x.bin | 16.0 MB |
| 2 | inbox/20261029_183754_gns_perf16m_2/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 3 | inbox/20261029_190532_bns_perf16m_3/problem/input/case0/x.bin | 16.0 MB |
| 4 | inbox/20261029_185333_bns_perf16m_1/problem/input/case0/x.bin | 16.0 MB |
| 5 | inbox/20261029_190532_bns_perf16m_3/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 6 | inbox/20261101_111145_ps_bns_perf16m_1/problem/input/case0/x.bin | 16.0 MB |
| 7 | inbox/20261101_111148_ps_bns_perf16m_2/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 8 | inbox/20261029_185333_bns_perf16m_1/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 9 | inbox/20261101_111146_ps_gns_perf16m_1/problem/input/case0/x.bin | 16.0 MB |
| 10 | inbox/20261029_190744_bns_perf16m_4/problem/input/case0/x.bin | 16.0 MB |
| 11 | inbox/20261029_190744_bns_perf16m_4/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 12 | inbox/20261101_111149_ps_gns_perf16m_2/problem/input/case0/x.bin | 16.0 MB |
| 13 | inbox/20261101_111152_ps_gns_perf16m_3/problem/input/case0/x.bin | 16.0 MB |
| 14 | inbox/20261101_111152_ps_gns_perf16m_3/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 15 | inbox/20261101_111149_ps_gns_perf16m_2/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 16 | inbox/20261101_111151_ps_bns_perf16m_3/problem/input/case0/x.bin | 16.0 MB |
| 17 | inbox/20261101_111145_ps_bns_perf16m_1/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 18 | inbox/20261101_111148_ps_bns_perf16m_2/problem/input/case0/x.bin | 16.0 MB |
| 19 | inbox/20261101_111146_ps_gns_perf16m_1/problem/output/golden_case0/golden_y.bin | 16.0 MB |
| 20 | inbox/20261101_111151_ps_bns_perf16m_3/problem/output/golden_case0/golden_y.bin | 16.0 MB |

### 3.8 `兹`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/.fist-bugfix-r97.zip | 12.2 MB |
| 2 | backup/.fist-bugfix-r65.zip | 8.8 MB |
| 3 | .agent_history/file_ops_jiuwenswarm_officeclaw_91fd1ac60cc5d8a6e02c6fa7.json | 8.6 MB |
| 4 | backup/fist-bugfix-r65.zip | 8.0 MB |
| 5 | backup/_fist-bugfix-r65.zip | 8.0 MB |
| 6 | backup/fist-bugfix-r65_archive.zip | 7.9 MB |
| 7 | backup/.fist-bugfix-r55.zip | 7.7 MB |
| 8 | backup/fist-bugfix-r55.zip | 7.5 MB |
| 9 | backup/兹_.fist-bugfix-r55.zip | 7.5 MB |
| 10 | backup/fist-bugfix-r55_archive.zip | 7.5 MB |
| 11 | backup/兹__.bench-perf.zip | 7.2 MB |
| 12 | backup/fist-bugfix-r97_archive.zip | 6.2 MB |
| 13 | backup/.fist-bugfix-r57.zip | 4.8 MB |
| 14 | backup/fist-bugfix-r57.zip | 4.6 MB |
| 15 | backup/兹_.fist-bugfix-r57.zip | 4.6 MB |
| 16 | backup/fist-bugfix-r57_archive.zip | 4.6 MB |
| 17 | zhi/erl_crash.dump | 4.4 MB |
| 18 | erl_crash.dump | 4.2 MB |
| 19 | backup/.fist-bugfix-r18.zip | 3.8 MB |
| 20 | backup/.fist-bugfix-r31.zip | 3.6 MB |

### 3.9 `cann-samples`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | Samples/2_Performance/kimi_delta_attn_lite_story/images/kdalite_state_pipeline_v2_v3.png | 3.3 MB |
| 2 | Samples/2_Performance/kimi_delta_attn_lite_story/images/kdalite_state_pipeline_v1.png | 2.7 MB |
| 3 | Samples/2_Performance/full_quant_fused_infer_attention_score_story/images/image1-FIA-process-fullquant.png | 2.4 MB |
| 4 | Samples/2_Performance/full_quant_fused_infer_attention_score_story/images/image17-FIA-DN.png | 2.3 MB |
| 5 | Samples/2_Performance/full_quant_fused_infer_attention_score_story/images/image3-FIA-balance.png | 2.1 MB |
| 6 | Samples/2_Performance/kimi_delta_attn_lite_story/images/kdalite_prepare_pipeline_v3.png | 2.0 MB |
| 7 | Samples/1_Features/memory_optimization/transpose_batch_matmul/images/image-1.png | 1.8 MB |
| 8 | Samples/2_Performance/kimi_delta_attn_lite_story/images/kdalite_prepare_pipeline_v2.png | 1.8 MB |
| 9 | Samples/2_Performance/matmul_story/docs/images/matmul-mte2-full-load-l1-template.png | 1.6 MB |
| 10 | Samples/1_Features/memory_optimization/full_load/images/image-2.png | 1.6 MB |
| 11 | Samples/2_Performance/kimi_delta_attn_lite_story/images/kdalite_state_pipeline_v0.png | 1.6 MB |
| 12 | Samples/1_Features/memory_optimization/l1_bank_conflict/images/image-1.png | 1.4 MB |
| 13 | Samples/2_Performance/matmul_story/docs/images/l1-double-buffer-bank-conflict-compare.png | 1.4 MB |
| 14 | Samples/2_Performance/grouped_matmul_story/docs/images/l1-double-buffer-bank-conflict-compare.png | 1.4 MB |
| 15 | Samples/1_Features/memory_optimization/transpose_batch_matmul/images/image-2.png | 1.4 MB |
| 16 | Samples/2_Performance/matmul_story/docs/images/double-buffer-l1-l0-pipeline-compare.png | 1.4 MB |
| 17 | Samples/2_Performance/full_quant_fused_infer_attention_score_story/images/double-buffer-l1-l0-pipeline-compare.png | 1.4 MB |
| 18 | Samples/2_Performance/grouped_matmul_story/docs/images/double-buffer-l1-l0-pipeline-compare.png | 1.4 MB |
| 19 | Samples/2_Performance/flash_attn_lite_story/images/pipeline/falite_v12_pipeline.png | 1.3 MB |
| 20 | Samples/2_Performance/matmul_story/docs/images/swat-column-major-vs-adaptive-window.png | 1.3 MB |

### 3.10 `Actus`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/Actus__.merge-vools.zip | 4.3 MB |
| 2 | _meta/call_log.db | 3.7 MB |
| 3 | _meta/events.jsonl | 1.9 MB |
| 4 | Find_BUG/actus_2026q3/evidence/20261102_vools_track/full_suite_installed.txt | 993 KB |
| 5 | Find_BUG/actus_2026q3/evidence/20261102_vools_track/full_suite_dev.txt | 991 KB |
| 6 | Find_BUG/actus_2026q3/evidence/20261102_vools_track/clean_head_suite_installed.txt | 983 KB |
| 7 | fist-mbt.db | 604 KB |
| 8 | _meta/actions.index.json | 376 KB |
| 9 | Find_BUG/actus_2026q3/evidence/20261103_jump_v2/full_suite_after_review.txt | 332 KB |
| 10 | Find_BUG/actus_2026q3/evidence/20261102_vools_track/full_suite_installed_final.txt | 319 KB |
| 11 | actions/system/cs_tools/src/build/DesktopTools/runtimes/win/lib/net8.0/System.Management.dll | 305 KB |
| 12 | memory/bugs.md | 255 KB |
| 13 | _meta/audit/audit_20261118.jsonl | 220 KB |
| 14 | engine/actus/__main__.py | 203 KB |
| 15 | _meta/actions.parse.json | 200 KB |
| 16 | _meta/logs/actus-20261017.log | 191 KB |
| 17 | .fist-mbt/data/actus-sd.db | 156 KB |
| 18 | .fist-mbt/data/actus.db | 156 KB |
| 19 | actions/system/cs_tools/src/build/DesktopTools/actus-tools.exe | 148 KB |
| 20 | actions/system/cs_tools/src/build/obj/Release/net8.0-windows/apphost.exe | 148 KB |

### 3.11 `cann-ops-competitions`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | 03_university/fdu/CANN-ops-fdu-challenge-2026/images/banner.png | 9.5 MB |
| 2 | 03_university/CANN-HCCL-Western-Competition-2026/preliminary/submissions/西安电子科技大学+牙有点疼/docs/competition.pdf | 972 KB |
| 3 | 04_tasks/01_community-task-2026/docs/202608/pics/zaixiankaifa1.png | 657 KB |
| 4 | 04_tasks/01_community-task-2026/docs/202608/pics/account.png | 638 KB |
| 5 | 04_tasks/01_community-task-2026/docs/202607/self_test_case/sddmm/atk_test/aclSparseSddmm/result/aclSparseSddmm/json/all_aclSparseSddmm.json | 615 KB |
| 6 | 04_tasks/01_community-task-2026/docs/202607/self_test_case/sp_sm/atk_test/aclSparseSpsm/result/aclSparseSpsm/json/all_aclSparseSpsm.json | 613 KB |
| 7 | 04_tasks/01_community-task-2026/docs/202604/pics/zaixiankaifa2.png | 567 KB |
| 8 | 04_tasks/01_community-task-2026/docs/202605/pics/zaixiankaifa2.png | 567 KB |
| 9 | 04_tasks/01_community-task-2026/docs/202607/self_test_case/sp_gemm/atk_test/aclSparseSpgemm/result/aclSparseSpgemm/json/all_aclSparseSpgemm.json | 511 KB |
| 10 | 03_university/CANN-ops-test-challenge-2026/final/submissions/nchu_qun-xing-shan-yao-shi/report/Cumsum.pdf | 510 KB |
| 11 | 04_tasks/01_community-task-2026/docs/202607/pics/zaixiankaifa1.png | 502 KB |
| 12 | 04_tasks/01_community-task-2026/docs/202605/pics/zaixiankaifa1.png | 502 KB |
| 13 | 04_tasks/01_community-task-2026/docs/202604/pics/zaixiankaifa1.png | 502 KB |
| 14 | 03_university/CANN-ops-test-challenge-2026/final/submissions/zxyy_wzzyxy_cann-ops-test/cumsum/build/math/cumsum/CMakeFiles/ophost_math_tiling_obj.dir/op_host/arch35/cumsum_tiling.cpp.gcno | 451 KB |
| 15 | 04_tasks/01_community-task-2026/tasklist/08-34-aclblasCgeam-950/dandanma/docs/figures/host-flow.png | 408 KB |
| 16 | 03_university/CANN-ops-test-challenge-2026/final/submissions/nchu_qun-xing-shan-yao-shi/report/Add.pdf | 407 KB |
| 17 | 03_university/CANN-ops-challenge-2026-jiangshan/images/competition_prize_money.png | 396 KB |
| 18 | 03_university/CANN-ops-test-challenge-2026/final/submissions/zxyy_wzzyxy_cann-ops-test/add/build/math/abs/CMakeFiles/ophost_math_opapi_obj.dir/__/add/op_api/aclnn_add.cpp.gcno | 363 KB |
| 19 | 04_tasks/01_community-task-2026/tasklist/03-1-Roll/boxw987/docs/assets/roll_tiling_strategy.png | 355 KB |
| 20 | 04_tasks/01_community-task-2026/tasklist/08-34-aclblasCgeam-950/dandanma/docs/figures/kernel-flow.png | 350 KB |

### 3.12 `mcpconftest`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/mcpconftest__.mooncakes.zip | 3.7 MB |
| 2 | temp/fist-mbt-exp-13e78f66/src/dist/fist-mbt.js | 2.6 MB |
| 3 | temp/fist-mbt-exp-13e78f66/src/.mooncakes/colmugx/json-schema/benchmark-results/conformance.json | 934 KB |
| 4 | .mooncakes/colmugx/json-schema/benchmark-results/conformance-resource-initial.json | 906 KB |
| 5 | .mooncakes/colmugx/json-schema/benchmark-results/conformance.json | 906 KB |
| 6 | .mooncakes/colmugx/json-schema/benchmark-results/conformance-dialects.json | 906 KB |
| 7 | trace.json | 807 KB |
| 8 | temp/fist-mbt-exp-13e78f66/src/memory/bugs.md | 355 KB |
| 9 | temp/fist-mbt-exp-13e78f66/src/src/server/server.mbt | 272 KB |
| 10 | temp/fist-polish-lib/fist-mbt.db | 164 KB |
| 11 | temp/fist-mbt-exp-13e78f66/src/memory/2026-09-25.md | 160 KB |
| 12 | temp/fist-mbt-exp-13e78f66/src/.mooncakes/colmugx/mcp/external/json-schema/regex_unicode_ranges.mbt | 145 KB |
| 13 | temp/fist-mbt-exp-13e78f66/src/.mooncakes/colmugx/json-schema/regex_unicode_ranges.mbt | 145 KB |
| 14 | .mooncakes/moonbitlang/regexp/internal/unicode/general_category.mbt | 145 KB |
| 15 | _release/mcpconftest-js-v0.8.0.zip | 143 KB |
| 16 | _release/mcpconftest-js-v0.7.1.zip | 142 KB |
| 17 | _release/mcpconftest-js-v0.7.0.zip | 141 KB |
| 18 | temp/fist-mbt-exp-13e78f66/src/CHANGELOG.md | 135 KB |
| 19 | fist-mbt.db | 132 KB |
| 20 | temp/smoke-data/mcpconftest-ops.db | 132 KB |

### 3.13 `Tnr_p0`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | huge.hdf5 | 4.9 MB |
| 2 | DEMO/04_advanced/huge.hdf5 | 4.9 MB |
| 3 | DEMO/04_advanced/data.bin | 4.0 MB |
| 4 | src/interp/tests/mod.rs | 1.8 MB |
| 5 | docs/CHANGELOG.md | 229 KB |
| 6 | src/interp/builtin.rs | 212 KB |
| 7 | src/interp/mod.rs | 208 KB |
| 8 | crates/tnr-symbolica/src/rules.rs | 158 KB |
| 9 | src/frontend/parser.rs | 153 KB |
| 10 | src/codegen/lirgen.rs | 150 KB |
| 11 | src/tensor/ops.rs | 148 KB |
| 12 | build/transpile-ledger.jsonl | 136 KB |
| 13 | src/interp/tests/tql_depth_tests.rs | 135 KB |
| 14 | src/tensor/tnrd.rs | 133 KB |
| 15 | src/codegen/runtime.rs | 130 KB |
| 16 | src/cli/mod.rs | 125 KB |
| 17 | src/interp/lazy.rs | 118 KB |
| 18 | corpus/tql/q5_gen.rs | 116 KB |
| 19 | src/ir/pass.rs | 112 KB |
| 20 | src/backend/tvm/bridge.rs | 85 KB |

### 3.14 `dsh-our-free-model`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | vendor/channel-pack/pack.js | 2.6 MB |
| 2 | packages/standalone/channels/business.mjs | 2.6 MB |
| 3 | packages/desktop/src-tauri/icons/icon.icns | 1.8 MB |
| 4 | client.js | 502 KB |
| 5 | packages/standalone/web/app.css | 421 KB |
| 6 | packages/standalone/web/channels-QyrO2UVb.js | 372 KB |
| 7 | packages/standalone/web/app.js | 346 KB |
| 8 | packages/desktop/src-tauri/icons/icon.png | 340 KB |
| 9 | docs/verification/images/macos-login-desktop.png | 302 KB |
| 10 | vendor/channel-pack/qoder-auth-wasm.wasm | 292 KB |
| 11 | vendor/channel-pack/src/qoder-auth-wasm.wasm | 292 KB |
| 12 | packages/standalone/frontend/app.css | 279 KB |
| 13 | packages/standalone/web/channels-DtR2ayCL.js | 256 KB |
| 14 | docs/images/qq-community.png | 217 KB |
| 15 | vendor/channel-pack/src/channel-pack-rpc.ts | 209 KB |
| 16 | packages/desktop/src-tauri/nsis-sidebar.bmp | 201 KB |
| 17 | docs/images/qq-group-1073656316.png | 194 KB |
| 18 | docs/images/qq-group-571344798.png | 181 KB |
| 19 | docs/verification/standalone-ui-phase1/channels-desktop.png | 180 KB |
| 20 | packages/desktop/src-tauri/icons/Square310x310Logo.png | 159 KB |

### 3.15 `fistcode`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | site/preview.png | 1.5 MB |
| 2 | crates/atomcode-tuix/src/event_loop/mod.rs | 1.3 MB |
| 3 | crates/atomcode-tuix/src/render/retained.rs | 1.1 MB |
| 4 | crates/atomcode-coding/src/runtime.rs | 655 KB |
| 5 | crates/atomcode-tuix/src/event_loop/commands.rs | 392 KB |
| 6 | crates/atomcode-daemon/src/lib.rs | 359 KB |
| 7 | crates/atomcode-kernel/src/agent.rs | 291 KB |
| 8 | crates/atomcode-capabilities/src/session/manager.rs | 267 KB |
| 9 | crates/atomcode-cli/src/main.rs | 215 KB |
| 10 | webui/public/icon-512.png | 200 KB |
| 11 | crates/atomcode-config/src/config/mod.rs | 186 KB |
| 12 | crates/atomcode-capabilities/src/tools/bash.rs | 185 KB |
| 13 | webui/src/components/Chat.tsx | 185 KB |
| 14 | crates/atomcode-daemon/src/legacy_convert.rs | 178 KB |
| 15 | crates/atomcode-capabilities/src/provider/openai_compat.rs | 172 KB |
| 16 | crates/atomcode-codingplan/src/setup.rs | 170 KB |
| 17 | extensions/vscode/package-lock.json | 167 KB |
| 18 | crates/atomcode-coding/src/parts.rs | 157 KB |
| 19 | crates/atomcode-tuix/src/state.rs | 157 KB |
| 20 | crates/atomcode-daemon/src/live_api.rs | 140 KB |

### 3.16 `rx-mbt`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | sqlite/vendor/sqlite3.dll | 3.4 MB |
| 2 | .atomcode/conversations.json | 2.0 MB |
| 3 | sqlite/vendor/sqlite3.h | 679 KB |
| 4 | .fist-mbt/tmp/backup/atomcode.zip | 493 KB |
| 5 | .fist-mbt/tmp/backup/.atomcode.zip | 493 KB |
| 6 | .fist-mbt/tmp/backup/atomcode_archive.zip | 415 KB |
| 7 | .fist-mbt/tmp/backup/_atomcode_9.zip | 415 KB |
| 8 | .fist-mbt/data/fist-mbt.db | 164 KB |
| 9 | .fist-mbt/data/commander.db | 156 KB |
| 10 | .fist-mbt/data/rxmbt-gap.db | 156 KB |
| 11 | .fist-mbt/data/_fist_doctor_check.db | 132 KB |
| 12 | fist-mbt.db | 132 KB |
| 13 | .atomcode/artifacts/567bd35cbc9c3ec8 | 131 KB |
| 14 | fist-mbt/reports/run-logs/20261028-171726/check.log | 107 KB |
| 15 | .atomcode/artifacts/d96ca628290d6055 | 98 KB |
| 16 | fist-mbt/reports/run-logs/20261126-180245/native.log | 98 KB |
| 17 | .atomcode/artifacts/6c85eb6bcafdc902 | 92 KB |
| 18 | docs/DOC.md | 90 KB |
| 19 | sqlite/vendor/sqlite3.lib | 87 KB |
| 20 | fist-mbt/docs/2026-10-27-rhop-vools-parity-matrix.md | 82 KB |

### 3.17 `Nodea`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | _dbg_main.pdb | 5.1 MB |
| 2 | comp_rbin.pdb | 1.4 MB |
| 3 | iter_rust_bin.pdb | 1.3 MB |
| 4 | t3_rbin.pdb | 1.3 MB |
| 5 | t2_rbin.pdb | 1.3 MB |
| 6 | conc_rbin.pdb | 1.3 MB |
| 7 | loop_rust_bin.pdb | 1.3 MB |
| 8 | mod_rbin.pdb | 1.3 MB |
| 9 | mbin.pdb | 1.3 MB |
| 10 | .fist-mbt/nodea.db | 164 KB |
| 11 | .aider.tags.cache.v4/cache.db | 152 KB |
| 12 | SYNTAX/SYNTAX.md | 146 KB |
| 13 | src/vm/interp.rs | 134 KB |
| 14 | src/ir/bytecode.rs | 127 KB |
| 15 | SYNTAX/SYNTAX.md.bak | 123 KB |
| 16 | src/parser/mod.rs | 90 KB |
| 17 | .codeartsdoer/.codebase/file-index.db | 68 KB |
| 18 | .atomcode/artifacts/efdfe0d8927fbeb8 | 57 KB |
| 19 | m7-changes.md | 57 KB |
| 20 | src/ir/backend.rs | 56 KB |

### 3.18 `sigma-lang`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | erl_crash.dump | 7.3 MB |
| 2 | MASTER_PLAN.md | 397 KB |
| 3 | AUTOPILOT.md | 190 KB |
| 4 | impl/python/sigma_app.py | 170 KB |
| 5 | impl/elixir_rt/sigma_verify.exs | 137 KB |
| 6 | fist-mbt.db | 132 KB |
| 7 | tools/sigma-prove.py | 113 KB |
| 8 | impl/verifier/src/app.rs | 87 KB |
| 9 | impl/verifier/src/main.rs | 71 KB |
| 10 | dist/sigma_lang-0.7.0.tar.gz | 69 KB |
| 11 | verify_consensus.py | 64 KB |
| 12 | tools/sigma-runtime.py | 63 KB |
| 13 | web/index.html | 62 KB |
| 14 | tools/sigma-ai-bench.py | 60 KB |
| 15 | impl/python/sigma_lang.egg-info/PKG-INFO | 52 KB |
| 16 | impl/evaluator/pkg.generated.mbti | 49 KB |
| 17 | impl/verifier/src/evaluator.rs | 49 KB |
| 18 | impl/python/sigma_engine.py | 43 KB |
| 19 | archive/spec.md | 42 KB |
| 20 | impl/python/sigma_core.py | 41 KB |

### 3.19 `fist-models`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | data/service-svc-xiaoquan-4.log | 949 KB |
| 2 | data/service-svc-xiaoquan-2.log | 948 KB |
| 3 | data/service-svc-xiaoquan-3.log | 948 KB |
| 4 | data/service-svc-xiaoquan.log | 947 KB |
| 5 | agents/marvis/logs/svc-marvis.log | 548 KB |
| 6 | agents/codearts/logs/svc-codearts-2.log | 461 KB |
| 7 | agents/mavis/logs/svc-mavis.log | 455 KB |
| 8 | agents/autoclaw/logs/svc-autoclaw-2.log | 454 KB |
| 9 | agents/autoclaw/logs/svc-autoclaw-3.log | 454 KB |
| 10 | agents/autoclaw/logs/svc-autoclaw-4.log | 454 KB |
| 11 | agents/autoclaw/logs/svc-autoclaw.log | 453 KB |
| 12 | agents/codearts/logs/svc-codearts.log | 412 KB |
| 13 | agents/freebuff/logs/svc-freebuff.log | 385 KB |
| 14 | agents/freebuff/logs/svc-freebuff-2.log | 385 KB |
| 15 | agents/freebuff/logs/svc-freebuff-1.log | 383 KB |
| 16 | agents/freebuff/logs/svc-freebuff-3.log | 383 KB |
| 17 | data/audit.db | 84 KB |
| 18 | .atomcode/artifacts/81d4e3368273b42d | 56 KB |
| 19 | par_gateway/service_registry.py | 48 KB |
| 20 | par_gateway/service.py | 39 KB |

### 3.20 `mcp-watcher`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | sqlite/vendor/sqlite3.dll | 3.4 MB |
| 2 | sqlite/vendor/sqlite3.h | 679 KB |
| 3 | .fist-mbt/data/fist-mbt.db | 148 KB |
| 4 | sqlite/vendor/sqlite3.lib | 87 KB |
| 5 | .codeartsdoer/.codebase/file-index.db | 68 KB |
| 6 | .fist-mbt/tmp/temp/search-e2e/b/watch_dir/.mcp-watch-index.db | 52 KB |
| 7 | cmd/main/main.mbt | 49 KB |
| 8 | .atomcode/artifacts/9f2b0e9cac67aed6 | 45 KB |
| 9 | action/action.mbt | 38 KB |
| 10 | .fist-mbt/tmp/temp/watch_relay.log | 37 KB |
| 11 | config/loader_test.mbt | 33 KB |
| 12 | scheduler/scheduler.mbt | 31 KB |
| 13 | temp/fmtprobe/scheduler/scheduler.mbt | 31 KB |
| 14 | temp/scheduler.mbt.t0r72.bak | 31 KB |
| 15 | .fist-mbt/tmp/temp/gates_run/session5.log | 31 KB |
| 16 | temp/head_scheduler.mbt | 30 KB |
| 17 | config/loader.mbt | 30 KB |
| 18 | workbuddy/plan/vector-index-design.md | 30 KB |
| 19 | .atomcode/artifacts/68e1bad705ab5acb | 24 KB |
| 20 | output/mcp-watcher-design-20261112/stage2/formatted-mcp-watcher-design.html | 24 KB |

### 3.21 `QRFlux`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | batch.txt | 1.9 MB |
| 2 | _tmp_engine_cases.json | 1.1 MB |
| 3 | dynamic_batch.txt | 369 KB |
| 4 | .codeartsdoer/.codebase/file-index.db | 68 KB |
| 5 | USAGE.md | 24 KB |
| 6 | memory/2026-11-05.md | 24 KB |
| 7 | cmd/main/main.mbt | 24 KB |
| 8 | src/qr/lossless_stress_test.mbt | 22 KB |
| 9 | src/qr/variant_contrast_test.mbt | 21 KB |
| 10 | src/qr/decoder.mbt | 20 KB |
| 11 | memory/2026-11-07.md | 20 KB |
| 12 | src/qr/image_decode.mbt | 20 KB |
| 13 | FIST-TASK-TREE.md | 19 KB |
| 14 | src/qr/roundtrip_combo_test.mbt | 18 KB |
| 15 | memory/2026-11-06.md | 17 KB |
| 16 | src/qr/decoder_format_info_test.mbt | 17 KB |
| 17 | src/qr/rs_ecc_limit_test.mbt | 17 KB |
| 18 | src/qr/lossless_depth_test.mbt | 16 KB |
| 19 | src/qr/rs_ecc_scenario_test.mbt | 16 KB |
| 20 | src/qr/lossless_transfer_test.mbt | 16 KB |

### 3.22 `Claude-BugHunter`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | assets/banner.png | 598 KB |
| 2 | skills/osint-methodology/SKILL.md | 92 KB |
| 3 | skills/bug-bounty/SKILL.md | 75 KB |
| 4 | skills/bb-local-toolkit/SKILL.md | 72 KB |
| 5 | docs/assets/architecture-overview.svg | 72 KB |
| 6 | assets/architecture-overview.svg | 72 KB |
| 7 | skills/offensive-osint/references/probes-and-wordlists.md | 54 KB |
| 8 | cbh/data/skill_index.json | 53 KB |
| 9 | cbh/cli.py | 51 KB |
| 10 | skills/offensive-osint/scripts/dashboard.py | 48 KB |
| 11 | skills/supply-chain-attack-recon/SKILL.md | 41 KB |
| 12 | cbh/scope_import.py | 38 KB |
| 13 | engine/recon.py | 35 KB |
| 14 | skills/hunt-race-condition/SKILL.md | 35 KB |
| 15 | engine/engine.py | 34 KB |
| 16 | skills/offensive-osint/SKILL.md | 33 KB |
| 17 | skills/hunt-auth-bypass/SKILL.md | 32 KB |
| 18 | skills/hunt-sharepoint/SKILL.md | 32 KB |
| 19 | skills/vmware-vcenter-attack/SKILL.md | 30 KB |
| 20 | docs/disclosed-reports/hunt-rce.md | 30 KB |

### 3.23 `vsql-mbt`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | .atomcode/artifacts/689b38526245f774 | 315 KB |
| 2 | .mooncakes/moonbitlang/async/src/internal/event_loop/fs.c | 63 KB |
| 3 | tests/perf_1000.vsql | 51 KB |
| 4 | .atomcode/artifacts/ec21c3b77ce01b46 | 50 KB |
| 5 | out/perf.sql | 49 KB |
| 6 | .mooncakes/moonbitlang/async/src/http/send_wbtest.mbt | 41 KB |
| 7 | .mooncakes/moonbitlang/x/path/win32/path_test.mbt | 37 KB |
| 8 | .mooncakes/moonbitlang/x/unicode/unicode_gen.mbt | 34 KB |
| 9 | .fist-mbt/tmp/worker-logs/vsql-w2-dev.log | 32 KB |
| 10 | .mooncakes/moonbitlang/x/time/zone_windows_data_wbtest.mbt | 28 KB |
| 11 | .mooncakes/moonbitlang/x/time/zone.mbt | 27 KB |
| 12 | .mooncakes/moonbitlang/async/src/internal/gzip_internal/decoder.mbt | 27 KB |
| 13 | .mooncakes/moonbitlang/async/src/fs/watch_test.mbt | 27 KB |
| 14 | .mooncakes/moonbitlang/async/src/fs/watch.mbt | 26 KB |
| 15 | .mooncakes/moonbitlang/x/jwt/jwt_wbtest.mbt | 25 KB |
| 16 | .mooncakes/moonbitlang/x/time/zoned_date_time.mbt | 24 KB |
| 17 | .mooncakes/moonbitlang/async/src/shell/glob.mbt | 24 KB |
| 18 | .mooncakes/moonbitlang/x/encoding/decoding_test.mbt | 24 KB |
| 19 | .mooncakes/moonbitlang/async/src/websocket/conn.mbt | 23 KB |
| 20 | .mooncakes/moonbitlang/async/src/fs/README.md | 23 KB |

### 3.24 `fist-evidence`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | backup/fist-evidence_sandboxes__fist_atgc_merged.zip | 294 KB |
| 2 | backup/fist-evidence_sandboxes__fist_core_q2_ctl.zip | 275 KB |
| 3 | backup/fist-evidence_sandboxes__fist_core_q2_exp.zip | 271 KB |
| 4 | backup/fist-evidence_sandboxes__fist_atgc_ctl.zip | 270 KB |
| 5 | backup/fist-evidence_sandboxes__fist_core_q1_ctl.zip | 261 KB |
| 6 | backup/fist-evidence_sandboxes__fist_core_q3_ctl.zip | 255 KB |
| 7 | sandboxes/_fist_core_q1_exp/fist-mbt.db | 132 KB |
| 8 | sandboxes/_fist_core_q3_exp/.fist/fist-mbt.db | 120 KB |
| 9 | sandboxes/_fist_atgc_exp/.fist-exp/fist-mbt.db | 120 KB |
| 10 | sandboxes/_fist_auto_route/.fist/fist-mbt.db | 112 KB |
| 11 | 实验/_scan_db/fist-mbt.db | 104 KB |
| 12 | backup/fist-evidence_sandboxes__fist_core_lab.zip | 30 KB |
| 13 | fist-mbt-guards-borrow-design.md | 25 KB |
| 14 | fist-mbt-recent-features-20261010-1014.md | 19 KB |
| 15 | fist-mbt-actus-commands-audit.md | 15 KB |
| 16 | LICENSE | 11 KB |
| 17 | sandboxes/_fist_atgc_merged/_gap_atgc_old.md | 9 KB |
| 18 | backup/fist-evidence_sandboxes__fist_core_q3_exp__fist.zip | 9 KB |
| 19 | sandboxes/_fist_core_q2_ctl/atgc_test.mbt | 8 KB |
| 20 | backup/sandboxes__fist_atgc_exp_.fist-exp.zip | 8 KB |

### 3.25 `ops-math`

| # | 路径（仓内） | 体积 |
|---|---|---|
| 1 | classify_rule.yaml | 78 KB |
| 2 | math/abs/tests/st/aclnnAbs/atk_aclnnAbs.json | 69 KB |
| 3 | Third_Party_Open_Source_Software_Notice | 45 KB |
| 4 | math/abs/tests/ut/op_api/test_aclnn_abs.cpp | 16 KB |
| 5 | install_deps.sh | 16 KB |
| 6 | math/abs/examples/test_geir_abs.cpp | 14 KB |
| 7 | math/abs/tests/ut/op_host/arch35/test_abs_tiling_arch35.cpp | 12 KB |
| 8 | math/abs/docs/aclnnAbs.md | 11 KB |
| 9 | CONTRIBUTING.md | 10 KB |
| 10 | math/abs/tests/ut/op_host/test_abs_infershape.cpp | 9 KB |
| 11 | math/abs/op_kernel/arch35/abs_complex_dag.h | 9 KB |
| 12 | math/abs/op_api/aclnn_abs.cpp | 8 KB |
| 13 | math/abs/examples/test_aclnn_abs.cpp | 7 KB |
| 14 | math/abs/op_host/arch35/abs_tiling_arch35.cpp | 7 KB |
| 15 | CMakeLists.txt | 6 KB |
| 16 | OAT.xml | 6 KB |
| 17 | math/abs/op_host/config/ascend350/abs_binary.json | 6 KB |
| 18 | math/abs/op_host/config/ascend960dt/abs_binary.json | 6 KB |
| 19 | math/abs/op_host/config/ascend950/abs_binary.json | 6 KB |
| 20 | README.md | 6 KB |

## 4. 全树 TOP20 汇总（AI 根相对路径）

| # | 路径 | 归属 | 体积 |
|---|---|---|---|
| 1 | Pentad/backup/Pentad__fist-night.zip | 仓内 | 4.60 GiB |
| 2 | _git-full-backup-20261025-87fe92a0/objects/pack/pack-4cfc06548cefcc56012c4eb3867327059621c36c.pack | **非仓区★** | 1.31 GiB |
| 3 | _git-full-backup-20261025-16ac3432/objects/pack/pack-4cfc06548cefcc56012c4eb3867327059621c36c.pack | **非仓区★** | 1.31 GiB |
| 4 | Pentad/backup/fist-night_archive.zip | 仓内 | 1.20 GiB |
| 5 | _git-608M-backup-113316/objects/pack/pack-2d99a615e956c49017975a6565be2a1b9f903536.pack | **非仓区★** | 594.6 MB |
| 6 | git-mirror-backup-20261025.git/objects/pack/pack-a7154b076533024e04aa83549ea142d1effb11cf.pack | **非仓区★** | 592.1 MB |
| 7 | _git-full-backup-20261025-16ac3432/objects/pack/pack-02f4393805547d9ec790b76c58187a0312eeb61a.pack | **非仓区★** | 590.9 MB |
| 8 | _git-full-backup-20261025-87fe92a0/objects/pack/pack-02f4393805547d9ec790b76c58187a0312eeb61a.pack | **非仓区★** | 590.9 MB |
| 9 | _archive/Cypy/backup/.fist-loop-20261002.zip | **非仓区★** | 573.9 MB |
| 10 | _archive/Cypy/backup/_fist-loop-20261002.zip | **非仓区★** | 554.7 MB |
| 11 | ws_corpus/angela/angela2/tmp_analysis_sample_daily_analysis.csv | **非仓区★** | 487.4 MB |
| 12 | ws_corpus/angela/angela2/tmp_analysis_sample_daily_analysis_20251231.csv | **非仓区★** | 432.7 MB |
| 13 | .mcp-watch-index.db | **非仓区★** | 403.6 MB |
| 14 | ws_corpus/batch_20260917/File4/File4/nabops_yuelinwu/Gella/behavior/repayment.csv | **非仓区★** | 349.5 MB |
| 15 | vq/data/vq.db | 仓内 | 321.3 MB |
| 16 | vq/data/vq.db.bak-24dot1-20261113-205244 | 仓内 | 254.7 MB |
| 17 | vq/data/vq.db.bak-20261113 | 仓内 | 254.7 MB |
| 18 | vq/zed-portable/Zed.exe | 仓内 | 248.0 MB |
| 19 | ws_corpus/jolin/jolin2/241014jolinv1.xlsx | **非仓区★** | 238.2 MB |
| 20 | ws_corpus/angela/angela2/reduce limit (5).xlsx | **非仓区★** | 208.3 MB |

## 5. 分层口径：四档文件分布（仅仓内文件）

| 仓 | >100MB（文件数/体积） | 10–100MB | 1–10MB | <1MB |
|---|---|---|---|---|
| Tnr | 4 / 571.1 MB | 39 / 787.9 MB | 4907 / 6.90 GiB | 54417 / 777.0 MB |
| Pentad | 3 / 5.92 GiB | 3 / 75.5 MB | 6 / 14.3 MB | 12096 / 95.8 MB |
| lang-zone | 1 / 156.6 MB | 3 / 43.1 MB | 570 / 1.41 GiB | 12932 / 643.1 MB |
| vq | 6 / 1.36 GiB | 15 / 487.8 MB | 39 / 113.0 MB | 6340 / 159.5 MB |
| FIST-Mbt | 0 / 0 B | 12 / 242.2 MB | 84 / 241.2 MB | 29310 / 635.7 MB |
| vools | 1 / 102.5 MB | 8 / 147.0 MB | 189 / 481.9 MB | 14789 / 338.1 MB |
| NPU-Tnr-test | 0 / 0 B | 40 / 640.0 MB | 22 / 22.1 MB | 10159 / 52.2 MB |
| 兹 | 0 / 0 B | 1 / 12.2 MB | 42 / 162.5 MB | 7119 / 277.5 MB |
| cann-samples | 0 / 0 B | 0 / 0 B | 29 / 45.5 MB | 1508 / 87.7 MB |
| Actus | 0 / 0 B | 0 / 0 B | 3 / 9.8 MB | 61230 / 104.5 MB |
| cann-ops-competitions | 0 / 0 B | 0 / 0 B | 1 / 9.5 MB | 8588 / 103.0 MB |
| mcpconftest | 0 / 0 B | 0 / 0 B | 2 / 6.3 MB | 4869 / 29.0 MB |
| Tnr_p0 | 0 / 0 B | 0 / 0 B | 4 / 15.6 MB | 964 / 8.8 MB |
| dsh-our-free-model | 0 / 0 B | 0 / 0 B | 3 / 7.1 MB | 619 / 17.0 MB |
| fistcode | 0 / 0 B | 0 / 0 B | 3 / 3.8 MB | 1114 / 18.4 MB |
| rx-mbt | 0 / 0 B | 0 / 0 B | 2 / 5.4 MB | 1163 / 12.6 MB |
| Nodea | 0 / 0 B | 0 / 0 B | 9 / 15.6 MB | 184 / 2.1 MB |
| sigma-lang | 0 / 0 B | 0 / 0 B | 1 / 7.3 MB | 1153 / 5.5 MB |
| fist-models | 0 / 0 B | 0 / 0 B | 0 / 0 B | 186 / 10.0 MB |
| mcp-watcher | 0 / 0 B | 0 / 0 B | 1 / 3.4 MB | 325 / 2.6 MB |
| QRFlux | 0 / 0 B | 0 / 0 B | 2 / 3.0 MB | 218 / 1.7 MB |
| Claude-BugHunter | 0 / 0 B | 0 / 0 B | 0 / 0 B | 369 / 4.5 MB |
| vsql-mbt | 0 / 0 B | 0 / 0 B | 0 / 0 B | 995 / 4.1 MB |
| fist-evidence | 0 / 0 B | 0 / 0 B | 0 / 0 B | 184 / 2.7 MB |
| ops-math | 0 / 0 B | 0 / 0 B | 0 / 0 B | 52 / 410 KB |
| **全树合计（25 仓）** | 15 / 8.09 GiB | 121 / 2.38 GiB | 5919 / 9.45 GiB | 230883 / 3.31 GiB |

## 6. 附录：非仓顶层目录与根级文件（参考）

| 目录 | 体积 | 文件数 |
|---|---|---|
| _archive | 10.04 GiB | 247495 |
| ws_corpus | 9.83 GiB | 5007 |
| _git-full-backup-20261025-87fe92a0 | 1.91 GiB | 2308 |
| _git-full-backup-20261025-16ac3432 | 1.91 GiB | 2231 |
| _bak | 839.0 MB | 27166 |
| _git-608M-backup-113316 | 605.7 MB | 956 |
| git-mirror-backup-20261025.git | 592.7 MB | 23 |
| DownLoads | 496.8 MB | 11022 |
| _build | 433.0 MB | 4941 |
| fistcode-runtime | 107.5 MB | 16 |
| lang-pulgins | 36.0 MB | 808 |
| light-wt | 29.4 MB | 3229 |
| rx-mbt-sandbox | 15.7 MB | 973 |
| rx-mbt-t0r76-verify | 11.1 MB | 997 |
| .mooncakes | 10.5 MB | 1081 |
| _fist_meta_prompts | 3.3 MB | 71 |
| Nodea-ATGC | 450 KB | 29 |
| .atomcode | 418 KB | 26 |
| .fist-mbt | 148 KB | 2 |
| templates | 115 KB | 11 |
| private | 84 KB | 7 |
| .loomy-attachments | 78 KB | 1 |
| 调研 | 77 KB | 14 |
| moonbit-mcp | 15 KB | 2 |
| competition | 12 KB | 1 |
| name-squats | 11 KB | 48 |
| FIST-Mbt-acl-recovery | 9 KB | 1 |
| .workbuddy | 3 KB | 4 |
| .codeartsdoer | 311 B | 3 |
| _fmt388probe | 68 B | 3 |
| temp | 0 B | 0 |
| (AI 根级文件) | 516.5 MB | 134 |

> 注：git-mirror-backup-20261025.git 为 bare 镜像（顶层无 .git 子目录），按口径不计为仓。

## 7. 扫描异常

- 异常 7 处，示例：
  - `scandir E:/IDEProjects/AI\Actus\.pytest_cache: [WinError 5] 拒绝访问。: 'E:/IDEProjects/AI\\Actus\\.pytest_cache'`
  - `badrel E:/IDEProjects/AI\Nodea-ATGC\nul`
  - `scandir E:/IDEProjects/AI\vq\apps\api\.pytest_cache: [WinError 5] 拒绝访问。: 'E:/IDEProjects/AI\\vq\\apps\\api\\.pytest_cache'`
  - `scandir E:/IDEProjects/AI\_archive\mojo\gpu-intro\.pixi\envs\default\share\X11\xkb: [WinError 1920] 系统无法访问此文件。: 'E:/IDEProjects/AI\\_archive\\mojo\\gpu-intro\\.pixi\\envs\\default\\share\\X11\\xkb'`
  - `scandir E:/IDEProjects/AI\_archive\mojo\gpu-intro\.pixi\envs\default\lib\terminfo: [WinError 1920] 系统无法访问此文件。: 'E:/IDEProjects/AI\\_archive\\mojo\\gpu-intro\\.pixi\\envs\\default\\lib\\terminfo'`
  - `scandir E:/IDEProjects/AI\_archive\mojo\gpu-intro\.pixi\envs\default\lib\icu\current: [WinError 1920] 系统无法访问此文件。: 'E:/IDEProjects/AI\\_archive\\mojo\\gpu-intro\\.pixi\\envs\\default\\lib\\icu\\current'`
  - `scandir E:/IDEProjects/AI\_archive\Ceres\.pytest_cache: [WinError 5] 拒绝访问。: 'E:/IDEProjects/AI\\_archive\\Ceres\\.pytest_cache'`
- 跳过符号链接 10 个（不计数、不跟随）。
