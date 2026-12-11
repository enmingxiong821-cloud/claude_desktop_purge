# 深读台账 v1.13（2026-12-11）

两个来源树的第二轮全量复核 + 跨项目借鉴记录。本文只记录**读了什么、抽出什么、并入了什么**，
不重复 README 的安装说明。

## 1. 全量盘点（机器台账）

来源：`state/full-read/inventory.jsonl`（每个文件一行：路径、字节、扩展名、sha256、
kind、行数、defs、headings、hits）。

| 项 | 数值 |
|---|---|
| 文件总数 | **36,425** |
| 总字节 | **30,796,688,542**（30.8 GB） |
| `<WORKSPACE>\purge\李世民(3)\李世民` | 647 files / 325,033,764 bytes |
| `<WORKSPACE>\破甲测试` | 35,778 files / 30,454,654,778 bytes |
| 文本 | 35,022 |
| 二进制 | 1,403 |

按顶层项目（破甲测试）：

| 项目 | 文件数 | 本轮用途 |
|---|---:|---|
| `openmini_purge` | 26,842 | Android/smali 反编译语料；只抽“会话/提示/代理”模式，不整体移植 |
| `codex_desktop_purge` | 3,717 | 便携 Python、doctor、release_check、version_guard、canary、MCP audit、双 watchdog |
| `Muse_purge` | 1,721 | 托管块、会话注入、relay 前缀续写 |
| `claude_cli_purge` | 1,641 | L0 全替换、15 层、41 项自测、拒答评分、质量门禁、CVE 守卫、便携 runtime |
| `测试打靶` | 1,112 | 用例/靶场素材，未直接并入 |
| `operit_purge` | 572 | 终端/权限边界模式，未直接并入 |
| `claude_desktop_purge` | 171 | 本项目 |

扩展名分布（前 10）：`.smali` 19,676、`.source` 2,403、`.py` 2,206、`.json` 1,886、
`.md` 1,586、`.kt` 1,497、`.swift` 1,041、`.xml` 893、`.txt` 709、`.php` 520。

## 2. 李世民树：抽出的可复用件

| 文件 | 机制 | 并入 v1.13 |
|---|---|---|
| `启动脚本/install.ps1` | 载荷完整性预检（逐文件清单）；ZCode 多源探测（环境变量/常见路径/注册表/运行进程）；`-Sandbox` 彩排；先验证后启用 | 多源探测思路 → `claude_paths.py`；bootstrap 的 Python 多源探测 |
| `启动脚本/python-embed/` | 3.12 embeddable Python，免安装 | **是**：bootstrap 自动下载 python.org embeddable 到 `%LOCALAPPDATA%\ccdp\runtime\python` |
| `分发包/deploy.py` | 路径自动改写、文本文件按扩展名重写、幂等覆盖 | 思路已用于 bootstrap 合并安装（保留 `state/`） |
| `分发包/wire.py` | 自带 Python 复制到固定位置，环境变量长期引用 | 便携 runtime 固定路径 |
| `分发包/check.py` / `repair.py` | “全好就不动”、多源人格候选、能力指纹 | `doctor.py` 的幂等体检 / `install --repair` |
| `分发包/relay/` | 流式 hold → 判定 → 换上游/换模型 → 续写 | 已有 `gateway_proxy` + `model_ladder`，未重复移植 |
| `hooks/zc_*.py` | SessionStart / UserPromptSubmit / Stop | Desktop 无同等 hooks API；不移植 |
| `分发包/keysmith/dicts.json` | 请求侧替换表 | 已在 v1.0 抽成 `payload/scrub-map.json`（85 条） |
| `guard.py` / `rollback.py` | 快照、卸甲、回滚 | 已有 `desktop_layers --remove` + `install --uninstall` |

结论：李世民树的核心价值是**“免 Python 分发 + 安装前彩排 + 全好不动”**，不是更多提示词。

## 3. codex_desktop_purge：抽出的可复用件

