# 更新与回滚

AES Lab 1.0.0 的更新机制面向本地发布源（离线 Bundle），不会在未经批准时
联网下载或安装。

## 检查更新

指定本地发布源目录：

```text
aes update check --release-source <发布源目录>
```

生成更新计划：

```text
aes update plan --release-source <发布源目录>
```

## 应用更新

先 dry-run：

```text
aes update apply --release-source <发布源目录> --dry-run
```

确认后执行：

```text
aes update apply --release-source <发布源目录> --approved
```

应用更新前会自动创建备份。

## 更新状态

```text
aes update status
```

## 回滚

```text
aes update rollback --approved
```

也可指定备份：

```text
aes update rollback --approved --backup-id <backup-id>
```

回滚会把应用与数据恢复到更新前的备份状态。

## 通道管理

```text
aes update channel <channel>
```

## 注意事项

* 更新前务必 `aes backup create`；
* 回滚依赖更新前自动备份；请勿删除该备份；
* 独立运行时（安装器/便携版）请优先使用安装器升级或整体替换便携目录。

## 相关文档

* [备份与恢复](backup-and-restore.md)
* [安装](../getting-started/installation.md)
