# 首次运行（First Run）

本页说明 AES Lab 1.0.0-rc.4 第一次启动时会发生什么、数据保存在哪里，以及
如何备份、恢复、卸载。页面区分三种运行方式：

| 方式 | 数据根目录（默认） |
| --- | --- |
| Installer 安装版 | `%LOCALAPPDATA%\AES-Lab\Data`（安装时可自定义） |
| Portable 便携版 | 便携目录本身（解压到哪里，数据就在哪里的 `data` 子目录） |
| 源码开发模式 | `~/.aes`（可用 `AES_LAB_HOME` 覆盖产品数据根目录，`AES_HOME` 覆盖领域命令数据根目录） |

> 任何机器上的实际路径都以命令输出为准：`aes system info` 输出
> `data_path`，`aes system diagnostics` 输出运行时诊断。

## 1. 第一次启动时会发生什么

1. 启动：双击 **`aes-lab.exe`**（安装版开始菜单/桌面快捷方式，或便携目录内
   的可执行文件），或在终端运行 `aes ui start`；
2. `aes-lab.exe` 自动启动本地后端、打开浏览器 http://127.0.0.1:8766 并保持
   运行；启动失败时弹出消息框说明原因并给出日志路径；
3. 首次访问进入 **Session Bootstrap** 页面：确认会话仅用于本机访问，点击
   生成会话，完成本地会话初始化；
4. 进入 **Setup** 页面：创建本地 SQLite 数据库、注册内置 Workflow 与
   Canonical Skill、执行健康检查；
5. 完成后进入 **首次引导（Welcome）** 页面——**首次打开永远不会显示空的
   仪表盘**，而是直接进入 5 步引导：

   ```text
   1. 环境检测      —— 检测可用的 Agent Host（执行器）
   2. Agent 配置    —— 创建执行配置（Host + Provider + 模型）
   3. Provider 配置 —— 配置模型服务商（Base URL / 模型 / 密钥引用）
   4. 导入体验项目  —— 一键创建、导入并审计示例项目
   5. 执行第一次任务 —— 生成计划、批准、Agent 修改代码、测试、Review
   ```

   每一步都有明确的操作入口；也可以点「稍后完成」直接进入首页。

Web 服务只监听 `127.0.0.1`，会话保存在本地内存与本地数据目录，不会发送到
任何外部服务。

也可以在终端执行（幂等，重复执行安全）：

```text
aes setup run
aes setup status
```

### 1.1 5 步引导详解

**1. 环境检测**：点击「检测 Host」查看可用的 Agent Host。AES 通过注册中心
列出已注册的执行器（如 Fixture / Generic Command / Claude Code 等），并检测
本机是否可用。

**2. Agent 配置**：点击「配置执行配置」创建执行配置。执行配置把“哪个执行器 +
哪个模型服务 + 什么预算”组合成一份可复用配置（见
[EXECUTION-PROFILES.md](EXECUTION-PROFILES.md)）。

**3. Provider 配置**：点击「配置 Provider」填入 Base URL、模型 ID 与密钥
引用（如 `env:ANTHROPIC_AUTH_TOKEN`）。密钥只以引用形式保存，调用时才解析，
界面不显示明文。

**4. 导入体验项目**：点击「开始示例体验」一键完成“创建工作区副本 → 导入 →
路径校验 → 审计 → 打开结果”（见 [EXAMPLE-WORKFLOW.md](EXAMPLE-WORKFLOW.md)）。

**5. 执行第一次任务**：进入任务页，新建任务 → 生成计划 → 批准计划 → 启动
任务 → 查看事件 / Diff / 测试 / Review / 报告。

### 1.2 如何关闭 / 重新打开引导

* **关闭**：在引导页点「稍后完成（进入首页）」。AES 会在本地数据中记录
  “已跳过引导”，之后进入首页仪表盘；
* **重新打开**：在首页（Dashboard）点击「开始首次引导」（尚未导入项目时），
  或直接在浏览器访问 http://127.0.0.1:8766/welcome。

## 2. 默认监听地址和端口

* 默认监听 `127.0.0.1:8766`（仅本机）；
* 指定端口：`aes ui start --port 8080`；
* 查看状态：`aes ui status`；
* 打开浏览器：`aes ui open`。

## 3. 如何确认服务成功

```text
aes ui status
aes system health
```

`aes ui status` 返回 `status: READY` 且 `api_port` 为实际端口；
`aes system health` 返回 `overall: OK` 即服务正常。

## 4. 初始化数据保存在哪里

数据库、配置、日志、缓存、备份、工件、运行时锁与更新包都放在数据根目录的
对应子目录中：

| 子目录 | 内容 |
| --- | --- |
| `data` | 数据库文件与业务数据 |
| `config` | 配置目录（本版本 CLI 默认不读取独立配置文件，目录保留） |
| `logs` | 日志（含 `launcher.log` 与 `backend.log`） |
| `cache` | 缓存 |
| `artifacts` | 工件（审计报告、评估产物等） |
| `backups` | 备份 |
| `runtime` | 运行时锁文件（`aes.lock`）等 |
| `updates` | 更新包暂存 |
| `temporary` | 临时文件 |

数据库文件默认位置：

* Installer：`%LOCALAPPDATA%\AES-Lab\Data\data\data\aes.sqlite3`；
* Portable：`<便携目录>\data\data\aes.sqlite3`；
* 源码模式：`~/.aes\db\aes.sqlite3`。

