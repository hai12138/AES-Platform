# Web 会话问题排查

AES Lab 1.0.0 Web 会话异常时，按本页顺序排查。

## 页面无法打开

1. 确认服务已启动：

```text
aes ui status
```

2. 状态为 READY 时，在浏览器访问 http://127.0.0.1:8766（或自定义端口）。

## 始终停留在 Session Bootstrap

* 使用全新浏览器 Profile 或隐身窗口重新访问；
* 确认浏览器没有阻止本地 Cookie；
* 重新生成会话后完成 Setup。

## 会话失效或 401

会话保存在本地内存与本地数据目录。服务重启后需要重新执行 Session
Bootstrap。

## 只能本机访问

Web 服务只监听 127.0.0.1，这是安全设计。局域网内其他设备无法访问，也不
应通过端口转发暴露到公网。

## 重置本地会话状态

谨慎使用：

```text
aes setup reset --approved
```

该操作会清理 Setup 状态但保留数据。

## 相关文档

* [首次运行](../getting-started/first-run.md)
* [启动问题](startup.md)
