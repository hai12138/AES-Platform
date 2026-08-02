# AES Lab 证据模型（EVIDENCE MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.4、7.5 节  
对应契约：`evidence.schema.yaml`、`standard-rule.schema.yaml`、`validation-result.schema.yaml` 等  
机器校验：`uv run aes-dev validate-traceability-model`

## 1. 目的

证据模型保证产品内任何结论都能回答“它从哪里来、被什么支持、被什么否定”：

* 规范必须有原文与实验支撑；
* Skill 的完成结论必须来自 Validator 或 Evaluation Result；
* 项目校验报告必须带文件与行号证据；
* 改造建议必须可追溯到具体规则与项目发现。

## 2. 节点类型（15 类）

```text
SourceSnapshot
SourceFile
SourceBlock
KnowledgeAtom
Experiment
ExperimentRun
EvidenceArtifact
RuleCandidate
StandardRule
Profile
ValidatorCheck
Workflow
Skill
ProjectFinding
MigrationAction
```

ADR-0003 追加（S4 起，共 20 类）：

```text
CompileRun
AtomizationRun
ReviewDecision
ExperimentDeclaration
ExternalReference
```

ADR-0004 追加（S5 起，共 24 类）：

```text
ExperimentVersion
ExperimentResult
Environment
ExperimentGate
```

ADR-0005 追加（S6 起，共 29 类）：

```text
StandardRuleVersion
StandardRelease
StandardSnapshot
Exception
GovernanceReview
```

实现：SQLite 节点表（node_id, node_type, ref_id, payload_hash, created_at）与边表
（source_node, target_node, edge_type, evidence_ref, created_at）。不强制引入 Neo4j。

## 3. 边类型（13 类）

```text
CONTAINS
DERIVED_FROM
SUPPORTS
CONTRADICTS
VERIFIES
PARTIALLY_VERIFIES
INVALIDATES
IMPLEMENTS
USED_BY
APPLIES_TO
VIOLATES
REMEDIATED_BY
SUPERSEDES
```

ADR-0003 追加（S4 起，共 20 类）：

```text
COMPILED_FROM
REFINES
DUPLICATES
RELATED_TO
DECLARES_EXPERIMENT
REFERENCES_EXTERNAL
REVIEWED_AS
```

ADR-0004 追加（S5 起，共 30 类）：

```text
DECLARED_BY
REGISTERED_FROM
VERSION_OF
EXECUTED_AS
PRODUCED
MEASURED_BY
EVALUATED_BY
PASSED_GATE
FAILED_GATE
RUN_IN
```

ADR-0005 追加（S6 起，共 37 类）：

```text
PROPOSES
PROMOTED_TO
INCLUDED_IN
REQUIRES
CONFLICTS_WITH
EXEMPTED_BY
RELEASED_IN
```

允许的（from_type, edge_type, to_type）组合由
`registry/architecture/evidence-edges.yaml` 与代码双重约束；
用户需求中的 SUPPORTED_BY 语义由冻结 SUPPORTS 承担（方向：支持方 → 被支持方）。

语义示例：

| 边 | 示例 |
| --- | --- |
| CONTAINS | SourceSnapshot CONTAINS SourceFile；SourceFile CONTAINS SourceBlock |
| DERIVED_FROM | KnowledgeAtom DERIVED_FROM SourceBlock；StandardRule DERIVED_FROM RuleCandidate |
| SUPPORTS / CONTRADICTS | Experiment 与 ExperimentRun 支持或否定知识原子/规则 |
| VERIFIES / PARTIALLY_VERIFIES / INVALIDATES | 实验运行结果对实验声明的验证结论 |
| IMPLEMENTS | Skill IMPLEMENTS Workflow；ValidatorCheck IMPLEMENTS StandardRule |
| USED_BY | StandardRule USED_BY ValidatorCheck；Workflow USED_BY Skill |
| APPLIES_TO | StandardRule APPLIES_TO Profile；Profile APPLIES_TO Project |
| VIOLATES | ProjectFinding VIOLATES StandardRule |
| REMEDIATED_BY | ProjectFinding REMEDIATED_BY MigrationAction |
| SUPERSEDES | StandardRule 新版本 SUPERSEDES 旧版本 |

ADR-0004 实验域组合（S5 起）：

| 边 | 示例 |
| --- | --- |
| DECLARED_BY | Experiment DECLARED_BY ExperimentDeclaration |
| REGISTERED_FROM | ExperimentVersion REGISTERED_FROM ExperimentDeclaration |
| VERSION_OF | ExperimentVersion VERSION_OF Experiment |
| EXECUTED_AS | ExperimentRun EXECUTED_AS Experiment |
| PRODUCED | ExperimentRun PRODUCED EvidenceArtifact |
| MEASURED_BY | ExperimentResult MEASURED_BY EvidenceArtifact |
| EVALUATED_BY | ExperimentResult EVALUATED_BY ReviewDecision |
| PASSED_GATE / FAILED_GATE | ExperimentResult PASSED_GATE/FAILED_GATE ExperimentGate |
| RUN_IN | ExperimentRun RUN_IN Environment |
| VERIFIES / PARTIALLY_VERIFIES / INVALIDATES | ExperimentRun 对 ExperimentDeclaration/KnowledgeAtom 的验证结论 |
| SUPPORTS / CONTRADICTS | Experiment/ExperimentRun/ExperimentResult 支持或否定知识原子/实验声明 |

