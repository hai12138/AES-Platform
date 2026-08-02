# ADR-0005：规范治理证据图与规则契约向后兼容扩展

状态：ACCEPTED
日期：2026-08-02
关联文档：`docs/architecture/EVIDENCE-MODEL.md`（S0 冻结，ADR-0003/0004 扩展）、
`schemas/standard-rule.schema.yaml`（S0 冻结）、`schemas/rule-candidate.schema.yaml`（S0 冻结）、
`registry/architecture/evidence-edges.yaml`
影响阶段：S6（Standards Compiler 和规范治理）及后续 S7–S13

## 1. 背景

S6 需要把 Rule Candidate、Standard Rule、Profile、Release、Snapshot、Exception
与 Governance Review 接入 Evidence Graph，并允许"本地研究规则无书籍来源"的可追溯建模。
冻结契约存在以下缺口：

1. 证据图缺少 `StandardRuleVersion`、`StandardRelease`、`StandardSnapshot`、
   `Exception`、`GovernanceReview` 节点与 `PROPOSES`、`PROMOTED_TO`、
   `INCLUDED_IN`、`REQUIRES`、`CONFLICTS_WITH`、`EXEMPTED_BY`、`RELEASED_IN` 边；
2. `standard-rule.schema.yaml` 的 `provenance.source_blocks` 要求 minItems 1，
   无法表达"人工编写、暂无书籍来源"的本地研究规则（任务书明确要求此类规则可记录
   创建原因/作者类型/证据缺口/Review 状态）；
3. `rule-candidate.schema.yaml` 的 `source_knowledge` 要求 minItems 1，
   无法表达"缺少来源证据 → REVIEW_REQUIRED"的候选（任务书强制语义）。

## 2. 现有契约不足

* 无规范域节点/边；无法证明"Standard Rule → Candidate → Atom/Result → 原文/实验"完整追溯；
* 无 Release→Rule Version/Profile、Exception→Rule Version 关系；
* 本地研究规则与缺失来源候选无法通过冻结 Schema 校验。

## 3. 决策

### 3.1 证据图契约（EVIDENCE-MODEL.md v1.2 → v1.3，纯追加）

新增节点（沿用冻结驼峰命名；用户需求 SCREAMING_SNAKE 映射到冻结风格）：

```text
StandardRuleVersion
StandardRelease
StandardSnapshot
Exception
GovernanceReview
```

新增边（沿用冻结大写命名）：

```text
PROPOSES          # KnowledgeAtom/ExperimentResult PROPOSES RuleCandidate
PROMOTED_TO       # RuleCandidate PROMOTED_TO StandardRule
INCLUDED_IN       # StandardRule/Profile INCLUDED_IN StandardSnapshot
REQUIRES          # StandardRule REQUIRES StandardRule（规则依赖）
CONFLICTS_WITH    # StandardRule CONFLICTS_WITH StandardRule
EXEMPTED_BY       # StandardRule EXEMPTED_BY Exception
RELEASED_IN       # StandardRule RELEASED_IN StandardRelease
```

既有边扩展允许组合：

```text
RuleCandidate DERIVED_FROM KnowledgeAtom / ExperimentResult / ExperimentRun
StandardRule DERIVED_FROM RuleCandidate
StandardRuleVersion VERSION_OF StandardRule
StandardRule APPLIES_TO Profile
StandardRule SUPERSEDES StandardRule
RuleCandidate SUPERSEDES RuleCandidate
StandardRuleVersion SUPERSEDES StandardRuleVersion
StandardRule CONTRADICTS StandardRule
GovernanceReview REVIEWED_AS RuleCandidate / StandardRule
StandardRelease CONTAINS StandardRuleVersion / Profile / StandardSnapshot
StandardSnapshot CONTAINS StandardRule / Profile
```

语义说明：用户需求中的 `SUPPORTED_BY` 继续由冻结 `SUPPORTS` 承担；
`VERSION_OF` 复用 S5（ADR-0004）边类型。命名沿用 ADR-0003/0004 冻结风格。

### 3.2 standard-rule schema（v1.0 → v1.1）

1. `provenance.source_blocks` minItems 1 → 0（本地研究规则可无书籍来源）；
2. `provenance` 新增可选字段：`author_type`（HUMAN_LOCAL_RESEARCH/MODEL_ASSISTED/
   DERIVED_FROM_BOOK）、`creation_reason`、`evidence_gaps`、`review_status`；
