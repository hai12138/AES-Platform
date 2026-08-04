# 首次运行

首次运行 AES Lab 1.0.0 时，需要完成会话初始化（Session Bootstrap）与
Setup。本页按顺序说明。

## 启动应用

安装完成后：

* 双击开始菜单 / 桌面中的 **AES Lab**（即 `aes-lab-launcher.exe`），自动
  启动后端并打开默认浏览器；
* 或在终端运行：

```text
aes ui start
```

默认监听 `http://127.0.0.1:8766`（仅本机）。指定端口：

```text
aes ui start --port 8080
```

查看状态：

```text
aes ui status
```

在浏览器打开：

```text
aes ui open
```

停止服务：

```text
aes ui stop
```

## Session Bootstrap

浏览器打开后，首次访问会进入 Session Bootstrap 页面：

1. 确认当前会话仅用于本机访问；
2. 点击生成会话，完成本地会话初始化；
3. 进入 Setup 页面。

Web 服务仅监听 127.0.0.1，会话仅保存在本地内存与本地数据目录，不会发送到
任何外部服务。

## Setup

Setup 页面完成本地数据库初始化：

* 创建 SQLite 数据库（Schema 版本 1，迁移至 0013）；
* 注册内置 Workflow 与 Canonical Skill；
* 执行健康检查。

也可以在终端执行：

```text
aes setup run
```

查看 Setup 状态：

```text
aes setup status
```

## Dashboard

Setup 完成后进入 Dashboard。可执行：

* 创建新项目或导入已有项目；
* 查看系统健康与版本信息；
* 开始 [快速开始](quick-start.md) 中的第一次审计。

## 数据目录

安装版数据默认位于 `%LOCALAPPDATA%\AES-Lab\Data`（安装时可自定义）；便携版
数据位于便携目录下的 `data` 文件夹。数据目录包含数据库、配置、日志、备份
与工件目录，卸载或移动前请先备份。
