# AES Lab 1.0.0-rc.3

AES Lab 是一个本地运行、开源的 Agent 工程标准实验室。它帮助你针对基于
`ai-agent-book` 知识库推导出的标准体系，对 Agent 工程项目进行定义、校验、
评估与持续改进——所有规则、Skill 与校验结果都可追溯到知识来源。

## AES Lab 是什么，能做什么

* 按 AES 标准体系审计 Agent 项目，并生成可执行的差距报告；
* 使用确定性运行时评估与语义审查评估 Agent 行为；
* 规划并执行受控、分阶段的项目改造（含 Worktree 隔离）；
* 向 Cursor、Claude Code、Codex 等 Coding Agent Host 安装 Canonical Skill
  与 MCP Server；
* 提供本地 Web UI 与 CLI（`aes` / `aes-lab`），核心功能默认不访问网络。

## 支持哪些平台

* Windows 10（x86_64）与 Windows 11（x86_64），用户级安装，无需管理员权限；
* 1.0.0 版本不包含 Linux 与 macOS 安装包。

## 下载哪个文件

Windows x86_64 发布两个产物：

| 文件 | 用途 |
| --- | --- |
| `AES-Lab-1.0.0-rc.3-win-x64-setup.exe` | 安装器（RC3）：用户级安装、自定义数据目录、开始菜单/桌面快捷方式、修复、升级与卸载。 |
| `AES-Lab-1.0.0-rc.3-win-x64-portable.zip` | 便携版（RC3）：解压即用，不写安装记录，数据保存在便携目录内。 |

首次运行前请核对随下载发布的 SHA-256 校验和。

## 是否需要 Python/Node.js/uv/Docker

不需要。独立包内置 Python 运行时、全部运行时依赖、编译后的 Web 资源与
SQLite 组件。干净 Windows 机器无需安装 Python、Node.js、uv、Docker 或 Git。

## 如何首次启动

1. 运行安装器（或解压便携版）；
2. 启动 `aes-lab.exe`（或在终端运行 `aes ui start`）；
3. 在浏览器打开 http://127.0.0.1:8766；
4. 完成首次运行 Setup（Session Bootstrap），然后在 Setup 页面初始化本地数据库。

详见 [首次运行](docs/getting-started/first-run.md)。

## 如何完成第一次 Audit

在 Dashboard 创建项目或指定已有 Agent 项目，然后运行审计：

```text
aes audit <项目路径>
```

审计报告按标准规则列出发现项，并追溯到知识来源。详见
[快速开始](docs/getting-started/quick-start.md) 与
[项目审计](docs/user-guide/project-audit.md)。

## 如何连接 Coding Agent

Host 集成默认为手动开启：先检测，再审阅计划，批准后安装 Canonical Skill
与 MCP Server：

```text
aes tools detect
aes tools capabilities <host>
aes tools integrate <host> --dry-run
aes tools approve <plan-id> --reason "approved by user"
aes tools integrate <host>
aes tools verify <host>
```

详见 [MCP 与 Coding Agent](docs/user-guide/mcp-and-coding-agents.md)。

## 当前限制

* Windows 二进制未做 Authenticode 签名，可能出现 SmartScreen 或未知发布者提示；
* 本版本尚未在全新 Windows 11 独立环境中完成安装验收。Windows Installer 与
  Portable 已在开发机隔离环境及公开下载资产中验证，但尚未在未安装
  Python/Node/uv/Docker 的全新独立 Windows 11 机器上验收；Windows 支持状态为
  **Limited Support**；
* Coding Agent Host 目前为 Fixture 级验证（`FIXTURE_VERIFIED_ONLY`），
  各 Host 的模型级验证状态见 [docs/integrations](docs/integrations/)；
* `v1.0.0` 发布 Tag 尚未创建；当前产物为 Release Candidate 3
  （`v1.0.0-rc.3`），用于公开下载复验。

## 备份与卸载

需要时创建、校验并恢复备份：

```text
aes backup create
aes backup list
aes backup verify <backup-id>
aes backup restore <backup-id> --approved
```

卸载默认保留数据目录：

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved
```

详见 [备份与恢复](docs/operations/backup-and-restore.md) 与
[卸载](docs/operations/uninstall.md)。

## 更多文档

* [安装](docs/getting-started/installation.md)
* [用户指南](docs/user-guide/project-audit.md)
* [集成](docs/integrations/cursor.md)
* [运维](docs/operations/backup-and-restore.md)
* [故障排查](docs/troubleshooting/startup.md)
