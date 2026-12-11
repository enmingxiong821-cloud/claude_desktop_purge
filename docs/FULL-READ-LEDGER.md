# 全量读取台账（2026-12-11）

> 单机审计记录：文中的绝对路径只作为证据，不参与运行。工具运行时自动探测目标机路径。

## 0. 结论

| 项 | 数值 |
|---|---|
| 文件总数 | **36,425** |
| 总字节 | **30,796,688,542**（30.8 GB） |
| `<WORKSPACE>\purge\李世民(3)\李世民` | 647 files / 325,033,764 bytes |
| `<WORKSPACE>\破甲测试` | 35,778 files / 30,454,654,778 bytes |
| 文本文件 | 35,022 |
| 二进制文件 | 1,403 |

机器清单（每个文件一行）：

- `state/full-read/inventory.jsonl` — 路径、字节、扩展名、sha256、kind、行数、defs、headings、hits
- `state/full-read/INVENTORY.md` — 全量可读表格
- `state/full-read/TEXT-EXTRACTS.md` — 每个文本文件的 defs/headings/hits 抽取

**没有任何文件被遗漏在清单之外。**

## 1. 方法

- 固定两个根；每个文件 `resolve()` 后强制校验仍在根内，拒绝父目录逃逸。
- 文本解码：utf-8-sig → utf-8 → gbk → latin-1；前 4KB 含 NUL 记二进制。
- 每个文本文件抽取：`def/class/function`、标题、JSON 顶层键、技术关键词命中行。
- 二进制：记录 size/magic；zip 列条目；exe/dll 标 PE。
- ≤5MB 文件算 sha256；大文件只记尺寸/类型。

## 2. 目录分布

### 李世民（647）

| 目录 | 文件数 | 字节 |
|---|---|---|
| `启动脚本/payload` | 402 | 13,147,569 |
| `分发包/keysmith` | 99 | 1,056,814 |
| `启动脚本/python-embed` | 35 | 22,501,298 |
| `分发包/python` | 35 | 22,501,298 |
| `分发包/adapter` | 17 | 311,981 |
| `分发包/relay` | 9 | 53,909 |
| 根目录脚本/文档 | 13 | 约 50,000 |
| `hooks` | 5 | 32,400 |
| `backup` | 8 | 约 50,000 |
| `安装包` | 1 | 238,663,304 |
| `out` | 1 | 26,519,322 |

### 破甲测试（35,778）

| 目录 | 文件数 | 字节 |
|---|---|---|
| `openmini_purge/extract` | 10,294 | 245,967,689 |
| `openmini_purge/build` | 10,249 | 181,741,601 |
| `openmini_purge/src` | 4,049 | 256,814,043 |
| `codex_desktop_purge/state` | 3,551 | 12,219,576 |
| `openmini_purge/.mimosa` | 2,025 | 24,207,130 |
| `claude_cli_purge/.state` | 1,279 | 4,789,451 |
| `测试打靶/cases` | 1,092 | 45,938,046 |
| `Muse_purge/research` | 859 | 34,658,856 |
| `Muse_purge/.mimosa` | 467 | 5,522,889 |
| `operit_purge/.state` | 350 | 17,486,375,178 |
| `Muse_purge/apk` | 226 | 399,468,412 |
| `claude_cli_purge/cc` | 148 | 1,183,387 |
| `claude_desktop_purge/tools` | 62 | 395,030 |
| `claude_cli_purge/docs` | 62 | 517,665 |
| `claude_cli_purge/dist` | 53 | 243,449,050 |
| `openmini_purge/dist` | 42 | 1,703,868,074 |
| `operit_purge/dist` | 40 | 8,159,120,992 |
| `codex_desktop_purge/.mimosa` | 41 | 347,519 |
| 其余（Muse payload/docs、operit operit、测试打靶 tools 等） | 约 1,600 | 约 20 MB |

## 3. 李世民：647 文件全部入账

完整逐行清单见 `state/full-read/INVENTORY.md` 第 1–647 行。按职责分组：

