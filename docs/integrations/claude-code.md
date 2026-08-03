# Claude Code 集成

本页说明如何在 Claude Code 中启用 AES Lab 1.0.0 能力。

## 验证状态

| 项目 | 状态 |
| --- | --- |
| 版本探测 | 未执行真实版本验证 |
| 集成验证 | Fixture 级 |
| 模型级 Stage | 未执行 |
| 状态标记 | `FIXTURE_VERIFIED_ONLY` |

## 检测

```text
aes tools detect
```

查看能力矩阵：

```text
aes tools capabilities claude-code
```

## 集成

```text
aes tools integrate claude-code --dry-run
```

批准并执行：

```text
aes tools approve <plan-id> --reason "Claude Code 集成已审阅"
aes tools integrate claude-code
```

验证：

```text
aes tools verify claude-code
```

## 安装 Skill

```text
aes skills install <skill-id> --host claude-code --dry-run
aes skills install <skill-id> --host claude-code --approval-id <批准-id>
```

## MCP

```text
aes mcp status
aes mcp tools
```

## 卸载

```text
aes tools uninstall claude-code --approved
```

## 限制

当前为 `FIXTURE_VERIFIED_ONLY`。在真实 Claude Code 环境中执行模型级 Stage
验收前，请勿将集成标记为 `RUNTIME_VERIFIED`。
