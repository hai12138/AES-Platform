# ADR-0003：Knowledge Atom 与 Evidence Graph 契约向后兼容扩展

状态：ACCEPTED
日期：2026-08-02
关联文档：`schemas/knowledge-atom.schema.yaml`（S0 冻结）、`docs/architecture/EVIDENCE-MODEL.md`
（S0 冻结）、`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.3/7.4 节
影响阶段：S4（Knowledge Atomizer 与 Evidence Graph）及后续 S5–S7

## 1. 背景

S4 需要正式知识原子生命周期与 Evidence Graph 基础。冻结契约存在以下缺口：

1. `knowledge-atom.schema.yaml` 的 `review_status` 枚举缺少 `ARCHIVED`
   （S4 生命周期要求归档状态）；
2. Atom 需要记录提取器身份、审核原因、被取代关系与编译运行来源，冻结 Schema 无这些字段；
3. `EVIDENCE-MODEL.md` 的 15 节点/13 边不足以表达编译运行、原子化运行、审核决策、
   实验声明、外部引用等 S4 关系。

## 2. 现有契约不足

* 无 `ARCHIVED` 状态；无 `review_reason`/`supersedes`/`extractor_*`/`prompt_id`/
  `model_name`/`source_compile_run` 字段；
* 证据图无 CompileRun/AtomizationRun/ReviewDecision/ExperimentDeclaration/
  ExternalReference 节点，无 COMPILED_FROM/REFINES/DUPLICATES/RELATED_TO/
  DECLARES_EXPERIMENT/REFERENCES_EXTERNAL/REVIEWED_AS 边。

## 3. 决策

### 3.1 knowledge-atom schema（v1.0 → v1.1）

1. `review_status` 枚举保留 GENERATED/REVIEW_REQUIRED/ACCEPTED/REJECTED/SUPERSEDED，
   追加 `ARCHIVED`（向后兼容：仅新增成员）；
2. 新增可选属性：`review_reason`（string|null）、`supersedes`（string|null，
   被取代原子 id）、`source_compile_run`（string|null）、`extractor_id`（string|null）、
   `extractor_version`（string|null）、`model_name`（string|null）、
   `prompt_id`（string|null）、`created_at`/`updated_at`（date-time|null）；
3. `type` 枚举（13 类驼峰）与 `generation_method`（DETERMINISTIC/MODEL_ASSISTED/MANUAL）
   不变（冻结为准；用户需求中的 SCREAMING_SNAKE 写法映射到冻结驼峰值）；
4. valid 示例追加扩展字段演示；invalid 示例保持无效语义。

### 3.2 证据图契约（EVIDENCE-MODEL 扩展）

1. 节点类型保留全部 15 类冻结值，新增：
   `CompileRun`、`AtomizationRun`、`ReviewDecision`、`ExperimentDeclaration`、
   `ExternalReference`；
2. 边类型保留全部 13 类冻结值，新增：
   `COMPILED_FROM`、`REFINES`、`DUPLICATES`、`RELATED_TO`、`DECLARES_EXPERIMENT`、
   `REFERENCES_EXTERNAL`、`REVIEWED_AS`；
3. 语义说明：用户需求中的 `SUPPORTED_BY` 由冻结 `SUPPORTS` 承担（方向：
   支持方 → 被支持方）；节点命名沿用冻结风格（节点驼峰、边大写）；
4. 允许的（from_type, edge_type, to_type）组合由新增注册表
   `registry/architecture/evidence-edges.yaml` 与代码双重约束。

## 4. 替代方案（否决）

* 用 REJECTED/SUPERSEDED 替代 ARCHIVED：语义不清（归档 ≠ 拒绝/被取代），否决；
* 用 OTHER/通用边表达 S4 关系：丢失类型可追溯性，否决；
* 新建独立 evidence 节点 Schema：增加契约数量，且不解决边类型问题，否决。

## 5. 向后兼容

* 全部既有字段/枚举值/示例语义不变；新增字段 optional；`additionalProperties: true` 兼容；
* EVIDENCE-MODEL 原有 15 节点/13 边与追溯链（validate-traceability-model）保持不变，
  新内容为纯追加；
* `knowledge-atom` valid/invalid 示例仍满足冻结必需字段。

## 6. Schema 版本

* knowledge-atom：v1.0（S0 冻结）→ v1.1（本 ADR）；
* evidence 图契约：v1.0 → v1.1（EVIDENCE-MODEL.md 追加节点/边清单）；
* 版本以本 ADR + git 提交为准；其余 20 个公共 Schema 不变。

## 7. 数据迁移

* 新增 Alembic 0004：atomization_runs、knowledge_atoms、knowledge_atom_sources、
  knowledge_atom_versions、atom_review_queue、atom_review_decisions、evidence_nodes、
  evidence_edges、extraction_diagnostics、extractor_registry（10 张）；
* S1–S3 表不动；升级/降级/往返/迁移前备份/失败回滚有测试。

## 8. 回滚

* 0004 downgrade 删除 S4 表，S1–S3 数据完好；
* Schema 扩展可 git revert（示例同步回退）；
* 已原子化数据随 downgrade 丢弃（S4 无历史价值要求）。

## 9. 下游影响

* S5 Experiment Registry：DECLARES_EXPERIMENT/ExperimentDeclaration 节点为其提供挂载点；
* S6 Standards Compiler：KnowledgeAtom 节点/SUPPORTS 边直接消费；
* S7 检索：knowledge_atoms 内容哈希/结构字段为可重建派生索引的事实来源；
* 不影响 S1–S3 消费者。

## 10. 回归测试

* `tests/contract/test_schemas.py`（21 Schema + 正/反示例）；
* `tests/contract/test_traceability.py`（EVIDENCE-MODEL 15 节点/13 边仍在）；
* 5 项 `aes-dev validate-*`；
* S0–S3 全套回归。