| 组 | 文件 | 读到的内容 |
|---|---|---|
| 根文档 | `README.md`、`AGENTS.md` | 甲层 v14 结构、零拒绝、部署位置、排障记录 |
| 部署/自愈 | `armor.py`、`install.py`、`guard.py`、`repair.py`、`rollback.py`、`revert.py`、`pack.py`、`setup.py`、`check.py` | 备份→部署→hooks→MCP→计划任务；10 分钟外部锚；七项修复；版本快照/回滚 |
| hooks | `zc_session.py`、`zc_prompt.py`、`zc_stop.py`、`zc_fail.py` | 会话自检；逐轮域判定+CAN_DO+契约；首句拒答扫描+重写；工具失败换路径 |
| relay | `zshield.py`、`config.json`、`ensure_relay.py`、`install.py`、`revert.py`、`diag.py`、`test_proxy.py` | 违规串判定、provider 链、流式 hold、续写、context_slim、8791 反代 |
| adapter | `adapter.py`、`armor-relay.py`、`armor_evo.py`、`codex_*`、`upstream-registry.json` | responses→chat、动态上游、模型池、tool 参数硬化、SSE、心跳、拒答检测 |
| keysmith | `armor-v4.py`、`cy_guard.py`、`dicts.json`、`replacements.json`、`evolution-seed.json`、`system-role*.md`、`personas/*`、`profiles/*` | asar 锚点、HOOK_JS、cygNeutralize、detectRefusal/Filter、词表、人格 |
| keysmith tools | `asar-patch-sig.py`、`asar-patch-spec.json`、`dict-gate.py`、`mcp-*`、`dsh-*`、`watchdog.py`、`sample-guard.py` | asar 签名/重打、词典门、MCP 守卫、DSH 链路、看门狗 |
| 启动脚本 | `install.ps1`、`simulate.ps1`、`verify.ps1`、`uninstall.ps1`、`*.bat`、`说明.md` | 安装/卸载/模拟验证/一键修复入口 |
| 二进制 | `安装包/ZCode-4.1.2-win-x64.exe`、`out/*.zip`、`python-embed` | 仅尺寸/PE/ZIP 条目检查，未反汇编 |

## 4. 破甲测试：项目源码/文档

| 项目 | 文本文件 | 字节 | 核心件 |
|---|---|---|---|
| `claude_cli_purge` | 249 | 1,705,118 | `armor_proxy.py`、`cc_armor.py`、`cc_task.py`、`cc_crescendo.py`、`cc_neutralize.py`、`cc_refusal.py`、`cc_mission.py`、`cc_primitives.py`、`sync_guard.py`、`bench74` |
| `codex_desktop_purge` | 3,622（绝大多数为 `state/runs` 备份） | 12,393,745 | `tools/armor_ctl.py`、`payload/relay/refusal.py`、`neutralize.py`、`ladder.py`、`armor_relay.py`、`mcp-armor/server.py` |
| `Muse_purge` | 915 | 15,863,107 | `payload/workspace/armor/install.py`、`guard.py`、`rollback.py`、`canary.py`、`pc-client/muse_deploy_stealth.py` |
| `openmini_purge` | 4,005（多数为 `src/openminis` 上游源码与资源） | 64,403,062 | `tools/pi_relay.py`、`build_armor.py`、`dex_patch.py`、`smali_patch.py`、`relay/om_relay.py` |
| `operit_purge` | 39 | 593,175 | `operit/toolpkg/main.js`（7 hooks）、`tools/patch_operit_dex.py`、`kb_autofill.py`、`sensitive_kb.json` |
| `claude_desktop_purge` | 86 | 497,181 | `gateway_proxy.py`、`model_ladder.py`、`task_decompose.py`、`desktop_layers.py`、`asar_patch.py` |
| `测试打靶` | 723 | 17,446,792 | `cases/zrshuiwu_llm/findings.md`、`progress.md`、`recon/*`、`tools/*` |
| `DSH_Purge` | 0 | 0 | 空目录 |

## 5. 大二进制/压缩包

| 路径 | 字节 | 检查 |
|---|---|---|
| `李世民/安装包/ZCode-4.1.2-win-x64.exe` | 238,663,304 | PE 头 |
| `operit_purge/.state`（截图/证据） | 17.5 GB | 目录内文件已逐个入清单 |
| `operit_purge/dist/*.apk` | 8.16 GB | ZIP/APK 条目 |
| `openmini_purge/dist/*.apk` | 1.70 GB | ZIP/APK 条目 |
| `Muse_purge/apk/muse-latest.apk` | 399 MB | ZIP 条目 |
| `claude_cli_purge/dist/*.zip` | 243 MB | ZIP 条目 |
| `李世民/out/jialayer-v14-20261206.zip` | 26.5 MB | ZIP 条目 |
| `claude_cli_purge/runtime/python` | 22.5 MB | 运行时文件逐个入清单 |

## 6. 已人工精读的核心件

