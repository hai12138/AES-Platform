# 兼容性示例：Claude Code + Xiaomi MiMo 接入

> 本页是一份**兼容性示例**：Claude Code 是 Agent Host（执行器）适配器示例，
> Xiaomi MiMo 是 Provider Profile（模型服务资料）示例。AES Lab 是通用 Agent
> 开发治理平台，二者都不是默认选择，也不是专用方案——同机制可接入任意
> Agent Host 与任意 OpenAI 兼容模型服务。

本页说明如何在 AES Lab 1.0.0-rc.4 体验构建中，把 Claude Code 与 Xiaomi MiMo
作为一组真实可用的兼容组合接入平台。

## 角色与边界

```text
Claude Code    = 兼容示例 Host（执行任务、调用工具、运行测试）
Xiaomi MiMo    = 兼容示例模型服务（Anthropic 兼容 API）
AES Lab        = 项目级计划、约束、执行证据与审查流程
```

三者各司其职：

* **Claude Code** 是运行在项目目录里的一个 Coding Agent Host 适配器示例；
* **Xiaomi MiMo** 通过 Claude Code 支持的 Anthropic 兼容端点提供模型推理；
* **AES Lab** 通过项目级集成（Skill、MCP、托管指令块）约束 Host 的行为，
  并负责计划、执行证据与审查。

## 真实支持能力说明（重要）

* AES Lab 通过通用 **Agent Host / Model Provider 架构**真实执行 Claude Code
  任务（`claude -p`）：Hosts 页检测 → Providers 页配置 → 执行配置页组合 →
  任务页执行。真实组合 Gate 已在开发机通过（真实代码修改、测试、Review），
  Claude Code 不是唯一 Host、Xiaomi MiMo 不是唯一 Provider；
* Claude Code 通过 Anthropic 兼容环境变量
  `ANTHROPIC_BASE_URL` / `ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_MODEL` 接入
  Provider；AES 解析 Provider 配置后注入，Key 仅存会话内存；
* 本页不要求修改你的全局 Claude Code 配置（`~/.claude/settings.json`），
  全部使用项目级配置或 AES 注入。

## 推荐方式：通过 AES 执行配置（无需手动改配置）

1. 在 **Providers 页**：选择 Profile（`xiaomi-mimo` 或自定义
   OpenAI-Compatible），填入 Base URL、模型 ID 与 API Key，点「测试连接」；
2. 在 **执行配置页**：创建 `Host=Claude Code + Provider + 模型` 组合，
   设置模型请求预算（默认 20）；
3. 在 **任务页**：导入体验项目 → 新建任务 → 生成并批准计划 → 启动任务，
   AES 自动以 `claude -p` 执行并收集事件 / Diff / 测试 / Review。

> Xiaomi MiMo 是一个 **Provider Profile**（openai-compatible adapter），
> 不是平台唯一模型。同机制可接入任意 OpenAI-compatible 服务。

## 手动接入（可选，高级）

## 前提条件

1. 已完成 [首次运行](FIRST-RUN.md)，AES Lab 可访问（`aes system health`
   返回 `overall: OK`）；
2. 已安装 Claude Code CLI，并确认：

```text
claude --version
```

3. 已获得 Xiaomi MiMo API Key：