> 以上为默认值；以 `aes system info` 输出的 `data_path` 为准。

## 5. 配置文件在哪里

* 本版本 CLI 默认**不读取**独立配置文件（`config` 目录保留给后续版本与
  Host 集成状态）；
* 配置优先级：ENV > PROJECT > USER > DEFAULT；环境变量 `AES_*` 可覆盖配置
  键（例如 `AES_STORAGE_URL`、`AES_LOG_LEVEL`、`AES_HOME`）；
* 项目级配置：`<项目目录>\.aes\project.yaml`（由 `aes project init` 创建）；
* Host 集成配置：项目内的 `CLAUDE.md`（AES 托管块）、`.mcp.json`
  （`mcpServers.aes`）与 `.claude/skills/`（见
  [CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md)）。

## 6. 日志在哪里

* Installer：`%LOCALAPPDATA%\AES-Lab\Data\logs`；
* Portable：`<便携目录>\data\logs`；
* 源码模式：`~/.aes\logs`。

其中 `launcher.log` 记录启动器生命周期，`backend.log` 记录后端与产品日志；
双击入口启动失败时弹出的消息框会给出日志路径。

收集诊断信息：

```text
aes system diagnostics
aes system support-bundle --target <输出目录>
```

`support-bundle` 会输出脱敏后的诊断包，适合提供给支持人员。

## 7. 工作区在哪里

* 工作区（项目目录）由你自己决定：可以是你本机的任意 Agent 项目目录；
* 初始化后项目目录内会生成 `.aes/project.yaml`；
* 迁移产生的 Worktree 由 AES 管理，位于领域数据根目录下的
  `migration-worktrees`（默认在 `~/.aes` 下）。

## 8. 如何修改默认目录

* **安装版**：重新运行安装器，选择新的数据目录（安装器会写入
  `data-dir.txt`）；移动数据目录需要同时更新该文件或重新安装；
* **便携版**：直接整体移动便携目录（含 `data`），移动后数据仍然有效；
* **源码模式**：设置环境变量后启动：

```powershell
$env:AES_LAB_HOME = "$HOME\aes-dev-home"
aes ui start
```

## 9. 如何重新初始化

* 重新运行 `aes setup run` 是幂等的，不会破坏已有数据；
* `aes install repair` 会重新执行 Setup 并检查健康状态；
* `aes setup reset --approved` 当前版本仅返回“已计划”状态，不会删除数据
  （该能力仍在规划中）；
* 需要彻底重建本地数据库时：先 `aes backup create`，停止服务
  （`aes ui stop`），删除数据库文件（见第 4 节默认位置），再
  `aes setup run`。

## 10. 如何安全关闭

```text
aes ui stop
```

会向运行中的服务进程发送终止信号并清理运行时锁。便携版使用
`aes-lab ui stop`。双击启动的窗口在关闭浏览器后即可退出。

## 11. 如何重新启动

```text
aes ui start
```

启动后打开浏览器：`aes ui open`。也可以再次双击 `aes-lab.exe`。

## 12. 如何备份

```text
aes backup create
aes backup list
aes backup verify <backup-id>
```

备份覆盖数据库、配置、项目数据与工件。备份保存在数据根目录的 `backups`
子目录。

## 13. 如何恢复

```text
aes backup restore <backup-id> --dry-run
aes backup restore <backup-id> --approved
```

恢复是破坏性操作，恢复前会自动停止运行中的服务。建议先 dry-run 查看影响。

## 14. 如何卸载

### Installer

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved
```

也可通过系统“应用”卸载；卸载器默认保留数据目录，删除数据需要显式勾选并
二次确认。

### Portable

```text
aes-lab ui stop
```

然后删除整个便携目录。

### 源码模式

停止服务后删除源码目录与数据根目录（`~/.aes` 或 `AES_LAB_HOME` 指向的
目录）。

## 15. 哪些数据会保留

* 默认卸载模式（`REMOVE_APPLICATION_KEEP_DATA`）保留数据目录（数据库、
  配置、日志、备份、工件）；
* 便携版删除目录会删除该副本的全部数据；标准安装数据不受影响；
* 项目目录内由 AES 生成的文件（`.aes/`、`CLAUDE.md` 托管块、
  `.mcp.json`、`.claude/skills/`）属于项目本身，卸载应用不会删除。

## 16. 哪些数据会删除

| 卸载模式 | 删除内容 |
| --- | --- |
| `REMOVE_APPLICATION_ONLY` | 仅应用文件 |
| `REMOVE_APPLICATION_KEEP_DATA` | 应用文件 + 缓存，保留数据 |
| `REMOVE_APPLICATION_AND_CACHE` | 应用文件 + 缓存 |
| `REMOVE_ALL_AES_DATA` | 应用文件 + 缓存 + 数据（危险） |

删除数据前请先 `aes backup create`。卸载器只删除 AES 管理目录，不会删除
用户主目录、系统根目录或工作区根目录。

## 相关文档

* [快速开始（中文）](QUICKSTART.zh-CN.md)
* [示例体验流程](EXAMPLE-WORKFLOW.md)
* [执行配置](EXECUTION-PROFILES.md)
* [兼容性示例：Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [故障排查](TROUBLESHOOTING.md)
* [备份与恢复](operations/backup-and-restore.md)
* [卸载](operations/uninstall.md)
