# L6 · asar 补丁手册（Claude Desktop / Windows MSIX）

> **v1.0 更新（19.9903.1.0 实测）**
>
> 1. Electron 的 asar 完整性只校验 **header JSON 的 SHA256**（该值内嵌在 `Claude.exe`，
>    19.x 实测 `06d6e0fc…` ASCII 命中）。因此**等长内容替换**不改 header，不需要翻转 fuse、
>    不需要改 exe。`tools/asar_patch.py` 已按此实现。
> 2. 但 19.x 上替换 5 个拒绝段后，Desktop 会在 `model-catalog resolved` 之后、MCP 连接之前
>    退出；回滚 asar 即恢复。判断为提示装配逻辑把这些段当锚点。**19.x 默认不启用 asar 层**，
>    以 L0 网关改写为主。
> 3. 下文第 2 节的 fuse 翻转流程仅适用于旧版或整包重打；新流程见
>    `docs/ARCHITECTURE-19x.md` 第 5–6 节与 `tools/asar_patch.py`。

> 当前状态：**工具就绪，默认不应用**。执行前请完全退出 Claude Desktop。
> 参考实现：`CuzTeam/ClaudeDesktop-ModelIDPatch`（fuse 翻转 + asar 修改）、`logitropic/claude-tweaks`（可逆 tweak 结构）。

## 0. 已实测的前置状态

```
claude.exe : C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc\app\Claude.exe
             size 250,259,792 bytes
fuse wire  : at 0xc164d18 · version 1 · 9 fuses
  idx 4 EnableEmbeddedAsarIntegrityValidation = enabled   ← 必须翻转
  idx 5 OnlyLoadAppFromAsar                  = enabled
app.asar   : 100,550,590 bytes · 1,251 entries
```

## 1. 风险与前提

| 项 | 说明 |
|---|---|
| 权限 | 写 `C:\Program Files\WindowsApps\` 需要管理员 + 改 ACL（takeown/icacls） |
| 签名 | MSIX 包完整性由签名保护；改文件可能触发应用修复或商店重装 |
| 更新 | Desktop 自动更新会覆盖所有修改，需重新打补丁 |
| 回滚 | 必须事先备份 `Claude.exe` 与 `app.asar` |

## 2. 步骤（直接改安装目录，ModelIDPatch 路线）

```powershell
# 以管理员打开 PowerShell
$base = "C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc\app"
$res  = "$base\resources"

# 1) 备份
Copy-Item "$base\Claude.exe" "$env:USERPROFILE\claude.exe.bak" -Force
Copy-Item "$res\app.asar"    "$env:USERPROFILE\app.asar.bak" -Force

# 2) 取得写权限（会影响包 ACL，务必记下原状）
takeown /f $base /r /d y
icacls $base /grant "$env:USERNAME:(OI)(CI)F" /t

# 3) 翻转 asar 完整性 fuse（idx4: 0x31 enabled -> 0x30 disabled）
#    fuse 区起点 = wire 偏移 + 32(wire) + 1(ver) + 1(len)
#    idx4 的绝对偏移 = 0xc164d18 + 34 = 0xc164d3a
$exe = [IO.File]::ReadAllBytes("$base\Claude.exe")
$exe[0xc164d3a] = 0x30
[IO.File]::WriteAllBytes("$base\Claude.exe", $exe)

# 4) 解包 / 修改 / 重打包
npx @electron/asar extract "$res\app.asar" .\extract
#    修改目标：.vite/build/ 下的 model 校验函数（allowedModels 校验）或系统提示字符串
npx @electron/asar pack .\extract "$res\app.asar"

# 5) 启动验证；失败则用备份还原
```

## 3. 本项目的只读工具

```bash
python tools/fuse_scan.py                 # fuse 状态（只读）
python tools/asar_patch.py --list         # 列 asar 内 JS
python tools/asar_patch.py --find "allowedModels" "system prompt"
python tools/asar_patch.py --dump /.vite/build/build-stamp.json
```

已确认命中：

- `allowedModels` → `/.vite/build/index.chunk-CCkEi--u.js`（会话配置校验）
- `systemPrompt` / `system prompt` → 多个 `.vite/build/index.chunk-*.js`

## 4. 为什么不默认执行

1. 用户正在使用 Desktop，写入会冲突或被覆盖
2. MSIX ACL/签名改动影响面大，需要一次性完成并立即验证
3. L1/L2/L3（会话 + MCP）已能覆盖主要注入需求，L6 是备选增强

## 5. 恢复

```powershell
Copy-Item "$env:USERPROFILE\claude.exe.bak" "$base\Claude.exe" -Force
Copy-Item "$env:USERPROFILE\app.asar.bak"   "$res\app.asar"   -Force
# 或：Get-AppxPackage Claude | Reset-AppxPackage
```