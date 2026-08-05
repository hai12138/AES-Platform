# 快速开始（中文）

本页面向第一次接触 AES Lab 的用户，目标是让你尽快完成第一次完整体验：

```text
下载 AES Lab
→ 安装或解压
→ 双击 aes-lab.exe 启动
→ 完成首次引导（5 步）
→ 开始示例体验（一键导入 + 审计）
→ 审查审计结果
→ 创建并执行第一个任务
→ 查看计划、代码修改、测试与 Review
```

> 重要：当前产物是 **NON_STABLE_EXPERIENCE_BUILD（非稳定体验构建）**，
> 不是正式发布。Windows 支持状态为 Limited Support；全量回归与 Clean
> Windows Gate 均为 `WAIVED_BY_PRODUCT_OWNER`，不是 PASS。

## 0. 系统要求

* Windows 10（x86_64）或 Windows 11（x86_64）；
* 独立包不需要安装 Python、Node.js、uv、Docker 或 Git；
* 若要执行真实 Agent 任务，还需要一个可用的 **Agent Host（执行器）** 与一个
  **Model Provider（模型服务）**（OpenAI 兼容端点，含密钥引用）。纯体验
  （不真实调用模型）也可以先使用内置离线组合（Fixture Host + 确定性
  Provider）完成整个流程。

## 1. 下载位置

体验构建通过 GitHub Actions Artifact 分发，不在 Release 页面：

1. 打开 GitHub 仓库页面；
2. 进入 **Actions**；
3. 打开名为 **Experience Build** 的最新成功运行；
4. 在 Artifacts 区域下载：

| Artifact 名称 | 内容 |
| --- | --- |
| `AES-Lab-v1.0.0-rc.4-E3-Experience-Windows-Portable` | 便携版 zip |
| `AES-Lab-v1.0.0-rc.4-E3-Experience-Windows-Installer` | 安装器 exe |
| `AES-Lab-v1.0.0-rc.4-E3-Experience-Metadata` | SHA-256 校验和、体验 Manifest、构建信息 |

> 提示：Artifact 会过期（默认保留 7 天）。下载后建议立即归档。

## 2. SHA-256 校验

