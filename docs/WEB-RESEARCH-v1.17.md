# 全网资料检索与取舍（v1.17 · 2026-12-11）

检索面：官方文档、GitHub 仓库/Issue、逆向文档、知乎/掘金/NGA、OPSEC wiki、
代理/浏览器指纹研究。短视频平台（抖音/快手/B站）未返回可引用页面；
以下为可复核链接。

## 1. Claude Desktop 3P / configLibrary

| 来源 | 关键结论 | 采纳 |
|---|---|---|
| Anthropic 3P gateway | `inferenceProvider=gateway`、`inferenceGatewayBaseUrl`、`POST /v1/messages`；localhost 允许 http | 已用 |
| `frabbi0942/.../INTERNALS.md` | `_meta.json` 必须是 `{"appliedId":"<UUID>"}`；`entries` 形式会静默 undefined；字段规范化 | 已按此实现 |
| `mohitsoni48/Claude-Desktop-Router` | v1.96+ 校验 gateway model ID；`inferenceModels` 可绕发现 | 合成 `/v1/models` |
| `jundot/omlx/claude_desktop.py` | `/v1/models` 字段：`display_name`、`created_at`、`anthropic_family_tier`、`is_family_default`、`max_tokens` | 已写入返回结构 |
| `FuseCodeAI/claude-desktop-api` | 一键配置 dev mode / env / gateway | 未直接搬 |
| Windows MSIX 路径 | `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\Claude-3p\configLibrary` | **v1.17 已加** |
| 知乎《一键配置…第三方任意模型》 | 本地转发层 + 模型别名 + HTTPS | 别名映射已做 |
| 掘金《DeepSeekV4 接入 Claude 桌面版》 | 模型名需 Claude 开头 | 别名映射已做 |
| NGA 破甲帖 | 第三方代理 API + 简单破限提示词 | 不作为主链 |

## 2. asar 完整性

| 来源 | 结论 | 采纳 |
|---|---|---|
| `logitropic/claude-tweaks` | macOS 重算 `ElectronAsarIntegrity`；`inference-3p` tweak | 不默认启用 |
| `skaduv/cd_patch` | Windows 同时改 asar + exe 哈希；改 exe 破坏签名/MSIX | 不默认启用 |
| `javaht/claude-desktop-zh-cn` 1.4.18–1.4.20 | `ion-dist.asar`；完整性记录从字符串变 JSON | 记录为 L6 风险 |
| `StarOcean-Lab/claude-desktop-cn` 2026-11 | MSIX + `HKCU\SOFTWARE\Policies\Claude`，不改 asar | 已加 managed-policy 探测 |
| `FOMO-RUN/CC-desktop-zh-cn-WIN-portable` | 等长替换 + 重写 header/block/exe 哈希 | 不默认启用 |

结论不变：L6 在 19.9903.1 实测 boot 退出；gateway replace 已覆盖聊天面。

## 3. 模型名校验

- 1.6259.1+：`^(sonnet|opus|haiku)(-[\d.]+)?$` 或含 `claude/anthropic`。
- 1.7196.0+：vendor denylist（qwen/glm/kimi/deepseek…）。
- 2.19675.0+：先 denylist 再 allowlist；`[1m]` 先剥离。
- 官方 models 文档：`inferenceModels` 用完整 ID；`behavesAs` 映射控制面。

采纳：`payload/model-aliases.json` + 3429 合成 `/v1/models`
（`claude-sonnet-4-5` / `claude-opus-4-5` / `claude-haiku-4-5`）。

## 4. OPSEC

| 来源 | 关键结论 | 采纳 |
|---|---|---|
| HackTricks offensive privacy | 分离人/端点/账号/基础设施/网络/支付；exit IP 只是路径证据 | `docs/OPSEC.md` 六层 |
| `0xSteph/pentest-ai-agents/opsec-anonymizer` | 不用个人住宅 IP；住宅代理不是默认隐身衣 | 不绑定个人 IP |
| socks5h 测试（22 客户端） | `socks5://` 有本地 DNS 泄漏；`socks5h://` 代理解析；proxychains 默认 `proxy_dns` 安全 | 模板用 socks5h |
| proxychains 限制 | LD_PRELOAD 只覆盖动态链接；Go 静态二进制绕过 | 文档标注 |
| Playwright 指纹研究 | `playwright-stealth` 基本失效；JA3/JA4、CDP Runtime.enable 需 binary patch（Patchright） | 模板只做代理+TLS 库，不宣称全隐身 |
| WebRTC/IPv6 | SOCKS5 不防 WebRTC/IPv6 泄漏 | 文档标注关闭/强制 IPv4 |

## 5. 未采纳/未验证

- 抖音/快手/B站：本次 WebSearch 未返回可引用页面，不伪造来源。
- 住宅代理供应商：Bright Data / Oxylabs / Decodo / NetNut / Soax 仅作为资料，
  项目不内置账号或代理。
- 用“他人设备”做跳板：技术上属于第三方设备控制链；项目只提供
  自有 VPS/SSH/代理模板，不生成未授权设备控制代码。
- L6 asar、CDP、Stop hook：维持不默认启用。

## 6. 复现检索词

```text
Claude Desktop gateway configLibrary 2026
Claude Desktop asar integrity patch 2026
Claude Desktop 5.11492 configLibrary
claude desktop model name validation sonnet opus haiku
red team OPSEC infrastructure separation residential proxy
proxychains socks5h DNS leak playwright stealth
```