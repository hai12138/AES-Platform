# AES Lab 开发工具适配架构（ADAPTER ARCHITECTURE）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 12 节  
对应契约：`adapter-capability.schema.yaml`

## 1. 目标

把 AES Lab 的规则、知识、Skill、MCP 能力交付到本机已安装的 Coding Agent，
先检测能力、再选择输出，保证任何工具都能以最合适形态接入。

## 2. Adapter 能力模型

```yaml
supports_skills:
supports_skill_scripts:
supports_mcp_tools:
supports_mcp_resources:
supports_mcp_prompts:
supports_project_instructions:
supports_global_instructions:
supports_hooks:
supports_subagents:
supports_plugins:
supports_noninteractive:
supports_structured_output:
```

`aes tools detect` 读取工具版本与配置并生成 AdapterCapability 记录；
`aes tools integrate` 依据能力选择安装方案；
`aes tools status` 显示已装/未装/可降级状态；
`aes tools uninstall` 恢复配置。

## 3. 首批 Adapter

| Adapter | 目录 |
| --- | --- |
| Claude Code | adapters/claude-code/ |
| Codex | adapters/codex/ |
| GitHub Copilot | adapters/github-copilot/ |
| Cursor | adapters/cursor/ |
| Gemini CLI | adapters/gemini-cli/ |
| Generic Agent Skills | adapters/generic-agent-skills/ |
| AGENTS.md | adapters/agents-md/ |
| MCP-only | adapters/mcp-only/ |
| CLI-only | adapters/cli-only/ |

## 4. 安装与卸载

安装：

1. 检测工具存在与版本；
2. 备份目标配置文件（备份可恢复）；
3. 按能力模型生成输出（Skill / MCP 配置 / AGENTS.md / 规则文件）；
4. 安装（幂等，重复安装不产生重复项）；
5. 验证安装结果。

卸载：

1. 读取安装记录；
2. 移除本工具添加的内容；
3. 从备份恢复原配置；
4. 验证恢复结果。

## 5. 降级策略

```text
原生 Skill + MCP + Hooks
    ↓
原生 Skill + MCP
    ↓
规则文件 + MCP
    ↓
AGENTS.md + MCP
    ↓
AGENTS.md + CLI
    ↓
CLI-only
```

不得因为某工具缺少 Hooks 就拒绝接入。

## 6. 输出形态

* Skill 源：开放 Agent Skills 格式（skills/source/）；
* 编译产物：按目标工具格式（skills/compiled/<tool>/）；
* 规则文件：目标工具可读的规则/指令文件（standards/ 派生）；
* MCP 配置：目标工具的 MCP server 配置（本地 STDIO / Streamable HTTP）；
* AGENTS.md：项目指令；
* CLI：文档与命令说明。

## 7. 与 MCP 的关系

MCP Server（aes-mcp）是能力后端；Adapter 负责把 MCP 端点注册到各工具。
支持 STDIO 与本地 Streamable HTTP 两种传输；只监听本机。

## 8. 验收要点（S11）

* 自动检测；
* 安装幂等；
* 配置备份；
* 卸载恢复；
* MCP 工具可调用；
* 各工具至少完成一项真实审查任务。
