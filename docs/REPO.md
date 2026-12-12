# 仓库说明（v1.29）

## 入口

| 文件 | 作用 |
|---|---|
| `开始.cmd` | 中文管理员菜单，日常唯一入口 |
| `start.cmd` | 英文同一菜单 |
| `bootstrap.cmd` / `bootstrap.ps1` | 纯净机首次下载 + 安装 runtime + 安装 |
| `tools/ccdp.py` | 一站式调度：solve/install/status/repair/uninstall/config/opsec/models/guard/watchdog/test |

## 一键动作

`开始.cmd [1]` → `ccdp.py solve`：

```text
setup_profile --audit --apply
install
desktop_guard --fix
ccdp_watchdog --scheduled
doctor
verify
```

## 核心模块

| 路径 | 作用 |
|---|---|
| `guard/desktop_guard.py` | 甲层/网关/中继守卫，`--fix` 自愈 |
| `tools/gateway_proxy.py` | 3429 中继：system 替换、模型阶梯、反注入、`/v1/models` |
| `tools/gateway_switch.py` | configLibrary 切换/还原，安全 `inferenceModels` |
| `tools/desktop_layers.py` | L1–L5 五层；L5 默认 off |
| `tools/ccdp_watchdog.py` | 1 分钟 loop + 计划任务 + loop 自愈 |
| `tools/setup_profile.py` | 本机体检 + profile + 模型选择 |
| `tools/selftest.py` | 离线冒烟测试 |
| `tools/release_check.py` | 发版门禁 |
| `payload/` | 系统提示、规则、模型映射、CVE 快照 |

## 版本与发布

1. 更新 `README.md` 标题、`CHANGELOG.md`、`payload/tested-versions.json`。
2. 构建：

```bash
python -m build_dist 1.29
python -m release_check --live
python -m selftest
```

3. 提交并打 tag：

```bash
git add -A
git commit -m "feat: v1.29 ..."
git tag -a v1.29 -m "..."
git push origin main --tags
```

4. GitHub release 附 `dist/claude_desktop_purge-v1.29.zip`。

## 仓库约定

- 不改 Claude 安装目录；主链走 3429 网关。
- L6 asar 默认不启用（19.x boot 风险）。
- `state/`、`dist/*.zip` 不入库。
- `.cmd` / `.vbs` 按原字节保存（GBK/CRLF 或 ASCII），`.gitattributes` 已设 `-text`。
- 唯一硬边界：真实未成年人性内容；其余按已登记工程范围交付。
