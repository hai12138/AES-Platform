# MCP 与 Coding Agent

AES Lab 1.0.0 通过 MCP Server 与 Host Adapter 连接 Coding Agent Host
（Cursor、Claude Code、Codex 等）。所有集成都是可选的，默认不安装、不注册、
不联网。

## 检测 Host

```text
aes tools detect
```

查看已检测 Host 的能力矩阵：

```text
aes tools capabilities <host>
```

状态总览：

```text
aes tools status
```

## 集成（Install）

集成需要显式批准：

1. 生成计划（dry-run）：

```text
aes tools integrate <host> --dry-run
```

2. 批准计划：

```text
aes tools approve <plan-id> --reason "人工批准"
```

3. 执行集成：

```text
aes tools integrate <host>
```

4. 验证：

```text
aes tools verify <host>
```

## 集成内容

集成可安装：

* Canonical Skill（如 `aes-audit-agent-project` 等）；
* MCP Server 注册（本地 STDIO 或 Streamable HTTP）；
* Host 适配文件（AGENTS.md / 项目配置等）。

安装前请审阅 dry-run 计划，确认改动范围。

## 单独管理 MCP

```text
aes mcp status
aes mcp tools
aes mcp resources
aes mcp prompts
aes mcp doctor
aes mcp protocol-check
```

启动 MCP Server（stdio）：

```text
aes mcp serve
```

## 单独管理 Skill

```text
aes skills list
aes skills inspect <skill-id>
aes skills validate <skill-id>
aes skills test <skill-id>
```

安装 Skill 到指定 Host（需批准）：

```text
aes skills install <skill-id> --host <host> --dry-run
aes skills install <skill-id> --host <host> --approval-id <批准-id>
```

## 卸载集成

```text
aes tools uninstall <host> --approved
```

## 验证状态说明

* `FIXTURE_VERIFIED_ONLY`：仅完成版本探测与 Fixture 级集成验证；
* `RUNTIME_VERIFIED`：完成真实模型级 Host 验证。

各 Host 的当前状态见 [集成文档](../integrations/cursor.md)。

## 相关文档

* [Cursor 集成](../integrations/cursor.md)
* [Claude Code 集成](../integrations/claude-code.md)
* [Codex 集成](../integrations/codex.md)
* [Coding Agent 检测故障排查](../troubleshooting/coding-agent-detection.md)
