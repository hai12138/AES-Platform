# 故障排查（Troubleshooting）

本页按统一结构组织：**现象 → 可能原因 → 检查命令 → 解决步骤 → 需要提供的
日志**。涉及删除操作的步骤只针对 AES Lab 明确管理的数据目录；**不要删除
未知的系统目录**。

通用检查入口：

```text
aes system health
aes system diagnostics
aes ui status
```

## 1. 命令不存在

* **现象**：终端提示 `aes` / `aes-lab` 不是可识别的命令。
* **可能原因**：未安装；安装目录未加入 PATH（安装器默认不修改 PATH）；便携
  版未在解压目录内运行；源码模式未执行 `uv sync`。
* **检查命令**：

```text
Get-Command aes -ErrorAction SilentlyContinue
```

* **解决步骤**：
  1. Installer：使用安装目录下的 `aes-lab.exe`（或开始菜单快捷方式）；
  2. Portable：在解压目录内使用 `aes-lab.exe` 或 `aes-lab`；
  3. 源码模式：先 `uv sync`，再在仓库根目录运行 `aes`。
* **需要提供的日志**：`Get-Command aes` 输出、当前工作目录、启动入口。

## 2. 端口占用

* **现象**：`aes ui start` 报端口被占用，或页面打不开。
* **可能原因**：8766 端口被其它程序占用；已有 AES 实例在运行。
* **检查命令**：

```text
aes ui status
Get-NetTCPConnection -LocalPort 8766 -ErrorAction SilentlyContinue
```

* **解决步骤**：
  1. 已有实例：先 `aes ui stop`；
  2. 端口被占用：换端口 `aes ui start --port 8080`；
  3. 确认后打开 http://127.0.0.1:8080。
* **需要提供的日志**：`aes ui status` 输出、端口占用进程信息。

## 3. 服务启动失败

* **现象**：`aes ui start` 退出并输出错误；`aes ui status` 非 `READY`。
* **可能原因**：数据目录不可写；数据库初始化失败；资源缺失；上一次异常退出
  留下运行时锁。
* **检查命令**：

```text
aes system diagnostics
aes install repair
```

* **解决步骤**：
  1. 确认数据目录可写（见 [FIRST-RUN.md](FIRST-RUN.md) 第 7 节）；
  2. 运行 `aes install repair` 重新执行 Setup；
  3. 查看 `logs` 目录最新日志；异常退出产生的 `runtime\aes.lock` 会自动
     识别失效 PID 并恢复。
* **需要提供的日志**：`aes system diagnostics` 输出、`logs` 目录最新日志。

## 4. 健康检查失败

* **现象**：`aes system health` 输出 `overall: DEGRADED` 或 ERROR。
* **可能原因**：`data_dir` / `logs_dir` 不可用；数据库未初始化；Web 资源缺失。
* **检查命令**：

```text
aes system health
aes system info
```

* **解决步骤**：对照健康检查中 ERROR 的组件逐项处理；`data_dir` / `logs_dir`
  ERROR 时确认目录可写并 `aes install repair`；仍失败则按第 3 节收集诊断。
* **需要提供的日志**：`aes system health` 完整输出、`aes system diagnostics`。

## 5. Python / Node 版本不匹配

* **现象**：源码模式下报语法错误、依赖安装失败或前端构建失败。
* **可能原因**：Python 不是 3.12；Node 版本过旧；未安装 uv。
* **检查命令**：

```text
python --version
node --version
uv --version
```

* **解决步骤**：使用 Python 3.12 与当前 Node LTS；执行 `uv sync`；
  前端构建见 `web/package.json`（`pnpm install && pnpm build`）。
* **需要提供的日志**：各版本号、`uv sync` / 构建输出。

## 6. Installer 被安全软件拦截

