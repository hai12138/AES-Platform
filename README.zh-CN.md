# AES Lab 1.0.0-rc.4（Experience Build）

> 当前分发状态：**NON_STABLE_EXPERIENCE_BUILD（非稳定体验构建）**。
> Stable 发布流程已暂停；这不是正式发布，也不是 Stable 版本。请勿将本体验
> 构建视为正式版本使用。

## AES Lab 是什么

AES Lab 是一个本地运行、开源的 Agent 工程标准实验室。它帮助你针对基于
`ai-agent-book` 知识库推导出的标准体系，对 Agent 工程项目进行定义、校验、
评估与持续改进——所有规则、Skill 与校验结果都可追溯到知识来源。

## 当前版本状态

```yaml
distribution_status: NON_STABLE_EXPERIENCE_BUILD
product_version: 1.0.0-rc.4
backend_regression: WAIVED_BY_PRODUCT_OWNER
clean_windows_gate: WAIVED_BY_PRODUCT_OWNER
windows_support: LIMITED_SUPPORT
release_status: LIMITED_RC4
stable_release_process: PAUSED
```

本体验构建用于让产品所有者（或受邀体验者）在另一台 Windows 电脑上完成
“下载 → 安装/解压 → 首次启动 → 接入 Claude Code + Xiaomi MiMo → 导入示例
项目 → 执行真实开发任务 → 查看 AES 的计划、执行、测试与审查结果”的完整
体验。体验结论将用于后续发布决策，不等同于正式发布验收。

## 能解决什么问题

* 按 AES 标准体系审计 Agent 项目，并生成可执行的差距报告；
* 使用确定性运行时评估与语义审查评估 Agent 行为；
* 规划并执行受控、分阶段的项目改造（含 Worktree 隔离）；
* 向 Cursor、Claude Code、Codex 等 Coding Agent Host 安装 Canonical Skill
  与 MCP Server；
* 提供本地 Web UI 与 CLI（`aes` / `aes-lab`），核心功能默认不访问网络。

## 核心能力

* **审计（Audit）**：对 Agent 项目建立基线、生成差距报告并追溯知识来源；
* **评估（Evaluate）**：确定性运行时评估与语义审查；
* **迁移（Migrate）**：受控、分阶段的改造计划、执行、验证与回滚；
* **Host 集成**：向 Claude Code、Cursor、Codex 等 Host 安装 Skill 与 MCP；
* **经验沉淀**：从项目改造中蒸馏可复用的体验知识。

## 支持哪些平台

* Windows 10（x86_64）与 Windows 11（x86_64），用户级安装，无需管理员权限；
* 1.0.0 版本不包含 Linux 与 macOS 安装包；
* Windows 支持状态为 **Limited Support**（详见下方“当前限制”）。

## 三种使用方式

| 方式 | 文件 | 说明 |
| --- | --- | --- |
| Installer 安装版 | `AES-Lab-1.0.0-rc.4-E3-win-x64-setup.exe` | 用户级安装、自定义数据目录、开始菜单/桌面快捷方式、修复、升级与卸载 |
| Portable 便携版 | `AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip` | 解压即用，不写安装记录，数据保存在便携目录内 |
| 源码开发模式 | 本仓库 | 需要 Python 3.12 与 uv，从源码启动 |

三种方式的完整步骤见 [快速开始（中文）](docs/QUICKSTART.zh-CN.md) 与
[首次运行](docs/FIRST-RUN.md)。

## 快速开始入口

双击 **AES Lab**（安装版）或便携目录下的 `aes-lab-launcher.exe`，应用会
自动启动后端、打开默认浏览器并保持运行；也可以在终端运行：

```text
aes ui start
```

在浏览器打开 http://127.0.0.1:8766，完成首次运行 Setup 后即可使用。
10～20 分钟完成第一次体验的路径见
[QUICKSTART.zh-CN.md](docs/QUICKSTART.zh-CN.md)。

## Agent Host + Model Provider 通用架构

AES Lab 通过通用注册中心接入任意 Agent Host 与 Model Provider：

```text
AgentHostRegistry（Fixture / Generic Command / Claude Code ...）
ModelProviderRegistry（Deterministic / OpenAI Compatible ...）
ProviderProfileRegistry（Xiaomi MiMo / Custom OpenAI-Compatible ...）
```

首次启动提供 **5 步引导**（环境检测 → Agent 配置 → Provider 配置 → 导入体验
项目 → 执行第一次任务），用户全程在界面完成，不依赖命令行。

* **Claude Code + Xiaomi MiMo** 是第一组真实兼容性组合（真实 Gate 通过）；
  Xiaomi MiMo 是一个 Provider Profile，不是平台唯一模型；
