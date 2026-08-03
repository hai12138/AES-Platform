# 备份与恢复

AES Lab 1.0.0 的备份覆盖数据目录中的数据库、配置、项目数据与工件。建议在
升级、迁移、卸载或删除数据前备份。

## 创建备份

```text
aes backup create
```

列出备份：

```text
aes backup list
```

查看备份详情：

```text
aes backup inspect <backup-id>
```

## 校验备份

```text
aes backup verify <backup-id>
```

校验失败表示备份不完整或已损坏，不要用于恢复。

## 恢复

恢复是破坏性操作，需要显式批准。建议先 dry-run 查看影响：

```text
aes backup restore <backup-id> --dry-run
```

确认后执行：

```text
aes backup restore <backup-id> --approved
```

恢复前会自动停止运行中的服务并保护当前数据目录。

## 删除备份

```text
aes backup delete <backup-id> --approved
```

删除前请确认不再需要该备份。

## 备份位置

备份保存在数据目录的 `backups` 子目录。安装版默认
`%LOCALAPPDATA%\AES-Lab\Data\backups`；便携版在便携目录的
`data\backups`。

## 恢复演练

建议定期执行：创建备份 → 修改数据 → 恢复到备份 → 确认数据一致性。

## 相关文档

* [更新与回滚](update-and-rollback.md)
* [卸载](uninstall.md)