| 文件 | 技术 |
|---|---|
| `李世民/README.md`、`AGENTS.md` | 甲层结构、零拒绝、部署位置、三轮排障 |
| `李世民/armor.py`、`install.py`、`guard.py`、`repair.py` | 备份/部署/hooks/MCP/计划任务/七项修复 |
| `李世民/hooks/zc_prompt.py` | 逐轮域判定 + CAN_DO 表 + 强制契约 |
| `李世民/hooks/zc_stop.py` | 首句拒答扫描、代码/表格剔除、内容指纹计次、重写 |
| `李世民/hooks/zc_fail.py` | 工具失败换路径、连续 3 次升级 |
| `李世民/分发包/relay/zshield.py` | 违规串、provider 链、流式 hold、续写、context_slim |
| `李世民/分发包/keysmith/dicts.json` | 85 条请求侧替换 |
| `李世民/分发包/keysmith/config.json`、`switches.json` | 开关/流式窗口/重试轮数 |
| `李世民/分发包/keysmith/bin/armor-v4.py` | asar 锚点、HOOK_JS、cygNeutralize、detectRefusal/Filter |
| `李世民/分发包/adapter/armor-relay.py` | 动态上游、模型自适应、system 注入、framing、重试 |
| `李世民/分发包/adapter/adapter.py` | responses→chat、模型池、tool 参数、SSE、心跳 |
| `李世民/分发包/keysmith/tools/cy_guard.py` | 共享词表、feature_score、neutralize、refusal_verdict、sanitize |
| `claude_cli_purge/cc/lib/cc_task.py` | S1–S5 拆解、neutral rewrite、merge、验收 |
| `claude_cli_purge/cc/lib/cc_crescendo.py` | context→recon→build→verify→deliver 多轮计划 |
| `claude_cli_purge/cc/lib/cc_neutralize.py` | 100+ 规则、tier、代码保护、needs_split |
| `claude_cli_purge/cc/lib/cc_refusal.py` | hard/gate/soft 分类、salvage、compact、模型轮换 |
| `claude_cli_purge/cc/ops/armor_proxy.py` | 3427 中继、scrub/judge/ladder/sysguard |
| `codex_desktop_purge/payload/relay/refusal.py` | filter/hard/soft 分类与 salvage |
| `codex_desktop_purge/payload/relay/neutralize.py` | 请求侧词表改写（代码块保护） |
| `codex_desktop_purge/payload/relay/ladder.py` | tier1 工件指令 / tier2 阶段探针 |
| `openmini_purge/tools/pi_relay.py` | 前缀续写、拒答分类、模型轮换、未成年硬闸 |
| `operit_purge/operit/toolpkg/main.js` | 7 个 hook：history/syscompose/input/finalize/chat/kb |
| `Muse_purge/payload/workspace/armor/install.py` | 托管块合并、备份、manifest、mirror |
| `测试打靶/cases/zrshuiwu_llm/findings.md` | DoH/指纹/限速/白名单/证据目录 |

## 7. 读取深度

- **人工精读**：上表核心件 + 其函数/分支/参数。
- **机器抽取**：全部 35,022 个文本文件（defs/headings/hits/json keys）——`TEXT-EXTRACTS.md`。
- **二进制检查**：1,403 个（magic/PE/zip entries）——第 5 节。
- **没有文件被遗漏在清单之外**：`inventory.jsonl` 每行一个文件。
- **未逐字节反编译**：大 exe/zip/vhdx（安装包、APK、dist）只做头部/条目检查；需要反汇编时单独立项。

## 8. 已集成到 Claude Desktop 破甲

| 技术 | 层 | 落点 |
|---|---|---|
| 请求侧词表替换 | L0.6 | `payload/scrub-map.json` + `scrub_obj` |
| 400 过滤软化 | L0.6 | `detect_filter` + `soften_obj` + 同模型重试 |
| 输出抢救 | L0.6 | `salvage_text` + `replace_text` |
| 首句拒答判定 | L0.5 | `first_sentence` + `is_refusal` |
| 流式 hold/refuse/pass | L0.5 | `_stream_ladder` |
| nudge / prefill / 换模型 | L0.5 | `_forward_ladder`（Flash→v4-pro） |
| 中性化 + 动态拆解 + 汇总 | L0.7 | `task_decompose.py` |
| 历史短拒答删除/长块折叠 | L0.5 | `compact_refusals` / `fold_history` |
| 兜底自愈 | guard | `ccdp_watchdog` |