* **现象**：SmartScreen / 杀毒软件提示未知发布者并阻止运行。
* **可能原因**：二进制未做 Authenticode 签名。
* **检查命令**：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-E1-win-x64-setup.exe -Algorithm SHA256
```

* **解决步骤**：核对 SHA-256 与 `SHA256SUMS.txt` 一致后，选择“更多信息 →
  仍要运行”；不要关闭系统安全功能来运行未知文件。
* **需要提供的日志**：SHA-256 比对结果、拦截提示截图/文本。

## 7. Portable 无法写目录

* **现象**：便携版启动报权限错误或 `data` 目录无法创建。
* **可能原因**：解压到系统保护目录（如 `%ProgramFiles%`）；目录只读。
* **检查命令**：

```text
aes-lab system info
aes-lab system health
```

* **解决步骤**：把便携目录移到用户目录（如 `%USERPROFILE%\Tools\AES-Lab`）
  后重新启动；确认目录可写。
* **需要提供的日志**：`aes-lab system info` 输出、启动错误。

## 8. 配置文件格式错误

* **现象**：Claude Code 启动时提示 settings.json 解析失败；AES 报配置无效。
* **可能原因**：`.claude/settings.json` / `.claude/settings.local.json` JSON
  语法错误；或环境变量映射了非法配置值。
* **检查命令**：

```powershell
Get-Content .claude\settings.local.json -Raw | ConvertFrom-Json
```

* **解决步骤**：修正 JSON 语法；确认 `ANTHROPIC_BASE_URL` 为合法 URL；
  检查是否残留真实 Key（应立即撤销并轮换）。
* **需要提供的日志**：解析错误信息、配置文件（Key 脱敏后）。

## 9. API Key 未设置

* **现象**：Claude Code 报鉴权错误；AES 无模型可用。
* **可能原因**：`.claude/settings.local.json` 中未设置
  `ANTHROPIC_AUTH_TOKEN`；或终端会话未加载环境变量。
* **检查命令**（不打印 Key 本身）：

```powershell
if ($env:ANTHROPIC_AUTH_TOKEN) { "ANTHROPIC_AUTH_TOKEN 已设置" } else { "未设置" }
```

* **解决步骤**：按 [CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md)
  第二步在项目级配置中设置；不要把 Key 提交到版本库。
* **需要提供的日志**：`/status` 输出、错误码（不含 Key）。

## 10. 模型鉴权失败

* **现象**：Claude Code 报 401 Unauthorized。
* **可能原因**：Key 无效、已过期、格式错误（`sk-` / `tp-` 前缀不符）；
  Token Plan 使用了错误的 Base URL。
* **检查命令**：

```text
claude --version
```

* **解决步骤**：在 MiMo 控制台重新生成 Key；核对 Base URL 与 Key 类型匹配；
  确认后重试。
* **需要提供的日志**：错误码 401、请求端点（脱敏后）。

## 11. Xiaomi MiMo 模型不可用

* **现象**：报模型不存在（404）、限流（429）或 400 参数错误。
* **可能原因**：`ANTHROPIC_MODEL` 名称不对；模型已下线；触发 RPM/TPM 限额；
  深度思考多轮工具调用缺少 `reasoning_content` 回传。
* **检查命令**：

```text
claude -p "1+1=?" --model YOUR_MODEL_NAME
```

* **解决步骤**：到 [MiMo 官方文档](https://mimo.mi.com) 核对当前模型 ID；
  429 时等待后重试；400 时按 MiMo 文档处理多轮工具调用问题或更换模型。
* **需要提供的日志**：错误码与响应体（脱敏后）。

## 12. Claude Code 未使用预期模型

* **现象**：`/status` 显示的不是 MiMo 模型。
* **可能原因**：`ANTHROPIC_MODEL` 未设置；被用户级设置覆盖；会话内手动切换
  了模型。
* **检查命令**：Claude Code 会话内输入 `/status`、`/model`。
* **解决步骤**：确认项目级 `.claude/settings.local.json` 生效（项目级优先于
  用户级）；在会话内用 `/model` 切换到 MiMo 模型；无头模式显式
  `--model YOUR_MODEL_NAME`。
* **需要提供的日志**：`/status` 输出。

## 13. Claude Code 找不到 AES

* **现象**：Claude Code 提示 `aes` 命令不存在；MCP 工具不可用。
* **可能原因**：AES 未安装到 PATH；集成未完成；`.mcp.json` 被修改。
* **检查命令**：

```text
aes mcp status
aes tools verify claude-code
```

* **解决步骤**：确保 `aes` 可执行；重新执行
  `aes tools integrate claude-code --target <项目目录> --dry-run` 审阅计划后
  重新集成；确认项目内存在 `.mcp.json`（`mcpServers.aes`）。
* **需要提供的日志**：`aes mcp status`、`aes tools verify claude-code` 输出。

## 14. AES 未识别项目

* **现象**：`aes audit <路径>` 或 `aes migrate plan` 报项目未初始化/无基线。
* **可能原因**：缺少 `.aes/project.yaml`；未建立基线；目录路径错误。
* **检查命令**：

```text
aes project init <项目路径>
aes project baseline <项目路径> --skip-runtime
aes project status
```

* **解决步骤**：按 [EXAMPLE-WORKFLOW.md](EXAMPLE-WORKFLOW.md) 第 2 步初始化
  并建立基线。
* **需要提供的日志**：错误输出、`.aes/project.yaml` 内容（脱敏后）。

## 15. 权限拒绝

* **现象**：读写文件或目录报 Access Denied。
* **可能原因**：目录被其它进程锁定；杀毒软件占用；安装/解压到受保护目录。
* **检查命令**：

```powershell
Test-Path <数据目录>
Get-Item <数据目录> | Select-Object FullName, Attributes
```

* **解决步骤**：先 `aes ui stop`；把目录移到用户目录；确认无安全软件占用。
* **需要提供的日志**：报错路径与错误信息。

## 16. 测试命令失败

* **现象**：`python -m pytest` 报模块找不到或测试失败。
* **可能原因**：未安装依赖；未在示例项目目录运行；测试本身失败。
* **检查命令**：

```text
python -m pytest -q
```

* **解决步骤**：在示例项目目录按 [README](../examples/aes-demo-project/README.md)
  安装依赖（`python -m pip install -e ".[dev]"`）；查看失败用例输出并修复。
* **需要提供的日志**：`pytest` 完整输出。

## 17. 工作区残留

* **现象**：项目目录存在 `.aes/`、`.claude/`、`.mcp.json`、`CLAUDE.md` 托管块
  等文件，不确定是否为项目本身内容。
* **可能原因**：之前的 AES 集成或体验遗留。
* **检查命令**：

```text
aes tools status claude-code
```

* **解决步骤**：用 `aes tools uninstall claude-code --approved` 清理托管内容；
  手动删除 `.claude/settings.local.json`；确认这些文件在版本库中的边界后
  再决定是否提交。
* **需要提供的日志**：`aes tools status claude-code` 输出。

## 18. 日志过大

* **现象**：`logs` 目录占用空间增长过快。
* **可能原因**：长时间运行、错误循环或调试级别日志。
* **检查命令**：

```powershell
Get-ChildItem <日志目录> | Sort-Object Length -Descending | Select-Object -First 5
```

* **解决步骤**：备份并清理旧日志；确认没有错误循环；可用
  `AES_LOG_LEVEL` 环境变量调整日志级别。
* **需要提供的日志**：日志目录占用、最大日志文件前若干行。

## 19. 如何完全卸载

* **现象**：需要彻底移除 AES Lab 及其数据。
* **可能原因**：设备移交、清理、重新体验。
* **检查命令**：先 `aes backup create` 保留数据（如需要）。
* **解决步骤**：
  1. 停止服务：`aes ui stop`；
  2. 保留数据卸载：`aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved`；
  3. 彻底删除（含数据）：`aes uninstall --mode REMOVE_ALL_AES_DATA --approved`；
  4. Portable：删除整个便携目录；
  5. 如曾设置环境变量 `AES_HOME` / `AES_LAB_HOME`，按需移除。
* **需要提供的日志**：`aes uninstall ... --dry-run` 输出（删除前查看）。

## 20. 如何收集最小诊断信息

* **现象**：需要向支持人员提供诊断信息。
* **可能原因**：任何上述故障。
* **检查命令**：

```text
aes system health
aes system diagnostics
aes system support-bundle --target <输出目录>
```

* **解决步骤**：运行上述命令，提供：产品版本（`aes system info`）、模式
  （standard/portable/dev）、健康检查输出、诊断输出或脱敏 support-bundle、
  相关日志片段、复现步骤。**不要**在诊断信息中包含真实 API Key 或 Token。
* **需要提供的日志**：脱敏后的 support-bundle 或诊断 JSON。

## 21. 校验和不一致

* **现象**：下载文件的 SHA-256 与 `SHA256SUMS.txt` 不一致。
* **可能原因**：下载损坏、被篡改、下载了错误文件。
* **检查命令**：

```powershell
Get-FileHash .\AES-Lab-1.0.0-rc.4-E3-win-x64-portable.zip -Algorithm SHA256
```

* **解决步骤**：不要安装/解压；重新从 Actions Artifact 下载并再次校验；
  若仍不一致，停止使用并报告。
* **需要提供的日志**：期望值与实际值（不包含密钥）。

## 22. 任务执行失败（Agent Host / Provider / 预算 / 越界）

* **现象**：任务状态为 `FAILED` 或 `POLICY_VIOLATION`，或执行中终止。
* **可能原因**：
  * Agent Host 未安装或不可用（Hosts 页「检测」失败）；
  * Provider 未配置或鉴权失败（Providers 页「测试连接」失败）；
  * 模型请求预算过小，任务在预算内未完成；
  * Agent 修改了允许范围之外的文件（文件越界）。
* **检查**：任务详情页的失败/违规提示会说明原因（策略违规类型、文件路径、
  或失败信息）；Hosts / Providers 页可做连接测试。
* **解决步骤**：按提示修复后新建任务重试；文件越界时检查
  `TASK.md` 允许范围与执行配置中的文件边界；预算不足时在「执行配置」中调高
  `max_model_requests`（默认 20）。
* **需要提供的日志**：任务详情中的失败提示、事件列表与 `backend.log`。

## 23. Agent 权限分类不可用（Classifier unavailable）

* **现象**：真实 Agent Host（如 Claude Code）执行时提示分类/权限判断不可用，
  导致任务无法自动继续。
* **说明**：AES 的任务流程本身不依赖外部分类器；此现象来自 Agent Host 自身
  的权限决策服务暂时不可用。
* **AES 的处理**：AES 会把运行标记为失败并给出明确提示，不会卡死整个流程；
  你可以更换执行配置（例如换一个 Provider 或 Host）、稍后重试，或先在
  Hosts / Providers 页确认连接正常。
* **避免阻塞**：优先使用允许显式授权/非自动模式的 Host 配置；任务运行失败
  不会影响 AES 其它页面与后续任务。
* **需要提供的日志**：任务详情失败提示与 `backend.log`。

## 相关文档

* [快速开始（中文）](QUICKSTART.zh-CN.md)
* [首次运行](FIRST-RUN.md)
* [Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [示例体验流程](EXAMPLE-WORKFLOW.md)
