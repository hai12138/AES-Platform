# AES Lab 存储模型（STORAGE MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 5.2、6、7.1 节

## 1. 原则

```text
SQLite：系统事实来源（system of record）
LanceDB：可重建的派生索引，不保存唯一事实
本地文件系统：快照、原始文档、实验产物、报告、更新包、备份
```

默认不要求 Docker。

## 2. SQLite 事实来源

数据库分区（同一 SQLite 文件或按职责分库，由 S1 固化）：

* 系统配置；
* 来源元数据（SourceSnapshot / SourceFile / SourceBlock 元数据）；
* 知识元数据（KnowledgeAtom 与审核状态）；
* 证据关系（节点表、边表）；
* 规范（RuleCandidate / StandardRule / Profile / Exemption / RuleMigration）；
* 实验状态（Experiment / ExperimentRun / EvidenceArtifact）；
* 项目报告（ProjectInventory / ValidationResult / EvaluationResult / MigrationPlan / ProjectLock）；
* FTS5 全文索引。

证据图谱第一版与最终本地版均采用 SQLite 节点表和边表实现，不强制引入 Neo4j。

## 3. LanceDB 派生索引

* 仅保存向量嵌入与检索辅助数据；
* 可由 SQLite 事实重建（rebuild 命令）；
* 不承载唯一事实；
* 重建失败不影响事实层。

## 4. 本地文件系统布局

```text
~/.aes/
├── config/            # 用户配置（不静默覆盖）
├── sources/ai-agent-book/
│   ├── snapshots/<commit-sha>/
│   ├── mirrors/
│   ├── manifests/
│   ├── licenses/
│   └── current.json
├── db/                # SQLite
├── indexes/lancedb/   # 可重建派生索引
├── artifacts/         # 实验产物与证据
├── reports/
├── updates/           # 更新包与备份
├── backups/
└── logs/
```

项目侧（被治理项目）不写入 `~/.aes`；改造在 Git Worktree 中进行。

## 5. 事务与文件事务

* SQLite 事务：原子性、回滚；
* 文件事务：写入临时文件 → 校验 → 原子替换；失败回滚；
* 跨库/跨文件操作记录操作日志，支持恢复；
* 路径安全：所有路径解析限制在白名单根内。

## 6. 备份与恢复

* 备份范围：SQLite + 关键文件（快照清单、规范、锁定、更新包）；
* 备份策略：更新前自动备份；支持手动备份；
* 恢复：`aes update rollback` 与灾难恢复路径；
* 备份校验：内容哈希 + 恢复演练。

## 7. 迁移（Alembic）

* 数据库版本由 Alembic 管理；
* Schema 变更带迁移脚本（standards/migrations/ 与更新包内 migration plans）；
* 迁移前自动备份；
* 迁移失败回滚并报告；
* 项目锁定版本在迁移前做兼容性检查。

## 8. 数据生命周期

* 快照不可变：不覆盖、不原地修改；
* 派生索引可重建；
* 删除操作默认软删除 + 审计；
* 证据删除必须可追溯（保留审计记录）。

## 9. 验收要点（S1）

* 配置层级正确；
* 事务回滚正确；
* 路径安全（越界访问被拒绝）；
* Windows、Linux、macOS 路径语义一致；
* 数据库迁移可执行、可回滚。