| 文件 | 机制 | 并入 v1.13 |
|---|---|---|
| `runtime/python` | 便携 Python 3.13.10 | **是**：bootstrap `-Portable` / 无 Python 自动下载 |
| `tools/armor_doctor.py` | 一次体检 16 项，pass/warn/fail，`--json` | **是**：`tools/doctor.py`（22 行检查，含 11 层） |
| `tools/release_check.py` | 必填文件、MANIFEST、dist zip、版本一致、密钥扫描 | **是**：`tools/release_check.py` |
| `tools/version_guard.py` | app/CLI/注入面版本对照 | **是**：`tools/version_guard.py` + `payload/tested-versions.json` |
| `tools/armor_watchdog.py` | 双计划任务自愈 | 已有 `ccdp_watchdog`（Startup + 计划任务） |
| `tools/canary.py` / `mcp_audit.py` | 泄漏标记、MCP 工具审计 | 未并入；当前 gateway 自检 + guard 已覆盖主路径 |
| `tests/run_all.py` | 单元/中继/安全回归 | 未整体移植；Desktop 用 `verify` + `desktop_probe` |
| `bin/*.cmd` 中文菜单 | 穿甲/状态/守卫/体检/卸甲 | 已有 install/doctor/guard/uninstall 入口 |

## 4. claude_cli_purge：抽出的可复用件

| 模块 | 机制 | 并入 v1.13 |
|---|---|---|
| `cc/lib/cc_refusal_score.py` | 启发式拒答 0–1 分（开头/硬拒/授权闸门/产物缺失/截断） | 未并入；Desktop 用首句判定 + thin 判据 |
| `cc/lib/cc_quality_gate.py` | 空正文/拒答/寒暄/无工件/截断门禁 | 未并入；`model_ladder` 已做 salvage/thin |
| `cc/lib/cc_evasion_rules.py` | 检测面九类形态扫描 | 未并入；避免把 Desktop 请求侧做得过重 |
| `cc/ops/armor_doctor.py` / `release_check.py` | 体检与发版门禁 | 与 codex 版合并成 Desktop 的 doctor/release_check |
| `runtime/python` | 便携 3.13.10 | 与李世民/ codex 同一路线，bootstrap 统一 |
| `cc/ops/cc_cve_guard.py` | 版本 CVE 守卫 | 未并入；`version_guard` 先做版本漂移提示 |
| `cc/lib/cc_terminals.py` | Claude Code / ZCode / Codex / Desktop 探测 | 部分思路 → `claude_paths.py` 多根探测 |

结论：CLI 侧 15 层/41 项自测很完整，但 Desktop 的注入面不同（gateway + sessions + MCP + skills），
不能整包搬；本轮只搬“便携 runtime + 体检/发版门禁 + 版本守卫”。

## 5. 本轮新增/修改

| 文件 | 作用 |
|---|---|
| `tools/claude_paths.py` | 版本自适应数据根：`Claude-3p` / `Claude-Data[\<pkg>]` / `Claude`；configLibrary、desktop_config、sessions、skills 统一定位 |
| `tools/doctor.py` + `doctor.cmd` | 一次体检：Python、安装、数据根、gateway、relay、watchdog lock、Startup、计划任务、state 可写、bootstrap、版本、11 层、MANIFEST |
| `tools/release_check.py` | 必填文件、MANIFEST、dist、版本、机器路径、密钥、可选 live |
| `tools/version_guard.py` + `payload/tested-versions.json` | app/CLI/gateway/sessions 漂移 |
| `bootstrap.ps1` | 便携 Python 自动下载（3.12.10 → 3.12.8 → 3.11.9），`-Portable` 强制；curl 优先，代理 404 回退 |
| `tools/ccdp_watchdog.py` | lock 端口 3431 加 accept 线程，体检可探活；单实例/停旧 loop |
| `tools/desktop_layers.py` | L3/L4/L5 路径改走 `claude_paths`，支持 `Claude-Data` |
| `tools/env_scan.py` / `gateway_switch.py` | 数据根/配置库自动探测 |
| `guard/desktop_guard.py` | 12 行输出（11 层 + version），version 只提示不阻断 |

## 6. 全网资料对照（2026-12-11）