* AES Lab 负责任务编排、计划审批、权限约束、过程证据、Diff、测试、审查与报告。

执行配置见 [EXECUTION-PROFILES.md](docs/EXECUTION-PROFILES.md)；
Claude Code + Xiaomi MiMo 接入见
[CLAUDE-CODE-MIMO-SETUP.md](docs/CLAUDE-CODE-MIMO-SETUP.md)。

## 示例项目入口

* 示例项目：[examples/aes-demo-project](examples/aes-demo-project/README.md)；
* 完整体验路径（导入 → 执行任务 → 查看计划/测试/审查/报告）：
  [EXAMPLE-WORKFLOW.md](docs/EXAMPLE-WORKFLOW.md)。

## 常用命令

```text
aes ui start                 # 启动本地 Web UI（默认 127.0.0.1:8766）
aes ui status                # 查看运行状态
aes ui open                  # 在浏览器打开
aes ui stop                  # 停止服务
aes setup run                # 首次 Setup（初始化本地数据库）
aes setup status             # 查看 Setup 状态
aes system health            # 健康检查
aes system diagnostics       # 诊断信息
aes project init <路径>      # 初始化项目
aes audit <项目路径>          # 运行 Audit
aes tools detect             # 检测 Coding Agent Host
aes backup create            # 创建备份
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved   # 卸载（保留数据）
```

全部命令均可通过 `aes --help` 查看。

## 日志、配置、数据目录

| 项目 | 安装版默认 | 便携版 | 源码模式 |
| --- | --- | --- | --- |
| 数据目录 | `%LOCALAPPDATA%\AES-Lab\Data\data` | `<便携目录>\data\data` | `~/.aes/data`（可被 `AES_LAB_HOME` 覆盖） |
| 配置目录 | `%LOCALAPPDATA%\AES-Lab\Data\config` | `<便携目录>\data\config` | `~/.aes/config` |
| 日志目录 | `%LOCALAPPDATA%\AES-Lab\Data\logs` | `<便携目录>\data\logs` | `~/.aes/logs` |
| 备份目录 | `%LOCALAPPDATA%\AES-Lab\Data\backups` | `<便携目录>\data\backups` | `~/.aes/backups` |

更完整说明见 [FIRST-RUN.md](docs/FIRST-RUN.md)。

## 当前限制

* Windows 二进制未做 Authenticode 签名，可能出现 SmartScreen 或未知发布者提示；
* **Windows `LIMITED_SUPPORT`**：本版本尚未在全新 Windows 11 独立环境中完成
  安装验收；Install 与 Portable 已在开发机隔离环境及公开下载资产中验证，
  但未在未安装 Python/Node/uv/Docker 的全新独立 Windows 11 机器上验收；
* 真实 Agent Coding 组合（Claude Code Host + OpenAI Compatible Provider +
  Xiaomi MiMo Profile，本机 DeepSeek Anthropic 兼容端点）已在开发机通过真实
  Gate（真实代码修改、测试、Review），但 Clean Windows Gate 仍为
  `WAIVED_BY_PRODUCT_OWNER`，不构成正式验收结论；
* `v1.0.0` 发布 Tag 尚未创建；`v1.0.0` 尚未发布，本体验构建不是正式发布；
* 全量回归为 `WAIVED_BY_PRODUCT_OWNER`，Clean Windows Gate 为
  `WAIVED_BY_PRODUCT_OWNER`——这些状态是豁免记录，不是 PASS。

## 备份与卸载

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

## 文档导航

### 体验路径（推荐顺序）

* [快速开始（中文）](docs/QUICKSTART.zh-CN.md)
* [首次运行](docs/FIRST-RUN.md)
* [Claude Code + Xiaomi MiMo 接入](docs/CLAUDE-CODE-MIMO-SETUP.md)
* [示例体验流程](docs/EXAMPLE-WORKFLOW.md)
* [故障排查](docs/TROUBLESHOOTING.md)

### 原有文档

* [安装（Windows）](docs/getting-started/installation.md)
* [首次运行（原版）](docs/getting-started/first-run.md)
* [快速开始（原版）](docs/getting-started/quick-start.md)
* [便携模式](docs/getting-started/portable-mode.md)
* [项目审计](docs/user-guide/project-audit.md)
* [MCP 与 Coding Agent](docs/user-guide/mcp-and-coding-agents.md)
* [Claude Code 集成](docs/integrations/claude-code.md)
* [故障排查（原版）](docs/troubleshooting/startup.md)
* [文档索引](docs/README.md)
