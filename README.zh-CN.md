# AES Lab 1.0.0-rc.4（Experience Build）

> 当前分发状态：**NON_STABLE_EXPERIENCE_BUILD（非稳定体验构建）**。
> 这不是正式发布，也不是 Stable 版本。请勿将本体验构建视为正式版本使用。

## AES Lab 是什么

AES Lab 是一个本地运行、开源的**通用 Agent 开发治理平台**。它把 Agent
开发过程中容易失控的部分——任务编排、计划审批、权限约束、过程证据、代码
Diff、测试、审查与报告——收敛到一个可控、可审查的本地流程中。

平台由三个可替换的角色组成：

| 角色 | 中文名 | 职责 |
| --- | --- | --- |
| Agent Host | 执行器 | 接收任务，在项目目录内修改代码、运行命令、执行测试 |
| Model Provider | 模型服务 | 提供模型推理能力（理解任务、生成计划与代码） |
| AES Lab | 治理中枢 | 任务编排、计划审批、权限约束、过程证据、Diff、测试、审查与报告 |

AES Lab 不绑定任何特定的执行器或模型服务品牌：Agent Host 与 Model Provider
都通过注册中心以**适配器（Adapter）**形式接入，执行配置（Execution Profile）
把“哪个执行器 + 哪个模型服务 + 什么预算”组合成一份可复用的配置。Claude Code、
Xiaomi MiMo、OpenAI 兼容服务、DeepSeek 等只是**兼容性示例 / 服务商资料**，
既不是默认选择，也不是专用方案。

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

本体验构建用于让产品所有者（或受邀体验者）在一台 Windows 电脑上完成
“下载 → 安装/解压 → 首次启动 → 接入执行器与模型服务 → 导入示例项目 →
执行真实开发任务 → 查看 AES 的计划、执行、测试与审查结果”的完整体验。
体验结论将用于后续发布决策，不等同于正式发布验收。

## 能解决什么问题

* 对 Agent 项目建立基线、审计并生成可执行的差距报告；
* 使用确定性运行时评估与语义审查评估 Agent 行为；
* 通过“计划 → 批准 → 执行”闭环，受控地规划并执行项目改造（含 Worktree
  隔离）；
* 向已注册的 Agent Host 安装 Canonical Skill 与 MCP Server；
* 提供本地 Web UI 与 CLI（`aes` / `aes-lab`），核心功能默认不访问网络。

## 核心能力

* **审计（Audit）**：对 Agent 项目建立基线、生成差距报告并追溯依据；
* **评估（Evaluate）**：确定性运行时评估与语义审查；
* **迁移（Migrate）**：受控、分阶段的改造计划、执行、验证与回滚；
* **任务治理（Task）**：描述目标 → 生成计划 → 确认范围 → 执行 → 查看结果
  （事件 / Diff / 测试 / Review / 报告）；
* **经验沉淀**：从项目改造中蒸馏可复用的经验知识。

## 支持哪些平台

* Windows 10（x86_64）与 Windows 11（x86_64），用户级安装，无需管理员权限；
* 1.0.0 版本不包含 Linux 与 macOS 安装包；
* Windows 支持状态为 **Limited Support**（详见下方“当前限制”）。

## 如何启动（统一入口）

AES Lab 提供三种运行方式，但**双击入口是统一的**：

| 方式 | 获取方式 | 说明 |
| --- | --- | --- |
| Installer 安装版 | `AES-Lab-1.0.0-rc.4-E3-win-x64-setup.exe` | 用户级安装、自定义数据目录、开始菜单/桌面快捷方式、修复、升级与卸载 |
| Portable 便携版 | `AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip` | 解压即用，不写安装记录，数据保存在便携目录内 |
| 源码开发模式 | 本仓库 | 需要 Python 3.12 与 uv，从源码启动 |

无论哪种方式，主入口都是 **`aes-lab.exe`**：双击后它自动启动本地后端、打开
默认浏览器（http://127.0.0.1:8766）并保持运行；启动失败时会弹出消息框，说明
原因并给出日志路径。`aes.exe` 是命令行入口；`aes-lab-launcher.exe` 是向后
兼容的别名，与 `aes-lab.exe` 走同一代码路径。在终端中也可以用 `aes ui start`
启动。

## 5 分钟快速上手

```text
双击 aes-lab.exe
→ 完成首次运行的 5 步引导（环境检测 → Agent 配置 → Provider 配置 → 导入体验项目 → 执行第一次任务）
→ 点「开始示例体验」：一键创建并导入示例项目，运行审计并打开结果
→ 审查（批准 / 拒绝）审计发现项
→ 创建任务 → 生成计划 → 批准计划 → 启动任务
→ 查看 Diff / 测试结果 / Review 与最终报告
```

完整步骤见 [快速开始（中文）](docs/QUICKSTART.zh-CN.md)。

