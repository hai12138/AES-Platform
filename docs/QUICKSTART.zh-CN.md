# 快速开始（中文）

本页面向第一次接触 AES Lab 的用户，目标是在 10～20 分钟内完成第一次体验：

```text
下载 AES Lab
→ 安装或解压
→ 完成首次启动
→ 配置 Claude Code + Xiaomi MiMo
→ 导入示例项目
→ 执行一个真实开发任务
→ 查看 AES 的计划、执行、测试和审查结果
```

> 重要：当前产物是 **NON_STABLE_EXPERIENCE_BUILD（非稳定体验构建）**，
> 不是正式发布。Windows 支持状态为 Limited Support；全量回归与 Clean
> Windows Gate 均为 `WAIVED_BY_PRODUCT_OWNER`，不是 PASS。

## 0. 系统要求

* Windows 10（x86_64）或 Windows 11（x86_64）；
* 独立包不需要安装 Python、Node.js、uv、Docker 或 Git；
* 源码开发模式需要 Python 3.12 与 [uv](https://docs.astral.sh/uv/)；
* 若使用 Claude Code + Xiaomi MiMo，还需要：Claude Code CLI、MiMo API
  Key（格式 `sk-xxxxx` 或 Token Plan 的 `tp-xxxxx`）。

## 1. 下载位置

体验构建通过 GitHub Actions Artifact 分发，不在 Release 页面：

1. 打开 GitHub 仓库页面；
2. 进入 **Actions**；
3. 打开名为 **Experience Build** 的最新成功运行；
4. 在 Artifacts 区域下载：

| Artifact 名称 | 内容 |
| --- | --- |
| `AES-Lab-v1.0.0-rc.4-E1-Windows-Portable` | 便携版 zip |
| `AES-Lab-v1.0.0-rc.4-E1-Windows-Installer` | 安装器 exe |
| `AES-Lab-v1.0.0-rc.4-E1-Metadata` | SHA-256 校验和、体验 Manifest、构建信息 |

> 提示：Artifact 会过期（默认保留 7 天）。下载后建议立即归档，并在体验
> 记录中保存 Artifact 的 Commit SHA。

## 2. SHA-256 校验

从 Metadata Artifact 中下载 `SHA256SUMS.txt`，在 PowerShell 中执行：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe -Algorithm SHA256
Get-FileHash .\AES-Lab-1.0.0-rc.4-E1-win-x64-portable.zip -Algorithm SHA256
```

将输出与 `SHA256SUMS.txt` 逐字比对。不一致时不要安装或解压，并按
[故障排查](TROUBLESHOOTING.md) 中“校验和不一致”处理。

## 方式 A：Installer 安装版

### 安装

双击 `AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe`：

1. 选择安装目录（默认 `%LOCALAPPDATA%\Programs\AES-Lab`，无需管理员权限）；
2. 选择数据目录（默认 `%LOCALAPPDATA%\AES-Lab\Data`）；
3. 按需勾选开始菜单 / 桌面快捷方式；
4. 安装完成后自动执行健康检查，失败会自动回滚。

### 启动

* 双击开始菜单或桌面上的 **AES Lab** 快捷方式；或
* 在终端运行：

```text
aes ui start
```

### 健康检查

```text
aes system health
```

返回 `overall: OK` 即正常。查看模式与目录：

```text
aes system info
```

### 卸载

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved
```

卸载默认保留数据目录；显式删除数据需要二次确认。

## 方式 B：Portable 便携版

### 解压

将 `AES-Lab-1.0.0-rc.4-E1-win-x64-portable.zip` 解压到任意目录，例如
`%USERPROFILE%\Tools\AES-Lab`。

### 启动

* 双击目录内的 `aes-lab-launcher.exe`（自动启动后端并打开浏览器）；或
* 在终端运行：

```text
aes-lab ui start
```

### 验证便携模式

```text
aes-lab system info
```

输出中 `mode` 应为 `portable`。便携版数据保存在便携目录内的 `data` 文件夹，
与安装版数据完全隔离。

### 健康检查

```text
aes-lab system health
```

### 删除 Portable

先停止服务：

```text
aes-lab ui stop
```

然后删除整个便携目录即可。删除不会影响安装版数据或其他便携副本。

## 方式 C：源码开发模式

### 准备

```powershell
git clone <AES-Platform 仓库地址>
cd AES-Platform
uv sync
```

### 启动

```text
aes ui start
```

### 健康检查

```text
aes system health
```

源码模式下数据默认位于 `~/.aes`（可用环境变量 `AES_LAB_HOME` 覆盖，例如
`$env:AES_LAB_HOME = "$HOME\aes-dev-home"`）。

## 3. 初始化工作区（三种方式通用）

浏览器打开 http://127.0.0.1:8766：

1. 完成 **Session Bootstrap**（仅本机访问的会话初始化）；
2. 进入 **Setup** 页面完成本地数据库初始化；
3. 进入 Dashboard。

也可以在终端完成 Setup：

```text
aes setup run
aes setup status
```

## 4. 配置模型（Claude Code + Xiaomi MiMo）

按 [CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md) 配置：

1. 在示例项目目录运行 `aes tools integrate claude-code --target <项目目录> --dry-run`；
2. 审阅计划后 `aes tools approve <plan-id> --reason "..."`；
3. 执行集成 `aes tools integrate claude-code --target <项目目录> --approval-id <批准-id>`；
4. 在项目级配置中设置 MiMo 的 Anthropic 兼容端点与模型；
5. 验证 `aes tools verify claude-code` 与 Claude Code 的 `/status`。

## 5. 导入示例项目

复制示例项目到你的工作目录（例如 `%USERPROFILE%\AES-Experiences`），然后
初始化：

```text
aes project init <示例项目路径>
aes project inspect <示例项目路径>
```

或在 Dashboard 中“创建项目”并指定示例项目目录。

## 6. 执行第一次任务

按 [EXAMPLE-WORKFLOW.md](EXAMPLE-WORKFLOW.md) 执行：

```text
修改示例项目中的 HTTP 客户端，
为 httpx 请求设置明确的连接超时和读取超时，
补充对应单元测试，并输出变更说明。
```

## 7. 查看执行结果

* 测试结果：在示例项目目录运行 `python -m pytest`；
* Diff：查看 `aes migrate compare <plan-id>` 输出，或在 Dashboard 查看；
* 审查结果与最终报告：`aes migrate report <plan-id> --format markdown`，
  也可在 Dashboard 查看。

## 8. 停止与重新启动

```text
aes ui stop
aes ui start
```

便携版使用 `aes-lab ui stop` / `aes-lab ui start`。

## 9. 常见失败入口

遇到问题先查看 [故障排查](TROUBLESHOOTING.md)：

* 命令不存在；
* 端口 8766 被占用；
* 健康检查失败；
* SmartScreen / 未知发布者；
* Portable 无法写目录；
* API Key 未设置或鉴权失败；
* Claude Code 未使用预期模型。

## 相关文档

* [首次运行](FIRST-RUN.md)
* [Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [示例体验流程](EXAMPLE-WORKFLOW.md)
* [故障排查](TROUBLESHOOTING.md)