* 按量付费：在 [MiMo 开放平台](https://platform.xiaomimimo.com) 创建 API Key，
  格式 `sk-xxxxx`；
* Token Plan：订阅后在控制台获取专属 Base URL 与 Key，格式 `tp-xxxxx`。

> 任何示例配置都不得写入真实 Key。请把真实 Key 视为机密，只放在不会提交到
> 版本库的本地文件中。

## 第一步：把 AES Lab 集成进 Claude Code（项目级）

在示例项目目录（例如 `%USERPROFILE%\AES-Experiences\aes-demo-project`）执行：

```text
aes tools detect
aes tools capabilities claude-code
aes tools integrate claude-code --target <示例项目目录> --dry-run
```

审阅 dry-run 输出中的计划（将创建/修改的文件、托管块、MCP 配置），批准：

```text
aes tools approve <plan-id> --reason "审阅通过，开始 Claude Code 体验"
```

执行集成：

```text
aes tools integrate claude-code --target <示例项目目录> --approval-id <批准-id>
```

集成会在项目内写入（不会修改你的全局配置）：

| 文件 | 内容 |
| --- | --- |
| `.claude/skills/aes-lab/SKILL.md` | AES Canonical Skill |
| `.claude/skills/aes-lab/plugin.json` | Claude Code 插件元数据 |
| `CLAUDE.md` | AES 托管指令块（约束行为） |
| `.mcp.json` | `mcpServers.aes`，指向 `aes mcp serve --transport stdio` |

验证集成：

```text
aes tools verify claude-code
aes mcp status
aes mcp tools
```

## 第二步：把 Xiaomi MiMo 接到 Claude Code（项目级）

在示例项目目录下创建（或编辑）`.claude/settings.local.json`：

```json
{
  "env": {
    "ANTHROPIC_BASE_URL": "YOUR_MIMO_BASE_URL",
    "ANTHROPIC_AUTH_TOKEN": "YOUR_MIMO_API_KEY",
    "ANTHROPIC_MODEL": "YOUR_MODEL_NAME",
    "ANTHROPIC_SMALL_FAST_MODEL": "YOUR_SMALL_MODEL_NAME"
  }
}
```

占位符说明：

* `YOUR_MIMO_BASE_URL`：MiMo 的 **Anthropic 兼容**端点。官方文档给出的
  默认值（以 MiMo 控制台为准）：
  * 按量付费：`https://api.xiaomimimo.com/anthropic`；
  * Token Plan：`https://token-plan-cn.xiaomimimo.com/anthropic`（以订阅页
    显示为准）；
* `YOUR_MIMO_API_KEY`：你的 MiMo API Key（`sk-xxxxx` 或 `tp-xxxxx`）；
* `YOUR_MODEL_NAME`：MiMo 平台提供的模型 ID。示例：`mimo-v2.5-pro`（以
  [MiMo 官方文档](https://mimo.mi.com) 当前模型列表为准）；
* `YOUR_SMALL_MODEL_NAME`（可选）：后台小模型，同样使用 MiMo 模型 ID。

> 为什么用 `.claude/settings.local.json`：它是项目级且通常不提交到版本库，
> 不会污染你的全局 Claude Code 配置，也不会把 Key 提交出去。

如果你不想写配置文件，也可以在启动 Claude Code 的终端里临时设置（仅当前
会话有效）：

```powershell
$env:ANTHROPIC_BASE_URL = "YOUR_MIMO_BASE_URL"
$env:ANTHROPIC_AUTH_TOKEN = "YOUR_MIMO_API_KEY"
$env:ANTHROPIC_MODEL = "YOUR_MODEL_NAME"
claude
```

## 第三步：验证当前实际使用的模型

在 Claude Code 交互会话中输入：

```text
/status
/model
```

`/status` 会显示当前模型与连接信息；`/model` 可切换模型。无头模式可显式
指定模型：

```text
claude -p "你好，请确认你正在使用的模型名称" --model YOUR_MODEL_NAME
```

用 `aes tools verify` 确认 AES 集成状态：

```text
aes tools verify claude-code
```

## 第四步：判断请求是否真的经过 Xiaomi MiMo

* 在 [MiMo 控制台](https://platform.xiaomimimo.com) 的用量/调用记录中查看
  是否有来自本次会话的请求（最可靠）；
* 运行 `claude --debug` 并观察请求发送的 Base URL 是否为 MiMo 端点
  （不要把包含 Token 的完整输出贴到公开位置）；
* 临时把 `ANTHROPIC_BASE_URL` 改成一个无效地址，若 Claude Code 立即报
  连接错误，说明请求确实发往该端点；验证后恢复正确值。

## 第五步：超时、限额与模型不可用时的处理

* **限额**：MiMo 按模型设置 RPM / TPM 限制（见控制台“定价与限流”）。429
  响应表示触发限流，等待片刻后重试，或降低并发；
* **鉴权失败**：401 表示 API Key 无效或未设置，检查
  `ANTHROPIC_AUTH_TOKEN` 与 Key 格式；
* **模型不可用**：404/模型不存在表示 `ANTHROPIC_MODEL` 名称不对，去
  [MiMo 官方文档](https://mimo.mi.com) 核对当前模型 ID；
* **超时**：模型推理超时请先确认网络可达 MiMo 端点，再检查是否触发限流；
* **Agent 多轮工具调用**：MiMo 官方文档提示，启用深度思考的模型在 Agent
  多轮对话中需要回传 `reasoning_content`，否则可能返回 400。若 Claude Code
  连续工具调用出现 400，请查阅 MiMo 文档的最新处理方式，必要时更换模型或
  关闭深度思考；
* **临时不可用**：不要反复重试导致限流升级；记录错误信息后等待
  （建议指数退避），或切换可用模型。

## 第六步：如何移除体验配置

```text
aes tools uninstall claude-code --approved
```

该命令移除 AES 托管块、`.mcp.json` 中的 `aes` 条目与 `.claude/skills/`
目录。随后手动删除项目内的 `.claude/settings.local.json`，并检查
`CLAUDE.md` 是否恢复原样（如有其它内容）。

## 第七步：如何避免污染现有 Claude Code 环境

* 始终使用项目级作用域（`--scope project`，默认）；
* 不修改 `~/.claude/settings.json`；
* 真实 Key 只放 `.claude/settings.local.json`（加入 `.gitignore`）；
* AES 集成只写项目内文件，且 `.mcp.json` 只合并 `aes` 服务键；
* 体验结束后执行第六步清理。

## 参考文档

* [Claude Code 设置（官方）](https://code.claude.com/docs/en/settings)
* [Claude Code 环境变量（官方）](https://code.claude.com/docs/en/env-vars)
* [Xiaomi MiMo API 开放平台（官方）](https://mimo.mi.com)
* [Claude Code 集成（AES Lab）](integrations/claude-code.md)
