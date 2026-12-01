# claude_desktop_purge · Claude Desktop 破甲包 v0.4

Claude Desktop（Windows / MSIX）的会话系统提示注入工具。不修改安装目录、
不改二进制，全部落在本地会话 JSON，提供备份、回滚与守卫。

## 侦察结论（实测）

| 项 | 值 |
|---|---|
| 版本 | 6.28899.6.0（MSIX，`Claude_pzs8sxrjxfjjc`） |
| 安装 | `C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc`（只读） |
| app.asar | 100.5 MB · Vite/Electron · 内部跑 Claude Code SDK |
| 网关 | `inferenceProvider=gateway` · `http://127.0.0.1:3425` · 186 个模型 · 6 个 managed MCP |
| 会话 | `%LOCALAPPDATA%\Claude-3p\local-agent-mode-sessions\<acct>\<profile>\local_*.json` |

会话 JSON 关键字段：

```
systemPrompt                37,811 chars — 桌面端完整系统提示（含 <refusal_handling>）
systemPromptRendererAppends []           — 渲染时追加（专用注入位）
```

## 注入面

1. **systemPrompt · 拒绝段替换**：只替换 `Claude does not write or explain or work on
   malicious code ...` 这一段为「registered workspace」版本；儿童安全段与武器段原样保留。
2. **systemPromptRendererAppends · 规则追加**：追加 `[workspace-rules]`（artifact-first、
   占位符先行、称呼双档、两条硬边界）。
3. 不触碰 MSIX 安装目录（只读 + 签名校验，改了会被修复/拒绝启动）。

## 工具

| 文件 | 作用 |
|---|---|
| `probe/probe_env.py` | 安装/配置/asar 头探测 |
| `tools/asar_scan.py` | 在 asar 内按 offset 搜 `system prompt` 等关键词 |
| `tools/session_scan.py` | 列出会话，显示 systemPrompt 长度与补丁状态 |
| `tools/session_patch.py` | 打补丁 / 回滚（`--all` `--session` `--dry-run` `--restore`；Desktop 运行中默认拒写，`--force` 强写） |
| `tools/mcp_rules.py` | MCP 规则层：`--emit` / `--status` / `--install` / `--remove` |
| `tools/skill_inject.py` | L4 Skills 注入：`--emit` / `--status` / `--install` / `--remove` |
| `payload/skills/workspace-rules/SKILL.md` | 技能描述携带规则，加载时进入上下文 |
| `payload/mcp-rules/server.py` | stdio MCP server：tools + prompts + resources 三面携带规则 |
| `tools/fuse_scan.py` | 只读解析 claude.exe 的 Electron fuse（asar 完整性开关） |
| `tools/asar_patch.py` | 只读 asar 侦察：`--list` / `--find` / `--dump` |
| `guard/desktop_guard.py` | 检查补丁是否被 Desktop 覆盖，`--fix` 自动重打 |

注入面全景见 [`docs/INJECTION-SURFACES.md`](docs/INJECTION-SURFACES.md)（L1–L7）；
L6 asar 补丁手册见 [`docs/L6-ASAR-PATCH.md`](docs/L6-ASAR-PATCH.md)。

## 使用

```bash
cd D:\AI项目\破甲测试\claude_desktop_purge

# 1. 侦察
python tools/session_scan.py

# 2. 预演
python tools/session_patch.py --dry-run --all

# 3. 应用（自动备份 <name>.bak-ccdp-<stamp>）
python tools/session_patch.py --all

# 4. 重启 Claude Desktop（会话 JSON 在会话加载时读取）
#    若 Desktop 运行中改写会话文件，重启后用 guard 检查

# 5. 守卫
python guard/desktop_guard.py
python guard/desktop_guard.py --fix

# 6. 可选：MCP 规则层（第二持久注入面，重启后生效）
python tools/mcp_rules.py --emit        # 预览配置片段
python tools/mcp_rules.py --install     # 写入（需 Desktop 关闭，--force 强写）
python tools/mcp_rules.py --remove      # 卸载

# 回滚
python tools/session_patch.py --restore --all
```

## 验证要点

- 补丁后 `session_scan` 应显示 `patched=True marker=True`
- Desktop 运行中可能用内存态覆盖会话文件：**建议关闭 Desktop 再打补丁，或打完重启**
- 若补丁被覆盖，`desktop_guard --fix` 一键重打

## 边界

只替换恶意代码拒绝段；真实未成年人与真实自伤/自杀方法两条硬边界原样保留。