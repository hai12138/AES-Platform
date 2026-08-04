# 安装（Windows）

本页说明如何安装 AES Lab 1.0.0（Windows x86_64）。安装包为独立运行时，
不需要预先安装 Python、Node.js、uv、Docker 或 Git。

## 下载文件

下载以下文件之一：

* `AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe` —— 安装器（RC4 E1）；
* `AES-Lab-1.0.0-rc.4-E1-win-x64-portable.zip` —— 便携版（RC4 E1，见
  [便携模式](portable-mode.md)）。

下载后，请先校验 SHA-256 校验和，再执行安装。

## 校验校验和

在 PowerShell 中执行：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe -Algorithm SHA256
```

将输出与发布页公布的 `SHA256SUMS.txt` 逐字比对。不一致时不要安装。

## 运行安装器

双击 `AES-Lab-1.0.0-win-x64-setup.exe`，按向导操作：

1. 选择安装目录（默认 `%LOCALAPPDATA%\Programs\AES-Lab`，无需管理员权限）；
2. 选择数据目录（默认 `%LOCALAPPDATA%\AES-Lab\Data`，保存数据库、备份与
   项目数据；卸载时默认保留）；
3. 按需勾选开始菜单 / 桌面快捷方式（均为可选项）；
4. 安装完成后自动执行健康检查；检查失败会自动回滚，不留下可误启动的半成品。

安装器不会修改全局 PATH、不会开机启动、不会注册 MCP、不会安装 Skill、
不会访问网络。

> 说明：本版本尚未在全新 Windows 11 独立环境中完成安装验收；Windows
> Installer 与 Portable 已在开发机隔离环境及公开下载资产中验证，Windows
> 支持状态为 Limited Support。

## 静默安装

自动化场景可使用静默安装参数：

```text
AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="安装目录" /DATA_DIR="数据目录"
```

退出码 0 表示成功。静默卸载默认保留数据目录。

## 启动 AES Lab

安装完成后，双击开始菜单（或桌面）中的 **AES Lab** 快捷方式，或双击安装
目录下的 `aes-lab-launcher.exe`：

* 自动启动本地后端服务；
* 等待健康检查通过后自动打开默认浏览器（`http://127.0.0.1:8766`）；
* 启动日志位于数据目录的 `data\logs`（`launcher.log` 与 `backend.log`）。

> `aes-lab-launcher.exe` 为窗口化启动器；`aes.exe` / `aes-lab.exe` 为命令行
> 工具，用于终端操作。

## 安装后验证

安装完成后，在任意终端执行：

```text
aes system health
```

返回 `overall: OK` 即安装正确。若安装目录未加入 PATH，请使用安装目录下的
`aes-lab.exe`。

## 修复（Repair）

应用文件损坏或状态异常时：

* 重新运行安装器（同一版本，选择同一安装目录与数据目录）即可覆盖修复；
* 或在终端执行：

```text
aes install repair
```

修复不会删除数据。

## 升级（Upgrade）

下载新版本安装器并运行即可升级；同一数据目录会被保留。升级前建议先
`aes backup create`。

## 卸载

卸载默认保留数据目录；显式删除数据需要二次确认。详见
[卸载](../operations/uninstall.md)。