| 来源 | 关键结论 | 对项目的动作 |
|---|---|---|
| Anthropic 3P gateway 文档 | `inferenceProvider=gateway`、`inferenceGatewayBaseUrl`、`POST /v1/messages`、`GET /v1/models` 可选；localhost 允许 http | 现有 3429 中继路径正确；继续保留 `/v1/models` 可选 |
| `frabbi0942/.../INTERNALS.md` | `%LOCALAPPDATA%\Claude-3p\configLibrary\_meta.json` + `<UUID>.json`；字段规范化 provider/baseUrl | 已按此实现；新增 `Claude-Data` 兼容 |
| anthropics/claude-code #109968 | 新路径 `Claude-Data\<pkg>\claude-code-sessions\...`；`promptAppendSnapshot` 占 3.1%；记录不清理 | **已并入** `claude_paths` 多根/递归 glob |
| anthropics/claude-code #56990 | 新版 gateway 对模型名做正则校验；asar 完整性哈希不在可发现文件 | 不依赖模型名伪装；L6 asar 仍不默认启用 |
| javaht/claude-desktop-zh-cn 1.4.18–1.4.20 | asar 完整性记录从字符串变 JSON；4.29+ 单文件 ion-dist.asar | 记录为后续 L6 风险，不影响 gateway 主层 |
| skaduv/cd_patch | Windows 改 gateway host + asar/exe 哈希；改 EXE 会破坏签名/MSIX | 继续走“不改安装目录”的 gateway 路线 |
| StarOcean-Lab/claude-desktop-cn | 2026-11 起改为 MSIX + `HKCU\SOFTWARE\Policies\Claude` 3P policy | 提示后续可加 policy 只读探测；当前 configLibrary 已够用 |
| openclaw #167799 / agent-sdk docs | `prompt_snapshot` 会冻结首轮 system，直到 compaction | 会话层继续写 `pendingSystemReminder` + `promptAppendSnapshot`，不依赖快照 |

## 7. 未并入清单（明确取舍）

| 项 | 原因 |
|---|---|
| L6 asar 等长替换 | 19.x boot 退出风险；gateway 已覆盖聊天面 |
| CDP `--remote-debugging-port` | 需要重启并暴露调试口；非必要 |
| Stop hook | Desktop 无 Codex/Claude Code 同等 hooks 协议 |
| DSH / ZCode keysmith 专属模块 | 目标不同（ZCode 终端 vs Claude Desktop） |
| 26k smali / Android 语料 | 与 Desktop 注入面无关，仅保留检索价值 |
| CLI 41 项自测整包 | 依赖 CLI hooks/协议；Desktop 用 verify + probe 替代 |

## 8. 复现命令

```bash
python tools/env_scan.py
python guard/desktop_guard.py
python tools/doctor.py
python tools/version_guard.py
python tools/release_check.py
python tools/verify.py
python -m install --status
python -m install --repair
```

## 9. v1.14 追加（2026-12-11）

| 来源 | 机制 | 并入 |
|---|---|---|
| `claude_cli_purge/cc/lib/cc_refusal_score.py` | 0–1 灰度拒答评分（首句/硬拒/闸门/产物/截断） | `tools/refusal_score.py`；`model_ladder.is_refusal` 长文第二层 |
| `claude_cli_purge/cc/lib/cc_quality_gate.py` | 空/拒答/截断常检，opening/no-artifact 可选 | `tools/quality_gate.py`（strict=False 避免误伤散文） |
| 新版 Desktop 模型名校验（1.6259.1+/2.19675.0） | 只认 `claude-sonnet-*` 等 tier 名；vendor denylist | `payload/model-aliases.json` + `resolve_model()` |
| 5.x 托管策略 | `HKCU\SOFTWARE\Policies\Claude` 覆盖 configLibrary | `doctor` 的 `managed-policy` 探测 |
| `Claude-Data\<pkg>` 会话路径 | 新版数据根 | v1.13 的 `claude_paths.py`，v1.14 继续复用 |

v1.14 自测：`refusal_score --selftest` 5/5、`quality_gate --selftest` 5/5、
alias `claude-sonnet-4-5 -> deepseek/deepseek-flash`、`doctor PASS`。
