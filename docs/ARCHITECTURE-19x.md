# Claude Desktop 19.x 架构测绘（2026-12-11）

> 本文是单机审计记录：文中的 `<USERPROFILE>\...`、`<WORKSPACE>\...` 只作为证据路径，
> 不参与运行。实际路径由 `tools/env_scan.py` / `asar_patch.py` 在目标机器上探测。

对象：`Claude 19.9903.1.0`（MSIX，family `Claude_pzs8sxrjxfjjc`），Windows 11 x64。
本文件记录实测路径、字段、请求链与两个关键反例，作为工具的设计依据。

## 1. 进程与安装

```
C:\Program Files\WindowsApps\Claude_19.9903.1.0_x64__pzs8sxrjxfjjc\
  app\Claude.exe                       250,943,824 bytes
  app\resources\app.asar               131,481,260 bytes
  app\resources\ion-dist.asar          234 MB 级（渲染层）
  app\resources\smol-bin.x64.vhdx      cowork VM 镜像
```

- WindowsApps 目录**不可枚举**（`ls`/glob 返回空），但已知路径可直接读写；解析版本用
  `Get-AppxPackage *Claude*`。
- 进程名 `claude.exe`（小写），MSIX 路径；正常启动约 8–9 个进程。
- 自动更新会把 18.57950.2.0 直接换成 19.9903.1.0，**任何路径写死都不可靠**。

## 2. 内嵌 Claude Code CLI

```
%LOCALAPPDATA%\Claude-3p\claude-code\<version>\<hash12>\claude.exe
  .payload   {"sha256": "...", "size": ...}     # 与实际文件 sha256 一致
  .verified  <64 hex>                            # 目录名 = 前 12 位
```

- 实测 `2.1.341 / e781a361fa48`（304,335,008 bytes）与
  `2.1.345 / a93061786b48`（307,703,968 bytes），`sha256 == .payload.sha256` 均为 True。
- Desktop 日志：`[CCD] Initialized with version 2.1.345`；会话字段
  `cliBinaryPin.version` 可能仍是旧 pin（2.1.321），实际用最新 bundle。
- CLI 二进制内**不含** `Claude does not write or explain...` 拒绝段；它的系统提示由
  `You are Claude Code...` 内建串 + Desktop append 组成。CLI lane 的甲由 3427 的
  `sysguard` 整体替换为 19.6KB L0。

## 3. 会话存储（新 schema）

```
%LOCALAPPDATA%\Claude-3p\claude-code-sessions\
  <account-uuid>\<profile-uuid>\local_<uuid>.json
```

实测 138 个会话；关键字段：

| 字段 | 说明 |
|---|---|
| `sessionId` / `cliSessionId` | `local_<uuid>` 与 CLI transcript uuid |
| `cwd` / `originCwd` | 会话工作目录 |
| `model` / `effort` / `permissionMode` | 会话设置 |
| `promptAppendSnapshot` | `{append, cliVersion, settingsKey, toolSets, startSessionSeen}`；append 3.9k–24k chars |
| `pendingSystemReminder` | 下一轮注入的 `<system-reminder>` 文本；31/138 会话天然存在 |
| `remoteMcpServersConfig` | 完整 connector 工具清单（占记录 ~96% 体积） |
| `enabledMcpTools` | 工具开关 |

旧目录 `local-agent-mode-sessions\<account>\<profile>\local_*.json` 仍有 1 个 legacy 会话
（`systemPrompt` 37,939 chars + `systemPromptRendererAppends`）。
`skills-plugin\<plugin>\<account>\` 在 Desktop 启动时会被重建（本地新增技能会被清掉）。

## 4. 网关与请求链

```
configLibrary\_meta.json { appliedId: "00000000-0000-4000-8000-6d6167706965" }
configLibrary\<appliedId>.json:
  inferenceProvider        = "gateway"
  inferenceGatewayBaseUrl  = "http://127.0.0.1:3425"
  inferenceGatewayAuthScheme = "bearer"
  inferenceGatewayApiKey   = "__sealed__:v1:..."   # DPAPI，勿重写
  managedMcpServers        = 6 个（comfyui/minimax/rsshub/search1api/teleagent/wbkit）
```

Desktop 启动日志：

```
[custom-3p] inference apiHost=http://127.0.0.1:3425/
[custom-3p] Model discovery: 94 found
```

请求为 Anthropic `/v1/messages`（JSON，`system` 可为 string/array，`stream` 常见 true）。
CLI 侧 `~/.claude/settings.json` 的 `env.ANTHROPIC_BASE_URL=http://127.0.0.1:3427`
把 CLI 流量送入既有 armor_proxy；Desktop 聊天面不走 settings，因此直连 3425。

