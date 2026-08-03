# Coding Agent 检测问题排查

AES Lab 1.0.0 未检测到 Coding Agent Host 或集成异常时，按本页顺序排查。

## 未检测到 Host

1. 确认 Host 已安装且可被命令行发现；
2. 重新执行检测：

```text
aes tools detect
```

3. 查看详细状态：

```text
aes tools status
aes tools doctor
```

## 能力矩阵异常

```text
aes tools capabilities <host>
```

若声明能力包含 UNKNOWN，说明 Host 适配数据不完整，需要先修复适配器。

## 集成失败

* 使用 dry-run 查看完整计划：

```text
aes tools integrate <host> --dry-run
```

* 确认批准状态：

```text
aes tools status
```

* 修复集成：

```text
aes tools repair <host>
```

## 验证状态说明

* `FIXTURE_VERIFIED_ONLY`：仅完成版本探测与 Fixture 级验证；
* `RUNTIME_VERIFIED`：完成真实模型级 Host 验证。

未验证的 Host 不会被标记为 `RUNTIME_VERIFIED`；请以
发布物中的 `compatibility-manifest.json` 为准。

## MCP 无法连接

```text
aes mcp doctor
aes mcp protocol-check
```

确认 MCP Server 注册与协议版本匹配。

## 相关文档

* [MCP 与 Coding Agent](../user-guide/mcp-and-coding-agents.md)
* [Cursor 集成](../integrations/cursor.md)
