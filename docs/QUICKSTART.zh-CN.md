# 快速开始（中文）

本页面向第一次接触 AES Lab 的用户，目标是在 10～20 分钟内完成第一次体验：

```text
下载 AES Lab
→ 安装或解压
→ 双击启动
→ 完成首次引导（5 步）
→ 导入体验项目
→ 执行第一次 Agent Coding 任务
→ 查看计划、代码修改、测试与 Review
```

> 重要：当前产物是 **NON_STABLE_EXPERIENCE_BUILD（非稳定体验构建）**，
> 不是正式发布。Windows 支持状态为 Limited Support；全量回归与 Clean
> Windows Gate 均为 `WAIVED_BY_PRODUCT_OWNER`，不是 PASS。

## 0. 系统要求

* Windows 10（x86_64）或 Windows 11（x86_64）；
* 独立包不需要安装 Python、Node.js、uv、Docker 或 Git；
* 若要执行真实 Agent Coding 任务，还需要一个可用的 **Agent Host**（例如
  Claude Code CLI）与一个模型服务（OpenAI 兼容端点，含 API Key）。
  纯体验（不真实调用模型）也可以先使用内置离线组合完成流程。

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

启动：双击开始菜单或桌面上的 **AES Lab** 快捷方式。

## 方式 B：Portable 便携版

1. 将 `AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip` 解压到任意目录，例如
   `%USERPROFILE%\Tools\AES-Lab`；
2. 双击目录内的 `aes-lab-launcher.exe`（自动启动后端并打开浏览器）。

便携版数据保存在便携目录内的 `data` 文件夹，与安装版数据完全隔离。

## 3. 完成首次引导（5 步）

浏览器会自动打开 AES Lab。第一次访问时：

1. 完成 **Session Bootstrap**（确认仅本机访问）；
2. 完成 **Setup**（创建本地数据库与内置标准）；
3. 进入 **首次引导** 页面，按步骤完成：

   ```text
   1. 环境检测      → 点「检测 Host」查看可用的 Agent Host
   2. Agent 配置    → 点「配置执行配置」创建 Host + Provider 组合
   3. Provider 配置 → 点「配置 Provider」填入 Base URL / 模型 / Key 引用
   4. 导入体验项目  → 点「创建体验项目」一键生成并导入示例项目
   5. 执行第一次任务 → 点「执行任务」进入任务页
   ```

   每一步完成后会显示「已完成」。全部完成或点「稍后完成」后进入首页。

> 所有操作都可在界面完成，不需要使用命令行。CLI 是高级用户的入口。

## 4. 配置 Agent 与 Provider（可选但推荐）

在界面上完成：

* **Hosts 页**：查看已注册的 Agent Host（Fixture / Generic Command / Claude
  Code 等），点「检测」确认可用；
* **Providers 页**：选择协议与 Profile（例如 Xiaomi MiMo 或自定义
  OpenAI-Compatible），填入 Base URL、模型 ID 与 API Key（Key 只保存在本地
  会话内存，不写入仓库），点「测试连接」；
* **执行配置页**：创建 Host + Provider + 模型的组合，设置模型请求预算。

也可以先用 **Deterministic（离线）Provider + Command Host** 走通流程，
之后再换成真实 Agent + 真实模型。

## 5. 执行第一次 Agent Coding 任务

1. 打开 **任务** 页，新建任务（目标：为 HTTP 客户端设置显式连接超时与读取
   超时、补充单元测试并输出变更说明）；
2. 选择执行配置，**生成计划**；
3. **批准计划**；
4. **启动任务**：Agent 修改代码 → 运行测试 → 生成 Review；
5. 在任务详情查看：

   ```text
   Changed Files   —— Diff 与变更文件清单
   Tests Passed    —— pytest 结果
   Review Result   —— AES 审查结论（可批准/拒绝）
   ```

体验项目的任务说明与成功判断标准见示例项目的 `README.md` / `TASK.md`。

## 6. 停止与重新启动

安装版：关闭浏览器窗口即可（后端随启动器退出）；再次双击快捷方式重新启动。
便携版：关闭浏览器后删除便携目录即完全移除。

## 7. 常见失败入口

遇到问题先查看 [故障排查](TROUBLESHOOTING.md)：

* 双击无法启动 / 闪退；
* 端口 8766 被占用；
* SmartScreen / 未知发布者提示；
* API Key 未设置或鉴权失败；
* Agent Host 未安装或连接失败；
* 任务在预算内未完成（模型请求预算过小或 Host 工具受限）。

## 相关文档

* [首次运行](FIRST-RUN.md)
* [示例体验流程](EXAMPLE-WORKFLOW.md)
* [Agent Host Adapter 开发指南](AGENT-HOST-ADAPTER-DEVELOPMENT.md)
* [Model Provider Adapter 开发指南](MODEL-PROVIDER-ADAPTER-DEVELOPMENT.md)
* [执行配置](EXECUTION-PROFILES.md)
* [Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [故障排查](TROUBLESHOOTING.md)