3. 顶层新增可选字段：`category`、`scope`、`excludes`、`preconditions`、
   `requirement`、`risk`、`verification`（结构化 Verification Spec）、
   `dependencies`、`conflicts`、`exceptions`、`evidence_refs`、
   `candidate_refs`、`introduced_in`、`deprecated_in`、`removed_in`、
   `superseded_by`、`maintainer`、`reviewed_at`；
4. 冻结字段、枚举、allOf（STABLE⇒E3/E4、STABLE∧MUST⇒E4）不变；valid 示例补充
   本地研究规则演示；invalid 示例保持无效语义。

### 3.3 rule-candidate schema（v1.0 → v1.1）

1. `source_knowledge` minItems 1 → 0（缺失来源候选必须 REVIEW_REQUIRED）；
2. 新增可选字段：`version`、`summary`、`description`、`proposed_status`、
   `category`、`excludes`、`preconditions`、`requirements`、`prohibited_behaviors`、
   `risk_if_violated`、`verification_spec`、`exceptions`、`parameters`、
   `dependencies`、`conflicts`、`source_rules`、`evidence_assessment`、
   `generation_method`、`compiler_id`、`compiler_version`、`model_provider`、
   `model_name`、`prompt_version`、`confidence`、`review_reason`、
   `created_at`、`updated_at`；
3. `candidate_id` pattern `^CAND-[0-9]+$` 不变（CAND-<数字> 由稳定 dedup key 派生，
   非 DB 自增）；`review_status` 枚举不变。

## 4. 替代方案（否决）

* 用 RELATED_TO 表达规范关系：丢失 PROPOSES/PROMOTED_TO/RELEASED_IN 类型化语义，否决；
* 本地规则伪造一个占位 source_block：违反真实性要求，否决；
* 缺失来源候选直接拒绝入库：与"REVIEW_REQUIRED 队列"语义冲突，否决。

## 5. 向后兼容

* 全部既有字段/枚举/示例语义不变；minItems 放宽与新增字段均为纯扩展；
* 既有 standard-rule/rule-candidate valid 示例仍通过；
* EVIDENCE-MODEL 原有节点/边与追溯链不变；
* 21 个公共 Schema 数量不变。

## 6. Schema 版本

* evidence 图契约：v1.2（ADR-0004）→ v1.3（本 ADR）；
* standard-rule：v1.0 → v1.1；
* rule-candidate：v1.0 → v1.1；
* 其余 19 个公共 Schema 不变；版本以本 ADR + git 提交为准。

## 7. 数据迁移

* 新增 Alembic 0006：22 张规范表（rule_candidates、rule_candidate_versions、
  rule_candidate_sources、evidence_assessments、standard_rules、
  standard_rule_versions、rule_verification_specs、rule_parameters、
  rule_dependencies、rule_conflicts、rule_reviews、profiles、profile_versions、
  profile_rules、profile_parameters、standard_releases、standard_snapshots、
  standard_snapshot_rules、standard_exceptions、standard_migrations、
  governance_diagnostics、standards_compiler_runs）；
* 证据节点/边复用 0004 evidence_nodes/evidence_edges 表，无新表；
* S1–S5 表零改动；升级/降级/往返/迁移前备份/失败回滚有测试。

## 8. 回滚

* 0006 downgrade 删除 22 张规范表，S1–S5 表与数据保留；
* evidence-edges.yaml 可回退至 ADR-0004 组合集；
* Schema 放宽不回退数据（旧数据仍有效）。

## 9. 回归测试

* S0–S5 契约/迁移/验收回归；5 项 `aes-dev validate-*`；
* 新增 S6 契约测试：ADR-0005 组合集与代码双重约束一致；Schema v1.1 正/反例；
* 新增 migration 0006 升级/降级/往返/备份测试；全量 pytest 退出码 0。

## 10. 对后续阶段影响

* S8 Validator 消费 rule_verification_specs 与 profile_parameters（不实现检测逻辑）；
* S12 项目锁/改造消费 Standard Snapshot 与 Migration Manifest；
* 规则版本不可变约束为 S13 更新/回滚提供基础。
