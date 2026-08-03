# 项目迁移（Project Migration）

AES Lab 1.0.0 的迁移能力将审计发现的差距转化为受控、分阶段、可回滚的改造。

## 流程概览

```text
审计 → 差距清单 → 迁移计划 → 批准 → 分阶段执行 → 验证 → 提交
```

## 生成迁移计划

```text
aes migrate plan <项目路径>
```

查看计划详情：

```text
aes migrate inspect <plan-id>
```

## 批准计划

```text
aes migrate approve <plan-id> --reason "人工批准"
```

## 分阶段执行

迁移按 Stage 拆分，每个 Stage 独立执行、验证与提交：

```text
aes migrate stage-plan <plan-id>
aes migrate stage-approve <stage-id>
aes migrate stage-run <stage-id>
aes migrate stage-verify <stage-id>
aes migrate stage-commit <stage-id>
```

查看阶段列表与状态：

```text
aes migrate stages <plan-id>
aes migrate stage-status <stage-id>
```

## 回滚

阶段未提交前可以回滚：

```text
aes migrate stage-rollback <stage-id>
```

已提交阶段需要对比与人工评估后决定是否整体回退；回滚前请先
`aes backup create`。

## Worktree 隔离

默认迁移在受控 Worktree 中执行，主工作区不会被直接修改：

```text
aes worktree list
aes worktree inspect <worktree-id>
```

清理不再使用的 Worktree：

```text
aes worktree cleanup
```

## 迁移对比

```text
aes migrate compare <plan-id>
```

对比迁移前后差异，确认改造符合计划且未引入非预期变更。

## 相关文档

* [项目审计](project-audit.md)
* [运行时评估](runtime-evaluation.md)
* [备份与恢复](../operations/backup-and-restore.md)
