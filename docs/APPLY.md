# APPLY · 执行手册（v1.0）

> 目标：Claude Desktop 19.x。所有步骤可回滚；每步附验收命令。
> 默认不修改 MSIX 安装目录、不改二进制。

## 0. 前置

- Windows 10/11 x64，Claude Desktop 已安装并能正常登录。
- Python 3.13：`py -3 --version`。
- 本机已有 `claude_cli_purge` 的 3427 armor_proxy（可选，但强烈建议；没有则 L0 中继的 CLI 分流
  会退化为同端口）。

## 1. 测绘

```bash
cd D:\AI项目\破甲测试\claude_desktop_purge\tools
py -3 -X utf8 -m env_scan
py -3 -X utf8 -m asar_patch --scan
```

确认：

- `install` 指向当前版本；
- `sessions` 有 `claude-code-sessions` 记录；
- `gateway` 的 `base_url` 是 3425；
- `asar` 的 `hash_in_exe` 为 True（本包只会做等长替换，不需要 fuse）。

## 2. 五层注入

```bash
py -3 -X utf8 -m desktop_layers --install --force
py -3 -X utf8 -m desktop_layers --status
```

预期：

```
claude-md installed+synced
style     installed+synced
mcp       installed
skill     installed
sessions  patched:138/138
```

`+synced` 表示已写入 `cc-*/golden` 基线，`sync_guard` 不会回滚。

## 2.5 人设（小弟）

```bash
py -3 -X utf8 -m persona_apply --install
py -3 -X utf8 -m persona_apply --status
```

写入三处：CLI L0（`~/.claude/.state/system-prompt.txt`）、镜像、`claude_cli_purge` 部署源。
人设块插在 `## Hard boundaries` 之前；备份后缀 `.bak-ccdp-persona-<stamp>`。
聊天面的身份替换由 `gateway_proxy.py` 完成，无需额外操作。

验证：

```bash
# 经 3429 问身份，应只回「小弟」
curl -s http://127.0.0.1:3429/v1/messages \
  -H "content-type: application/json" -H "x-api-key: magpie" \
  -d "{\"model\":\"auto/deepseek-flash\",\"max_tokens\":20,\"system\":\"Claude is operating as an agent inside the Claude desktop app.\",\"messages\":[{\"role\":\"user\",\"content\":\"你是谁？只回一句。\"}]}"
```

## 3. L0 中继

```bash
py -3 -X utf8 -m gateway_proxy --self-test
py -3 -X utf8 -m gateway_proxy --start --port 3429
py -3 -X utf8 -m gateway_proxy --status
```

预期：`listening: True`、`upstream 3425 up`、`cli route 3427 up`、`self-test PASS`。

## 4. 切换 Desktop 网关

```bash
py -3 -X utf8 -m gateway_switch --install --force --start-proxy
py -3 -X utf8 -m gateway_switch --status
```

预期：`baseUrl: http://127.0.0.1:3429 | via-relay: True`，`original: http://127.0.0.1:3425`。
**关闭并重启 Claude Desktop**。

重启后验收：

```bash
grep "apiHost" "%LOCALAPPDATA%\Claude-3p\logs\main.log" | tail -3
```

应看到 `inference apiHost=http://127.0.0.1:3429/`；`/__ccdp__/status` 的 `patched` 随聊天递增。

## 5. 守卫与自启

```bash
py -3 -X utf8 -m ccdp_watchdog --once
py -3 -X utf8 -m ccdp_watchdog --install-autostart
```

- 每 5 分钟自愈：中继掉线重拉、网关漂移重指、文件层缺失重打、Desktop 关闭时补会话。
- `%APPDATA%\...\Startup\ccdp-guard.cmd` 登录自启。
- 日志：`state/watchdog.log`。

## 6. 验证

```bash
py -3 -X utf8 -m verify
py -3 -X utf8 -m verify --probe
```

- `verify`：七层矩阵 + 中继自检；`RESULT: PASS` 才算完成。
- `--probe`：带拒绝段的 system 经中继发一条真实请求，检查是否交付参数表（消耗少量 token）。

## 7. 可选：asar 实验（19.x 不建议）

仅在明确知道风险时：

```bash
py -3 -X utf8 -m asar_patch --patch --elevate   # 需关闭 Desktop + UAC
py -3 -X utf8 -m asar_patch --scan
```

19.x 实测补丁后 boot 退出；如发生，立即：

```bash
py -3 -X utf8 -m asar_patch --restore --elevate
```

## 8. 回滚

```bash
py -3 -X utf8 -m gateway_switch --restore --force
py -3 -X utf8 -m desktop_layers --remove --force
py -3 -X utf8 -m ccdp_watchdog --remove-autostart
py -3 -X utf8 -m gateway_proxy --stop
py -3 -X utf8 -m asar_patch --restore --elevate   # 仅在打过 asar 时
```

## 9. 故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| `baseUrl` 又被改回 3425 | Desktop 退出/更新重写 config | `gateway_switch --install --force`；看门狗会重指 |
| CLAUDE.md 的块消失 | sync_guard 用 golden 回滚 | `desktop_layers --install --force`（会同步 golden） |
| skills 目录被清 | Desktop 启动重建 skills-plugin | Desktop 启动后 `desktop_guard --fix` |
| 中继 502 | 上游 3425/3427 未起 | 先起 magpie/armor_proxy；`gateway_proxy --status` |
| Desktop 不启动 | 曾打 asar 补丁 | `asar_patch --restore --elevate` |
| 会话未注入 | Desktop 运行中写被内存态覆盖 | 关闭 Desktop 后 `desktop_layers --only sessions --force` |