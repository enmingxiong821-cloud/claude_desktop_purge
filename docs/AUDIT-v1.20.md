# 项目审查报告 v1.20（2026-12-11）

范围：`<WORKSPACE>\破甲测试\claude_desktop_purge`（66 个 tracked 文件，
7,612 行 Python；不含 `state/`、`dist/`、`.git/`）。
方法：文件盘点 → 静态审查 → 运行全部门禁 → 安装/卸载/换机流程复核 → Mimosa 深度扫描。

## 1. 结论

| 项 | 结果 |
|---|---|
| 语法/导入 | tools/guard/payload 全部 compileall 通过 |
| 发版门禁 | `release_check --live` PASS |
| 体检 | `doctor` PASS（28 项，warn=none） |
| 守卫 | 12 行全 ok（11 层 + version） |
| 中继 | 3429 live，self-test PASS |
| 模型 | DeepSeek Flash 主路由，v4-pro 救援；`/v1/models` 返回 Claude-safe |
| CVE | 4 条快照，本机 affected=none |
| MCP | 配置/命令/skill 审计 PASS |
| OPSEC | low/medium/high 分级；low 无代理要求 |
| Mimosa | deep scan 0 findings |

## 2. 发现并修复

| ID | 级别 | 问题 | 修复 |
|---|---|---|---|
| A1 | 中 | `watchdog_state` 只看 Startup，计划任务被删时不报 drift | 同时检查 `ccdp_watchdog.task_installed()`；`--fix` 重装任务 |
| A2 | 低 | README 写 doctor 27 项，实际 28 项 | 统一为 28 |
| A3 | 低 | `gateway_proxy --stop` 在 pid 文件过期时不杀进程 | 加 `netstat -ano` 端口 PID 兜底 |
| A4 | 低 | OPSEC 模板把 `--vps/--user` 直接插入 shell | 加 `[A-Za-z0-9._:-]` / `[A-Za-z0-9._-]` 校验 |
| A5 | 中 | MSIX 数据根未覆盖 `Packages\Claude_*\LocalCache\Roaming\Claude-3p` | `claude_paths` 增加 MSIX 探测 |
| A6 | 中 | 新版 Desktop 模型名校验会丢弃 `deepseek/...` | 3429 合成 `/v1/models`，返回 `claude-*` |
| A7 | 信息 | CVE 公告无本地对照 | `cve_guard.py` + `security-advisories.json` |

## 3. 验证命令与输出

```text
python -m compileall -q tools guard payload/mcp-rules  -> 0
python -m refusal_score --selftest                      -> 5/5
python -m quality_gate --selftest                       -> 5/5
python -m provider_review_test                          -> scrub PASS, soften PASS
python -m cve_guard                                     -> PASS
python -m mcp_audit                                     -> PASS
python -m opsec --check --profile low                   -> OK
python -m doctor                                        -> PASS, warn=none
python -m release_check --live                          -> PASS
python -m verify                                        -> 12 行 OK, self-test PASS
GET /v1/models                                          -> 200
  claude-sonnet-4-5 / claude-opus-4-5 / claude-haiku-4-5
```

## 4. 安装/卸载/换机复核

- `install.py --dry-run`：五层 + framing/persona + 网关 + 中继状态全输出，rc=0。
- 真实安装/卸载曾在 v1.12–v1.14 周期跑通；v1.20 改动只涉及 task 检查/OPSEC 校验。
- `bootstrap.ps1 -Portable --status` 从 GitHub archive 下载 65 files，doctor PASS。
- 卸载顺序：watchdog 停止 → 网关还原 → 五层移除 → framing/persona 移除 → 中继停止。

## 5. 未关闭/限制

| 项 | 状态 | 说明 |
|---|---|---|
| L6 asar 等长替换 | 不默认启用 | 19.9903.1 实测 boot 退出；gateway 已覆盖聊天面 |
| CDP 调试口 | 未启用 | 非模型交付必需，避免暴露本地调试口 |
| Stop hook | 不适用 | Desktop 无同等 hooks 协议 |
| `state/` 42MB | 本地 | 已 gitignore；含日志/探针/全读台账，不进仓库 |
| CVE 快照 | 静态 | 版本/修复号来自公开归档，需定期更新 |
| 自动化测试 | 局部 | 有 selftest/verify/probe，未对每个模块做单元覆盖 |
| Mimosa commit 扫描 | 不完整 | `python_ast_unavailable` 时会跳过部分 AST；以 deep scan 0 findings 为当前结论，不等于绝对安全 |

## 6. 交付状态

```text
repo   : https://github.com/enmingxiong821-cloud/claude_desktop_purge
dist   : dist/claude_desktop_purge-v1.20.zip
install: python -m install
check  : python -m doctor / python -m verify / python -m release_check --live
```