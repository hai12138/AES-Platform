# 卸载

卸载默认保留数据目录，重新安装后数据仍然可用。显式删除数据需要二次确认。

## 通过安装器卸载

1. 打开系统设置中的“应用”，选择 AES Lab 1.0.0；
2. 点击卸载；
3. 卸载器默认保留数据目录；只有在明确勾选并二次确认后才会删除数据。

静默卸载（保留数据）：

```text
unins000.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
```

## 通过 CLI 卸载

先查看影响范围：

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved --dry-run
```

执行卸载（保留数据）：

```text
aes uninstall --mode REMOVE_APPLICATION_KEEP_DATA --approved
```

卸载模式：

| 模式 | 删除内容 |
| --- | --- |
| `REMOVE_APPLICATION_ONLY` | 仅应用文件 |
| `REMOVE_APPLICATION_KEEP_DATA` | 应用文件 + 缓存，保留数据 |
| `REMOVE_APPLICATION_AND_CACHE` | 应用文件 + 缓存 |
| `REMOVE_ALL_AES_DATA` | 应用文件 + 缓存 + 数据（危险） |

删除数据前请先 `aes backup create`。

## 安全边界

卸载器只删除 AES 管理目录，绝不会删除用户主目录、系统根目录或工作区根
目录。CLI 卸载通过路径校验保证目标位于受控目录内。

## 便携版

便携版没有卸载器：停止服务后删除整个便携目录即可。删除便携目录不会影响
标准安装数据或其他便携副本。

## 相关文档

* [备份与恢复](backup-and-restore.md)
* [便携模式](../getting-started/portable-mode.md)
