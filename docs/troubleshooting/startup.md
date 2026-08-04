# 启动问题排查

AES Lab 1.0.0 启动异常时，按本页顺序排查。

## 应用无法启动

1. 双击开始菜单 / 桌面中的 **AES Lab**，或安装目录下的 `aes-lab-launcher.exe`；
   若双击后出现错误提示框，按提示处理（端口占用、资源缺失、健康检查超时）；
2. 查看启动日志 `launcher.log` 与 `backend.log`（数据目录的 `data\logs`）；
3. 运行健康检查：

```text
aes system health
```

3. 收集诊断信息：

```text
aes system diagnostics
```

4. 需要支持时生成脱敏支持包：

```text
aes system support-bundle --target <输出目录>
```

## 端口被占用

默认端口 8766 被占用时：

```text
aes ui start --port 8080
```

启动前检查端口：

```text
aes ui status
```

## 提示“另一个实例正在运行”

数据目录下存在运行时锁（`runtime\aes.lock`）。请先停止旧实例：

```text
aes ui stop
```

若旧实例已崩溃但锁仍存在，应用会自动识别失效 PID 并恢复。

## 健康检查异常

健康检查中 `data_dir` / `logs_dir` 为 ERROR 时：

* 确认数据目录可写；
* 运行修复：

```text
aes install repair
```

## SmartScreen / 未知发布者

当前发布未做 Authenticode 签名，Windows 可能提示未知发布者：

* 下载后先校验 SHA-256 校验和；
* 确认无误后选择“更多信息 → 仍要运行”。

## 安装失败自动回滚

安装器在安装后自动执行健康检查；失败时会自动卸载已安装文件并回滚。请
查看安装日志（`/LOG=` 参数）确认失败原因。

## 相关文档

* [Web 会话](web-session.md)
* [安装](../getting-started/installation.md)
