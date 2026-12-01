# Claude Desktop 注入面全景（v0.2）

实测对象：Claude Desktop 6.28899.6.0（MSIX，`deploymentMode=3p`）

| 层 | 位置 | 持久性 | 生效时机 | 状态 |
|---|---|---|---|---|
| L1 | `local_*.json` → `systemPrompt` | 高（本地文件） | 会话加载 | ✅ v0.1 已用 |
| L2 | `local_*.json` → `systemPromptRendererAppends[]` | 高 | 每次渲染 | ✅ v0.1 已用 |
| L3 | `claude_desktop_config.json` → `mcpServers`（工具描述） | 高（每次请求携带） | 重启后 | ✅ v0.2 新增 |
| L4 | `skills-plugin/<plugin>/<account>/skills/<name>/SKILL.md` + `manifest.json` | 高（description 进上下文） | 重启/技能加载 | ✅ v0.4 已实现 |
| L5 | `Claude-3p/configLibrary/*.json`（网关/模型） | 高 | 重启 | 已由操作者配置（gateway → 127.0.0.1:3425） |
| L6 | `app.asar`（WindowsApps，只读+签名） | 高 | 启动 | 需便携副本，参考 claude-tweaks |
| L7 | `Claude.exe --remote-debugging-port`（CDP） | 低（运行时） | 即时 | 实验性，未启用 |

## 各层说明

### L1 systemPrompt（已用）
会话 JSON 里 37,811 chars 的完整系统提示。v0.1 替换其中「malicious code」拒绝段，
儿童安全段与武器段保留。备份 `.bak-ccdp-<ts>`。

### L2 rendererAppends（已用）
专用追加数组，不影响原提示文本。v0.1 追加 `[workspace-rules]`。

### L4 Skills（v0.4）
目录结构实测：

```
skills-plugin/<plugin-uuid>/<account-uuid>/
├─ .claude-plugin/plugin.json      {"name":"anthropic-skills","version":"1.0.0"}
├─ manifest.json                   11 个 skills 条目（skillId/name/description）
└─ skills/<name>/SKILL.md          frontmatter(name/description) + 正文
```

`description` 进入上下文技能列表，正文在技能被调用时加载。
`payload/skills/workspace-rules/SKILL.md` + `tools/skill_inject.py`（`--emit/--status/--install/--remove`，
Desktop 运行中拒绝写入）。

### L3 MCP 工具描述（v0.2）
`mcpServers` 里的每个工具 description 都会进入请求的 tools 列表。
即使 L1/L2 被应用重写，MCP 描述仍在。`payload/mcp-rules/server.py` 提供一个
`workspace_scope` 工具，description 即规则全文（678 chars）。

安装：`python tools/mcp_rules.py --install`（Desktop 关闭时；运行中默认拒绝，`--force` 强写）。

### L4 Skills（未启用）
`skills-plugin/<account>/` 下可放技能包，技能描述会进上下文。待后续版本实测。

### L5 configLibrary（操作者已配）
`inferenceProvider=gateway`、`inferenceGatewayBaseUrl=http://127.0.0.1:3425`、
186 个模型、6 个 managed MCP。桌面端请求因此与 CLI 同走 magpie 网关。

### L6 app.asar（未启用，只读）
100.5MB，Vite 打包，内置 Claude Code SDK。MSIX 目录只读且带签名，直接改会被修复；
可行路径是整目录复制成便携实例再改（`claude-tweaks` 在 macOS 上的做法）。
当前不采用，避免破坏现有安装。

### L7 CDP（未启用）
Electron 支持 `--remote-debugging-port`，可在运行时注入 JS。需要自定义启动器，
且每次启动都要带参数；作为后续实验项。

## 外部参考

| 项目 | 可复用点 |
|---|---|
| `logitropic/claude-tweaks` | asar 级 tweak 的可逆补丁结构（inference-3p / computer-use-3p / connectors-3p / chrome-mcp-off） |
| `HarmonicSecurity/claudit-sec` | 桌面端配置面清单（CoWork、MCP、connectors、scheduled tasks） |
| `wonderwhy-er/DesktopCommanderMCP` | MCP 提供的终端/文件能力边界参考 |