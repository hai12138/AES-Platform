# ADR-0002：Source Block 契约向后兼容扩展（双 ID / 块类型 / 结构化定位）

状态：ACCEPTED
日期：2026-08-02
关联文档：`schemas/source-block.schema.yaml`（S0 冻结）、`docs/architecture/DOMAIN-MODEL.md`、
`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.2 节
影响阶段：S3（Book Compiler）及后续 S4–S7

## 1. 背景

S3 需要交付确定性 Book Compiler。最终架构要求两类 Source Block ID：

* `snapshot_block_id`：特定快照的不可变实例；
* `logical_block_id`：用于跨快照内容对齐。

同时 S3 块类型清单超出 S0 冻结的 14 值枚举，且 Source Location 需要结构化行/列与
AST 路径。S0 冻结 Schema 只定义了 `source_block_id`（推荐形式
`AAB:<commit>:<file>:<heading-hash>:<ordinal>`）与 14 值 `block_type` 枚举、
字符串 `source_location`。按阶段协议，扩展冻结契约必须先提交 ADR 并保证向后兼容。

## 2. 现有契约不足

1. 单 ID 无法同时表达"跨快照内容身份"与"特定快照不可变实例"；
2. `block_type` 枚举缺少 DOCUMENT/FRONT_MATTER/SECTION/LIST_ITEM/TABLE_ROW/HTML_BLOCK/
   EXPERIMENT_DECLARATION/EXPERIMENT_STEP/METRIC_DECLARATION/LICENSE_REFERENCE/
   UNKNOWN_BLOCK/LINK_REFERENCE/EXTERNAL_REPOSITORY_REFERENCE；
3. `source_location` 仅 `file:start-end` 字符串，缺少列、AST 路径与双内容哈希字段；
4. 无跨快照对齐映射的正式载体。

## 3. 决策

1. **`source_block_id` 语义冻结为 snapshot_block_id**：特定快照不可变实例，
   冻结 pattern `^AAB:[a-f0-9]{40}:.+:.+:[0-9]+$` **不变**（40 位指 commit SHA，
   整个 ID 不是 40 位字符）；推荐形式 `AAB:<commit>:<file>:<heading-hash>:<ordinal>` 不变；
2. **新增可选属性 `logical_block_id`**（跨快照内容对齐）：
   格式 `AABL:<file>:<heading-hash>:<norm-hash-32>:<occurrence>`，
   pattern `^AABL:.+:.+:[a-f0-9]{32}:[0-9]+$`；
3. **`block_type` 枚举向后兼容扩展**：保留全部冻结值
   （HEADING/PARAGRAPH/LIST/TABLE/CODE_BLOCK/QUOTE/LINK/IMAGE_REFERENCE/SVG/FORMULA/
   FOOTNOTE/EXPERIMENT_DESCRIPTION/EXTERNAL_REPOSITORY_MAP/OTHER），新增
   DOCUMENT/FRONT_MATTER/SECTION/LIST_ITEM/TABLE_ROW/HTML_BLOCK/EXPERIMENT_DECLARATION/
   EXPERIMENT_STEP/METRIC_DECLARATION/LICENSE_REFERENCE/UNKNOWN_BLOCK/LINK_REFERENCE/
   EXTERNAL_REPOSITORY_REFERENCE；
   * 语义分工：冻结 `LINK` = 内联链接；新增 `LINK_REFERENCE` = 引用式链接；
     冻结 `EXTERNAL_REPOSITORY_MAP` = 附录外部仓库映射块；新增
     `EXTERNAL_REPOSITORY_REFERENCE` = 单个外部仓库引用；
4. **新增可选结构化定位字段**：start_line/end_line/start_col/end_col/ast_path/
   raw_content_hash/normalized_content_hash；冻结 `source_location` 字符串格式保持，
   与结构化字段并存（前者兼容既有消费者）；
5. **不新增 Schema 文件**：`schemas/` 数量保持 21（EXPECTED_SCHEMA_COUNT 不变）；
6. `block_identity_mappings` 表作为跨快照对齐映射的正式载体（0003 迁移创建）。

## 4. 替代方案（否决）

* 把 `source_block_id` 重新解释为 logical ID、另建 snapshot ID：破坏冻结 pattern 语义，
  否决；
* 新建独立 logical-block Schema 文件：增加契约数量与维护面，且不解决同一块的双身份问题，
  否决；
* 枚举不加值、用 OTHER 承载新类型：丢失类型可追溯性，否决。

## 5. 向后兼容

* 既有 valid/invalid 示例语义不变；valid 示例追加 `logical_block_id` 与结构化定位字段
  演示扩展（仍满足冻结必需字段）；
* 所有新增属性 optional，`additionalProperties: true` 已允许；
* 枚举仅增加成员，不改变既有成员含义；
* `source_location` 既有消费者不受影响。

## 6. Schema 版本

* source-block 契约扩展：v1.0（S0 冻结）→ v1.1（本 ADR）；
* Schema 文件本身无版本字段，版本以本 ADR + git 提交为准；
* 其他 20 个公共 Schema 不变。

## 7. 数据迁移

* 新增 Alembic 0003：`compile_runs`、`source_documents`、`source_blocks`、
  `source_block_edges`、`source_block_annotations`、`source_resources`、
  `compile_diagnostics`、`block_identity_mappings` 八张表；
* S2 九张来源表不动；`source_blocks.logical_block_id` 建立索引；
* 升级/降级/往返/迁移前备份/失败回滚有测试。

## 8. 回滚

* 0003 downgrade 删除 S3 表，S2 数据完好；
* Schema 扩展可 git revert（示例同步回退）；
* 已编译数据随 downgrade 丢弃（S3 无历史价值要求；S4 起知识层另行保留证据）。

## 9. 下游影响

* S4 Knowledge Atomizer：以 `logical_block_id` 做跨快照对齐，以 snapshot_block_id 做证据引用；
* S6 规范候选/证据等级引用 block id 不受影响；
* S2 Source Diff 消费者不受影响；
* `aes-dev validate-schemas`/`validate-traceability-model` 保持绿色（补充回归）。

## 10. 回归测试

* `tests/contract/test_schemas.py`（21 Schema + 正/反示例）；
* `tests/contract/test_traceability.py`（source-block 必需字段不变）；
* `uv run aes-dev validate-schemas` 等 5 项校验；
* S0/S1/S2 全套测试回归。
