# Cursor 集成

本页说明如何在 Cursor 中启用 AES Lab 1.0.0 能力。

## 验证状态

| 项目 | 状态 |
| --- | --- |
| 版本探测 | Cursor 3.12.17 x64 已确认 |
| 集成验证 | Fixture 级（计划/安装/验证/卸载）已通过 |
| 模型级 Stage | 未执行 |
| 状态标记 | `FIXTURE_VERIFIED_ONLY` |

## 检测

```text
aes tools detect
```

确认 Cursor 被识别后查看能力矩阵：

```text
aes tools capabilities cursor
```

## 集成

```text
aes tools integrate cursor --dry-run
```

审阅计划后批准并执行：

```text
aes tools approve <plan-id> --reason "Cursor 集成已审阅"
aes tools integrate cursor
```

验证：

```text
aes tools verify cursor
```

## 安装 Skill

```text
aes skills install <skill-id> --host cursor --dry-run
aes skills install <skill-id> --host cursor --approval-id <批准-id>
```

## 验证 Skill

```text
aes skills test <skill-id>
```

## MCP

Cursor 可通过 MCP 使用 AES 工具：

```text
aes mcp status
aes mcp tools
```

## 卸载

```text
aes tools uninstall cursor --approved
```

## 限制

* 当前为 Fixture 级验证，尚未在真实模型会话中完成完整 Stage 验收；
* 安装前请审阅 dry-run 计划，确认写入位置与改动范围。