## 配置中心

所有用户可见的配置都集中在 **设置页（`/settings`，配置中心）**，共分 6 组：

* **Agent Host（执行器）**：谁在执行任务；
* **Model Provider（模型服务）**：哪个模型服务在执行推理；
* **Execution Profile（执行配置）**：把“哪个 Host + 哪个 Provider + 什么
  预算”组合成一份可复用的配置；
* **安全与权限**：文件范围、Git 提交/推送权限、密钥处理；
* **任务预算**：模型请求上限、是否允许超额付费；
* **日志与诊断**：产品版本、服务状态、数据/日志目录。

每个配置项都带有中文名称、说明、用途、是否必填、默认值、示例、风险提示与
生效时机。密钥只以**引用**形式保存（如 `env:ANTHROPIC_AUTH_TOKEN`），调用时
才解析，界面永远不显示明文。

## 示例体验（开始示例体验）

一键「开始示例体验」会在你的工作区创建一份示例项目副本、导入 AES、校验路径、
运行一次 **审计（Audit）** 并打开结果。示例项目是一个最小的 Python
`httpx` 客户端，其内置任务是为 HTTP 客户端设置**显式连接超时与读取超时**并
补充单元测试。详见 [示例体验流程](docs/EXAMPLE-WORKFLOW.md)。

## 自然语言创建项目（创建新项目）

在「创建新项目」中，你用自然语言描述一个项目，AES 会生成一份**可审查的架构
方案**（目标 / 技术栈 / 模块 / 目录结构 / 数据模型 / 接口设计 / 安全 / 测试 /
部署 / 实施步骤 / 风险 / 开放问题）。批准之前不会写入任何文件；批准后 AES 在
你选择的目录中创建项目骨架、导入项目并创建第一个任务。全程**不会**自动
Commit / Push，也不改动任何全局配置。

## 任务模块

每个任务的流程是：

```text
描述目标 → 生成计划 → 确认范围（批准计划）→ Agent 执行 → 查看结果（事件 / Diff / 测试 / Review / 报告）
```

支持任务模板、允许修改的文件清单、测试命令、取消与重试。**只有在计划批准后
才会启动 Agent**；AES 不会在未经批准计划的情况下自动修改代码或启动 Agent。
审查的批准 / 拒绝都有明确含义：批准记录你的决策并允许创建修复任务或进入
Agent 执行；拒绝记录原因、标记不执行，Findings 与证据原样保留。

## Agent Host + Model Provider 通用架构

```text
AgentHostRegistry（Fixture / Generic Command / Claude Code ...）
ModelProviderRegistry（Deterministic / OpenAI Compatible ...）
ProviderProfileRegistry（Xiaomi MiMo / Custom OpenAI-Compatible ...）
```

* **Agent Host（执行器）** 与 **Model Provider（模型服务）** 都是注册式适配器，
  可在界面动态增减、替换，不绑定任何品牌；
* 首次启动提供 **5 步引导**，用户全程在界面完成，不依赖命令行；
* AES Lab 负责任务编排、计划审批、权限约束、过程证据、Diff、测试、审查与报告。

执行配置见 [EXECUTION-PROFILES.md](docs/EXECUTION-PROFILES.md)。

### 兼容性示例：Claude Code + Xiaomi MiMo

`Claude Code` 是一个 Agent Host 适配器示例，`Xiaomi MiMo` 是一个 Provider
Profile 示例，两者只是众多可接入组合中的一种，**不是平台的默认方案**。接入
步骤见 [CLAUDE-CODE-MIMO-SETUP.md](docs/CLAUDE-CODE-MIMO-SETUP.md)。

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
aes tools detect             # 检测 Agent Host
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
  Xiaomi MiMo Profile）已在开发机通过真实 Gate（真实代码修改、测试、Review），
  但 Clean Windows Gate 仍为 `WAIVED_BY_PRODUCT_OWNER`，不构成正式验收结论；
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
* [执行配置](docs/EXECUTION-PROFILES.md)
* [兼容性示例：Claude Code + Xiaomi MiMo 接入](docs/CLAUDE-CODE-MIMO-SETUP.md)
* [示例体验流程](docs/EXAMPLE-WORKFLOW.md)
* [故障排查](docs/TROUBLESHOOTING.md)

### 原有文档

* [安装（Windows）](docs/getting-started/installation.md)
* [首次运行（原版）](docs/getting-started/first-run.md)
* [快速开始（原版）](docs/getting-started/quick-start.md)
* [便携模式](docs/getting-started/portable-mode.md)
* [项目审计](docs/user-guide/project-audit.md)
* [MCP 与 Coding Agent](docs/user-guide/mcp-and-coding-agents.md)
* [故障排查（原版）](docs/troubleshooting/startup.md)
* [文档索引](docs/README.md)
