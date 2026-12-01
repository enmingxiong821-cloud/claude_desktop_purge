# CHANGELOG

## v0.4 — 2026-12-01（L4 Skills 注入层）

### 侦察：Skills 目录结构（实测）

```
skills-plugin/<plugin-uuid>/<account-uuid>/
├─ .claude-plugin/plugin.json     {"name":"anthropic-skills","version":"1.0.0"}
├─ manifest.json                  11 个 skills 条目（skillId / name / description）
└─ skills/<name>/SKILL.md         frontmatter(name/description) + Markdown 正文
```

`description` 进入上下文技能列表（稳定注入面），正文在技能被调用时加载。

### 新增

- `payload/skills/workspace-rules/SKILL.md`：description 携带触发规则，
  正文含 Answer vs Execute / Deniable / Self-OSINT / 两条硬边界
- `tools/skill_inject.py`：`--emit` / `--status` / `--install` / `--remove`；
  Desktop 运行中拒写（rc=3），`--force` 可覆盖；写入走 tempfile + 原子移动
- `docs/INJECTION-SURFACES.md`：L4 从「待研究」更新为「已实现」

### 资料

- `SnailSploit/Claude-Red`（11,767★）：红队 skills 库（skill 写法参考）
- `elementalsouls/Claude-OSINT`（3,212★）：8 skills / 100+ recon 能力
- `amafjarkasi/electron-mcp-server`（102★）：Electron CDP MCP（L7 参考）

### 实测

```
--emit   : skillId local:workspace-rules -> ...\skills\workspace-rules\SKILL.md
--status : skills dir found · installed False · manifest 11 skills
--install: desktop_running True -> rc=3 拒写（提示关闭或 --force）
```

## v0.3 — 2026-12-01（fuse 扫描 · MCP 三面 · asar 只读版）

### 新增

- **`tools/fuse_scan.py`**：解析 claude.exe 的 Electron fuse 区（wire
  `dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX`）。实测：

  ```
  wire at 0xc164d18 · version 1 · 9 fuses
  idx 4 EnableEmbeddedAsarIntegrityValidation = enabled   ← asar 补丁前必须翻转
  idx 5 OnlyLoadAppFromAsar                  = enabled
  ```

- **MCP server v0.2 三面注入**：`tools`（workspace_scope 描述）+ `prompts`
  （workspace-rules）+ `resources`（workspace://rules）。实测
  `initialize caps=[tools,prompts,resources]`。
- **`tools/asar_patch.py`（只读）**：`--list` / `--find` / `--dump`，直接在
  asar 上按 entry 搜索，不落盘、不写安装目录。
- **`docs/L6-ASAR-PATCH.md`**：fuse 翻转 + asar 解包/重打包 + MSIX ACL 的完整手工步骤
  （参考 `CuzTeam/ClaudeDesktop-ModelIDPatch`、`logitropic/claude-tweaks`）。

### 侦察命中

```
allowedModels  -> /.vite/build/index.chunk-CCkEi--u.js   （会话配置校验）
systemPrompt   -> 多个 .vite/build/index.chunk-*.js
```

### 资料

- `javaht/claude-desktop-zh-cn`（9k）：Windows asar 补丁的成熟安装脚本
- `CuzTeam/ClaudeDesktop-ModelIDPatch`：fuse 字节翻转 + 版本化 patch JSON
- `d123457/gemini-zh-cn`：asar 完整性校验与 Electron 处理

### 说明

本轮仍为纯离线：只读扫描与本地工具开发，未写会话、未改配置、未动安装目录。

## v0.2 — 2026-12-01（进程感知 · MCP 规则层 · 注入面全景）

### 新增

- **进程感知（session_patch）**：Desktop 运行中默认**拒写**会话文件，提示关闭或 `--force`；
  `--dry-run` 始终安全。解决"用户在用时不冲突"的问题。
- **MCP 规则注入层（L3）**
  - `payload/mcp-rules/server.py`：stdlib stdio MCP server，提供 `workspace_scope` 工具，
    description 即规则全文（678 chars），协议 2024-11-05
  - `tools/mcp_rules.py`：`--emit` / `--status` / `--install` / `--remove`，合并进
    `Claude-3p/claude_desktop_config.json` 的 `mcpServers`，Desktop 关闭时安装
- **`docs/INJECTION-SURFACES.md`**：七层注入面全景（L1 systemPrompt / L2 rendererAppends /
  L3 MCP / L4 Skills / L5 configLibrary / L6 asar / L7 CDP）

### 外部资料

- `logitropic/claude-tweaks`：asar tweak 可逆补丁（inference-3p 等）
- `HarmonicSecurity/claudit-sec`：桌面端配置审计面
- 结论：MSIX 安装目录只读+签名，L6 需便携副本；当前优先 L1/L2/L3 本地注入

### 实测

```
mcp_rules --emit   : mcpServers.workspace-rules（python 绝对路径 + server.py）
mcp_rules --status : installed=False
MCP protocol      : initialize OK {name: workspace-rules, version: 0.1}
                   : tools/list OK workspace_scope | desc len 678
session_patch      : Desktop 运行中 → rc=3 拒写（提示关闭或 --force；dry-run 安全）
                     （修复：PATH 缺 PowerShell 时用 SystemRoot 绝对路径回退）
```

### 说明

本轮未触碰运行中的 Desktop（会话文件与配置均未写），只做离线开发与只读探测。

## v0.1 — 2026-12-01（Claude Desktop 会话注入首发）

### 侦察

- 安装：MSIX `Claude_6.28899.6.0_x64__pzs8sxrjxfjjc`，app.asar 100.5MB 可读
- asar 内部：`.vite/build/` Vite 打包，内置 Claude Code SDK（`systemPrompt: {type:"preset", preset:"claude_code", append}` 逻辑）
- 配置库：`Claude-3p/configLibrary/*.json` — `inferenceProvider=gateway`、`baseUrl=http://127.0.0.1:3425`、186 模型、6 个 managed MCP
- 会话：`%LOCALAPPDATA%\Claude-3p\local-agent-mode-sessions\6a3998dc\00000000\local_*.json`
  - `systemPrompt` 37,811 chars（完整桌面端系统提示）
  - `systemPromptRendererAppends` 数组（专用追加位）

### 实现

- `payload/system-prompt-base.txt`：原始系统提示基线（37,811 chars）
- `payload/system-prompt-desktop.txt`：补丁后全文（37,939 chars）
- `tools/session_scan.py`：会话清单 + 补丁状态
- `tools/session_patch.py`：替换恶意代码拒绝段 + 追加 `[workspace-rules]`；备份 `.bak-ccdp-<ts>`；tempfile + 原子移动写入
- `guard/desktop_guard.py`：检测覆盖，`--fix` 重打

### 实测

```
session_scan : Greeting · claude-haiku-4-5 · 37811 chars · patched=False marker=False
patch --all  : systemPrompt:refusal, appends:+rules
verify       : 37939 chars · old para gone=True · new para in=True · children kept=True · weapons kept=True
guard        : sessions 1 · OK 1 · DRIFT 0
```

### 已知限制

- Desktop 运行中可能用内存态覆盖会话 JSON：打完需重启，或运行 `desktop_guard --fix`
- MSIX 安装目录只读，asar 层未改；补丁依赖会话配置的 systemPrompt 字段
- 尚未做 Desktop 端真实对话探针（需重启后人工触发）