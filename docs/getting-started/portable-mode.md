# 便携模式（Portable）

便携版解压即用，不安装、不写系统安装记录、不创建服务、不修改 PATH、不
开机启动。

> 说明：本版本尚未在全新 Windows 11 独立环境中完成便携模式验收；便携版已在
> 开发机隔离环境及公开下载资产中验证，Windows 支持状态为 Limited Support。

## 获取便携版

下载 `AES-Lab-1.0.0-rc.4-win-x64-portable.zip` 并校验校验和：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-win-x64-portable.zip -Algorithm SHA256
```

## 解压即用

将压缩包解压到任意目录（例如 `%USERPROFILE%\Tools\AES-Lab`），然后启动：

* 双击 `aes-lab-launcher.exe` —— 自动启动后端、打开默认浏览器并保持运行；
* 或在终端运行：

```text
aes-lab ui start
```

目录内含 `PORTABLE` 标记文件，应用自动以便携模式运行：数据保存在便携目录
下的 `data` 文件夹，与标准安装的数据目录完全隔离。日志位于便携目录下的
`data\logs`（`launcher.log` 与 `backend.log`）。

验证模式：

```text
aes-lab system info
```

输出中 `mode` 应为 `portable`。

## 数据保存在哪里

便携模式所有数据（数据库、配置、日志、备份、工件）都保存在便携目录内：

```text
<便携目录>\data
```

删除便携目录即删除该副本的全部数据，不会影响：

* 标准安装的数据目录；
* 其他便携副本；
* 任何外部项目。

## 移动目录

便携目录可以整体移动或重命名，移动后继续使用：

```text
aes-lab system health
```

无需重新配置。

## 停止服务

```text
aes-lab ui stop
```

## 与标准安装的区别

| 项目 | 标准安装 | 便携版 |
| --- | --- | --- |
| 安装记录 | 用户级卸载注册项 | 无 |
| 数据位置 | 自定义数据目录（默认 `%LOCALAPPDATA%\AES-Lab\Data`） | 便携目录内 `data` |
| 快捷方式 | 可选 | 无 |
| 升级 | 通过安装器 | 替换整个目录 |
| 卸载 | 支持保留/删除数据 | 删除目录即可 |