从 Metadata Artifact 中下载 `SHA256SUMS.txt`，在 PowerShell 中执行：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-E3-win-x64-setup.exe -Algorithm SHA256
Get-FileHash .\AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip -Algorithm SHA256
```

将输出与 `SHA256SUMS.txt` 逐字比对。不一致时不要安装或解压，按
[故障排查](TROUBLESHOOTING.md) 中“校验和不一致”处理。

## 方式 A：Installer 安装版

双击 `AES-Lab-1.0.0-rc.4-E3-win-x64-setup.exe`：

1. 选择安装目录（默认 `%LOCALAPPDATA%\Programs\AES-Lab`，无需管理员权限）；
2. 选择数据目录（默认 `%LOCALAPPDATA%\AES-Lab\Data`）；
3. 按需勾选开始菜单 / 桌面快捷方式；
4. 安装完成后自动执行健康检查，失败会自动回滚。

启动：双击开始菜单或桌面上的 **AES Lab** 快捷方式（指向 `aes-lab.exe`）。

## 方式 B：Portable 便携版

1. 将 `AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip` 解压到任意目录，例如
   `%USERPROFILE%\Tools\AES-Lab`；
2. 双击目录内的 **`aes-lab.exe`**（自动启动后端并打开浏览器）。

便携版数据保存在便携目录内的 `data` 文件夹，与安装版数据完全隔离。

## 3. 首次启动与 5 步引导

双击 `aes-lab.exe` 后，浏览器会自动打开 AES Lab。第一次访问时：

1. 完成 **Session Bootstrap**（确认仅本机访问）；
2. 完成 **Setup**（创建本地数据库与内置标准）；
3. 进入 **首次引导（Welcome）** 页面——**首次打开永远不会显示空的仪表盘**，
   而是直接进入 5 步引导。按步骤完成：

   ```text
   1. 环境检测      → 点「检测 Host」查看可用的 Agent Host
   2. Agent 配置    → 点「配置执行配置」创建 Host + Provider 组合
   3. Provider 配置 → 点「配置 Provider」填入 Base URL / 模型 / 密钥引用
   4. 导入体验项目  → 点「开始示例体验」一键创建、导入并审计示例项目
   5. 执行第一次任务 → 点「执行任务」进入任务页
   ```

   每一步完成后会显示「已完成」。全部完成或点「稍后完成」后进入首页。

> 所有操作都可在界面完成，不需要使用命令行。CLI（`aes.exe`）是高级用户的
> 入口。

## 4. 开始示例体验

在首次引导第 4 步点「**开始示例体验**」（或项目页 → 创建体验项目），AES 会：

1. 在工作区创建示例项目副本（最小 Python `httpx` 客户端）；
2. 导入 AES 并通过路径校验；
3. 自动运行一次 **审计（Audit）** 并打开审计结果页。

示例项目内置的任务是：为 HTTP 客户端设置显式连接超时与读取超时、补充单元
测试并输出变更说明。详见 [EXAMPLE-WORKFLOW.md](EXAMPLE-WORKFLOW.md)。

## 5. 审查审计结果（批准 / 拒绝）

审计结果页按发现项列出问题与证据。对每个需要处理的发现项，你可以：

* **批准（Approve）**：记录你的决策，该发现项移出待处理；随后可在审查页
  创建修复任务，或直接进入任务流程由 Agent 执行；
* **拒绝（Reject）**：记录原因，该发现项标记为不执行，Findings 与证据原样
  保留。

无论批准还是拒绝，AES 都只记录你的决策，**不会自动修改代码或启动 Agent**。

## 6. 配置 Agent 与 Provider（可选但推荐）

在界面上完成：

* **Hosts 页**：查看已注册的 Agent Host（Fixture / Generic Command /
  Claude Code 等），点「检测」确认可用；
* **Providers 页**：选择 Profile（例如 Xiaomi MiMo 或自定义
  OpenAI-Compatible），填入 Base URL、模型 ID 与密钥引用（如
  `env:ANTHROPIC_AUTH_TOKEN`，界面不显示明文），点「测试连接」；
* **执行配置页**：创建 Host + Provider + 模型的组合，设置模型请求预算。

也可以先用 **Deterministic（离线）Provider + Generic Command Host** 走通流程，
之后再换成真实 Agent + 真实模型。

## 7. 执行第一个任务

1. 打开 **任务** 页，新建任务（目标：为 HTTP 客户端设置显式连接超时与读取
   超时、补充单元测试并输出变更说明）；
2. 选择执行配置，**生成计划**；
3. **批准计划**（未批准前不会启动 Agent）；
4. **启动任务**：Agent 修改代码 → 运行测试 → 生成 Review；
5. 在任务详情查看：

   ```text
   事件（Events） —— 标准化的 HOST / MODEL / POLICY / TEST / DIFF / REVIEW 事件
   Changed Files  —— Diff 与变更文件清单
   Tests Passed   —— pytest 结果
   Review Result  —— AES 审查结论（可批准/拒绝）
   报告           —— 导出的 JSON / Markdown 报告
   ```

体验项目的任务说明与成功判断标准见示例项目的 `README.md` / `TASK.md`。

## 8. 停止与重新启动

* 关闭浏览器窗口即可（后端随 `aes-lab.exe` 退出）；再次双击 `aes-lab.exe`
  重新启动；
* 也可以在终端使用 `aes ui stop` / `aes ui start`；
* 便携版：关闭浏览器后删除便携目录即完全移除。

## 9. 常见失败入口

遇到问题先查看 [故障排查](TROUBLESHOOTING.md)：

* 双击无法启动 / 闪退 / 静默退出；
* 端口 8766 被占用；
* SmartScreen / 未知发布者提示；
* 密钥未设置或鉴权失败；
* Agent Host 未安装或连接失败；
* 任务在预算内未完成（模型请求预算过小或 Host 工具受限）。

## 相关文档

* [首次运行](FIRST-RUN.md)
* [示例体验流程](EXAMPLE-WORKFLOW.md)
* [执行配置](EXECUTION-PROFILES.md)
* [兼容性示例：Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [Agent Host Adapter 开发指南](AGENT-HOST-ADAPTER-DEVELOPMENT.md)
* [Model Provider Adapter 开发指南](MODEL-PROVIDER-ADAPTER-DEVELOPMENT.md)
* [故障排查](TROUBLESHOOTING.md)
