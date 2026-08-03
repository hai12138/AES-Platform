# Codex 集成

本页说明如何在 Codex 中启用 AES Lab 1.0.0 能力。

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
aes tools capabilities codex
```

## 集成

```text
aes tools integrate codex --dry-run
```

批准并执行：

```text
aes tools approve <plan-id> --reason "Codex 集成已审阅"
aes tools integrate codex
```

验证：

```text
aes tools verify codex
```

## 安装 Skill

```text
aes skills install <skill-id> --host codex --dry-run
aes skills install <skill-id> --host codex --approval-id <批准-id>
```

## MCP

```text
aes mcp status
aes mcp tools
```

## 卸载

```text
aes tools uninstall codex --approved
```

## 限制

当前为 `FIXTURE_VERIFIED_ONLY`。模型级 Stage 验收未执行前，不得标记为
`RUNTIME_VERIFIED`。