ADR-0005 规范域组合（S6 起）：

| 边 | 示例 |
| --- | --- |
| PROPOSES | KnowledgeAtom/ExperimentResult PROPOSES RuleCandidate |
| PROMOTED_TO | RuleCandidate PROMOTED_TO StandardRule |
| DERIVED_FROM | RuleCandidate DERIVED_FROM KnowledgeAtom/ExperimentResult/ExperimentRun；StandardRule DERIVED_FROM RuleCandidate |
| VERSION_OF | StandardRuleVersion VERSION_OF StandardRule |
| APPLIES_TO | StandardRule APPLIES_TO Profile |
| INCLUDED_IN | StandardRule/Profile INCLUDED_IN StandardSnapshot |
| REQUIRES / CONFLICTS_WITH | StandardRule 之间的依赖/冲突 |
| EXEMPTED_BY | StandardRule EXEMPTED_BY Exception |
| RELEASED_IN | StandardRule RELEASED_IN StandardRelease |
| SUPERSEDES / CONTRADICTS | StandardRule/RuleCandidate/StandardRuleVersion 之间 |
| REVIEWED_AS | GovernanceReview REVIEWED_AS RuleCandidate/StandardRule |
| CONTAINS | StandardRelease CONTAINS StandardRuleVersion/Profile/StandardSnapshot；StandardSnapshot CONTAINS StandardRule/Profile |

## 4. 完整追溯链

必须支持从任何项目问题追溯到：

```text
项目文件 → 校验器 → AES 规则 → 知识原子 → 书籍原文 → 实验 → 实验结果
```

对应路径：

```text
ProjectFinding
  → VIOLATES → StandardRule（或 ValidatorCheck）
  → DERIVED_FROM → RuleCandidate / KnowledgeAtom
  → DERIVED_FROM → SourceBlock → SourceFile → SourceSnapshot
  → VERIFIES → ExperimentRun → Experiment → SourceSnapshot
```

## 5. 证据等级（E0–E4）

| 等级 | 定义 |
| --- | --- |
| E0 | 仅有原文观点 |
| E1 | 原文有完整论证或多个来源支持 |
| E2 | 有实验设计或案例支持 |
| E3 | AES 本地复现实验通过 |
| E4 | 在多个真实 Agent 项目验证 |

### 5.1 晋升门槛

```text
E0：只能作为知识或 MAY
E1：可成为 SHOULD 候选
E2：可进入 EXPERIMENTAL
E3：可成为 STABLE SHOULD
E4：可讨论升级为通用 MUST
```

编码进 `standard-rule.schema.yaml`：

* STABLE 规则要求证据等级 E3 或 E4；
* STABLE 且 MUST 要求证据等级 E4；
* E0 不得成为稳定 MUST。

安全类确定性规则允许单独走安全晋升流程（人工审核 + 安全评审，仍需记录证据与理由）。

## 6. Evidence Record（证据记录）

```yaml
evidence_id:
kind: SOURCE_BLOCK | EXPERIMENT_RUN | EVIDENCE_ARTIFACT | VALIDATION_RESULT | EVALUATION_RESULT
level: E0 | E1 | E2 | E3 | E4
subject_type:
subject_id:
artifact_path:      # 本地路径（可选）
content_hash:
produced_by:        # provider / validator / runner
produced_at:
notes:
```

## 7. 各契约的追溯字段要求

| Schema | 追溯字段 |
| --- | --- |
| source-snapshot | commit_sha、content_hash |
| source-block | snapshot_id、source_location |
| knowledge-atom | source_blocks、content_hash |
| rule-candidate | source_knowledge、evidence_level |
| standard-rule | provenance、evidence_level |
| experiment-manifest | source_snapshot、source_path、acceptance_gates |
| experiment-result | experiment_id、evidence_artifacts |
| validation-result | findings（rule_id、file_path） |
| evaluation-result | dataset_id |
| migration-plan | baseline_report_ref |
| project-lock | standards_version |
| skill-manifest | workflows、license |

以上由 `validate-traceability-model` 强制检查。

## 8. REVIEW_REQUIRED 语义

当证据不足、结果矛盾或方法无法确定时，结论必须是 REVIEW_REQUIRED：

* 不伪装成确定性失败；
* 不自动升级为规范；
* 必须进入人工审核队列；
* 报告与 MCP 返回中显式标记。

## 9. 可追溯性保证

1. 任意 ACCEPTED 知识至少 1 个 SourceBlock；
2. 任意 RuleCandidate 至少 1 个知识原子；
3. 任意 STABLE 规则 provenance 非空；
4. 任意 ValidationResult finding 带 rule_id + file_path；
5. 任意 MigrationPlan 带 baseline_report_ref；
6. 任意 Skill 完成结论引用 Validator/Evaluation Result；
7. 被拒绝/取代的知识保留审计记录；
8. 删除或覆盖证据必须可恢复或可审计。