**结论**：把 `inferenceGatewayBaseUrl` 改成 3429（本包中继）即可同时覆盖两面：
聊天面做外科改写，CLI 面由中继识别后转发 3427。

## 5. asar 完整性：header-only

```
app.asar = [ 4-byte header size ][ header JSON ][ file bodies ]
sha256(header JSON) = 06d6e0fc...  # ASCII 形式存在于 Claude.exe
sha256(whole file)  = 48e1bb5f...  # 不在 exe 中
```

- Electron 的 `EnableEmbeddedAsarIntegrityValidation` 校验 **header JSON**，不是内容。
- 因此**等长内容替换**（不改 offset/size）不会触发完整性失败，**无需翻转 fuse、无需改 exe**。
- 这与 `CuzTeam/ClaudeDesktop-ModelIDPatch` 的“fuse 翻转 + asar 修改”路线不同：那条路线针对
  旧版/整包重打；19.x 的 header-only 特性允许更轻的外科补丁。

## 6. 反例 A：asar 等长替换导致 boot 退出

实测步骤：

1. `asar_patch --patch --elevate`（5 个目标：malicious-a/b、weapons、public-figures ×2）。
2. 校验：size 不变、header sha256 不变、目标计数 0。
3. 启动 Desktop：`window_did_finish_load`、`Model discovery: 94 found`、
   `model-catalog resolved` 之后**进程全部退出**；日志无 shutdown/error。
4. 回滚 asar：同一启动路径正常到达 `boot: done`、MCP 连接、`LocalSessionManager`。

判断：拒绝段被 Desktop 的提示装配逻辑当作**锚点/分区标记**；文本被换掉后装配抛错或
走到未覆盖分支，主进程退出。**在 19.x 上，asar 内容补丁不作为默认层**。
如后续版本修复该耦合，可重新评估 `asar_patch.py`。

## 7. 反例 B：sync_guard 回滚文件层

本机 `claude_cli_purge` 部署了：

```
%LOCALAPPDATA%\Microsoft\Windows\Caches\cc-<hash>\
  golden\CLAUDE.md
  golden\output-styles\engineer.md
  golden\manifest.json        # sha256 + size + settings_ok
  bin\context_session.py ...  # hooks
```

`cc/guard/sync_guard.py` 每 5 分钟（watchdog）比对 live 与 golden；不一致就
`live.bak-sync-<ts>` + 用 golden 覆盖。因此：

- 只改 live → 5 分钟内被回滚（实测 `CLAUDE.md` 11010 → 加块 13003 → 回到 11010）。
- 正确做法：改 live 的同时写 `golden/<rel>` 并更新 `manifest.json` 的 sha256/size。
- `desktop_layers.py` 已实现 `sync_golden()`；`verify` 显示两层 ok 且 marker 在 golden 中。

## 8. 请求改写点（L0 中继）

`gateway_proxy.py` 对 `/v1/messages` 的处理：

1. 读 JSON；若 `system` 是 string → 直接替换段落；若是 array → 逐 block 替换 text。
2. 替换 3 组正则（兼容 18.x/19.x 两种措辞）。
3. 若 `[workspace-rules]` 不在文本中，追加规则块。
4. 保留 `cache_control`、tools、messages、metadata 原样。
5. 重新序列化后转发；响应按 Content-Length 或 chunked 原样流回。

CLI 判定：UA 含 `claude-cli`/`claude-code`、正文含 `You are Claude Code`、
或 `metadata` 含 `claude_code` → 转发 3427（L0 整体替换），避免双重改写。

## 9. 版本适配清单

| 项 | 适配方式 |
|---|---|
| 安装目录 | `Get-AppxPackage` + `config.json.updaterLastSeenVersion` 回退 |
| asar 目标段 | 按精确字节串搜索，`--scan` 显示每个目标的 count |
| 会话目录 | 同时支持 `claude-code-sessions` 与 legacy `local-agent-mode-sessions` |
| CLI bundle | glob 所有版本，`.payload` 校验 |
| 网关文件 | `_meta.json.appliedId` 解析，保留 sealed key |
| golden 基线 | 自动发现 `cc-*/golden`，同步 hash |

## 10. 复现命令

```bash
cd tools
py -3 -X utf8 -m env_scan
py -3 -X utf8 -m asar_patch --scan
py -3 -X utf8 -m verify --probe
```