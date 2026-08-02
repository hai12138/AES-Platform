# S6 阶段计划：Standards Compiler 和规范治理

文档状态：S6 PLAN
阶段：S6 Standards Compiler 和规范治理
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.5、8、9、15 节；
`MILESTONES.md` S6 节；`AGENTS.md`；`docs/adr/ADR-0001/0002/0003/0004`；S5-RESULT/S5-REVIEW
基线：S5 Commit `fcab673` / Tag `aes-s5-accepted`（已验收；扩展经 ADR-0005）
日期：2026-08-02

## 1. 阶段目标

将经过审核的 Knowledge Atom、Experiment Result 与来源证据编译为可审核的
Rule Candidate，并建立 Standard Rule、Profile、豁免、冲突、版本、迁移与
生命周期治理系统。严格执行：

```text
书籍正文 ≠ 正式规范；Knowledge Atom ≠ 正式规范；实验通过 ≠ 正式规范；
Rule Candidate ≠ Standard Rule；STABLE SHOULD ≠ MUST；单一项目验证 ≠ 通用规则
```

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `fcab673` | [OK] |
| `aes-s5-accepted` == `fcab673` | [OK] |
| 工作区干净 | [OK] |
| S0–S5 契约/迁移/阶段报告可读 | [OK] |
| S5 证据图节点/边与 ADR-0004 一致 | [OK] |
| 语义分层（Declaration/Registered/Run/Result）不混淆 | [OK] |

## 3. 需求—模块—Schema—数据表—测试—验收追踪矩阵

| 需求 | 模块 | Schema/契约 | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- | --- |
| Evidence Level E0–E4 计算 | evidence_level | rule-candidate/standard-rule（ADR-0005 v1.1） | evidence_assessments | unit+integration | 退出码 0 不计 E3 |
| Rule Candidate 生成/生命周期 | compiler, governance | rule-candidate v1.1 | rule_candidates/_versions/_sources | unit+integration | 无来源→REVIEW_REQUIRED |
| Standard Rule 生命周期 | governance | standard-rule v1.1 | standard_rules/_versions | unit+integration | STABLE 门槛 |
| Verification Spec | verification | — | rule_verification_specs | unit | MUST 不伪装 STATIC |
| 依赖/冲突 | compiler, conflicts | — | rule_dependencies/_conflicts | unit+security | REQUIRES 环阻止 |
| Profile 继承/组合/参数 | profiles | profile（冻结） | profiles/_versions/_rules/_parameters | unit+integration | 组合确定性 |
| 豁免 | exceptions | — | standard_exceptions | unit+integration | 过期自动失效 |
| 版本/Release/Snapshot | releases | — | standard_releases/_snapshots/_snapshot_rules | integration | Snapshot 不可变 |
| Migration Plan/Diff | migration | migration-plan（冻结） | standard_migrations | unit+integration | 影响分析 |
| 增量编译 | compiler | — | standards_compiler_runs | integration | 已发布规则不自动变 |
| Evidence Graph 集成 | evidence | ADR-0005 证据图扩展 | evidence_nodes/_edges（复用） | integration+contract | 无孤立规则 |
| 初始规范内容 | standards/ 数据 | standard-rule/profile | — | contract | 14 领域+10 Profile |
| CLI | aes-cli | 冻结命令不更名 | — | cli | 命令可用 |
| Migration 0006 | aes-storage | ADR-0005 | 22 张规范表 | integration | 升级/降级/往返 |
| 性能基线 | 所有模块 | — | — | integration | 记录 |

## 4. 契约变更方案（ADR-0005）

1. **Evidence Graph 扩展**（EVIDENCE-MODEL.md v1.2 → v1.3，evidence-edges.yaml 追加）：
   - 新节点：`StandardRuleVersion`、`StandardRelease`、`StandardSnapshot`、
     `Exception`、`GovernanceReview`（RuleCandidate/StandardRule/Profile 为冻结既有）；
   - 新边：`PROPOSES`、`PROMOTED_TO`、`INCLUDED_IN`、`REQUIRES`、
     `CONFLICTS_WITH`、`EXEMPTED_BY`、`RELEASED_IN`（VERSION_OF 沿用 S5；
     APPLIES_TO/DERIVED_FROM/CONTRADICTS/SUPERSEDES/REVIEWED_AS 为冻结既有）；
   - 既有边扩展允许组合（DERIVED_FROM/PROMOTED_TO/APPLIES_TO/SUPERSEDES/
     REVIEWED_AS/CONTAINS/CONTRADICTS）。
2. **standard-rule.schema.yaml v1.0 → v1.1**：`provenance.source_blocks` minItems 1→0
   （本地研究规则可无书籍来源），新增可选 provenance 字段
   （author_type/creation_reason/evidence_gaps/review_status）与规则可选字段
   （category/scope/excludes/preconditions/requirement/risk/verification/
   dependencies/conflicts/exceptions/evidence_refs/candidate_refs/introduced_in/
   deprecated_in/removed_in/superseded_by/maintainer/reviewed_at）；全部向后兼容。
3. **rule-candidate.schema.yaml v1.0 → v1.1**：`source_knowledge` minItems 1→0
   （缺失来源的候选必须 REVIEW_REQUIRED），新增可选字段
   （version/summary/description/proposed_status/category/excludes/preconditions/
   requirements/prohibited_behaviors/risk_if_violated/verification_spec/exceptions/
   parameters/dependencies/conflicts/source_rules/evidence_assessment/
   generation_method/compiler_id/compiler_version/model_provider/model_name/
   prompt_version/confidence/review_reason/created_at/updated_at）；向后兼容。
4. `candidate_id` 冻结 pattern `^CAND-[0-9]+$` 与 `rule_id` `^AES-[0-9]{3,4}-[0-9]{3}$`
   不变（用户建议格式以冻结 Schema 为准）。

## 5. Standards Compiler 流程

```text
Accepted Knowledge + Reviewed Experiment Evidence
→ Evidence Aggregator → Candidate Generator → Candidate Normalizer
→ Duplicate Detector → Conflict Detector → Applicability Resolver
→ Evidence Level Calculator → Verification Spec Generator → Governance Review Queue
```

确定性候选生成；可选模型辅助（Provider 不可用时确定性功能完整）；
已审核 Candidate 不被静默覆盖；来源/实验结果变化只生成 Impact Report，
已发布规则只进入 RULE_REVIEW_REQUIRED，永不自动修改。

## 6. Evidence Level 计算（evidence_level.py）

* E0：仅来源观点（单一 Atom，无实验）；
* E1：完整论证或多独立 Atom；
* E2：实验设计/案例/上游结果；
* E3：AES 本地复现 ResultStatus=PASSED 且阻断 Gate 全通过 + Artifact 完整；
* E4：多个真实项目验证（S6 只建模接口，数据由 S8+ 产生）。

规则：单模型 Atom 不提升等级；退出码 0 不计 E3；PARTIAL/INCONCLUSIVE/
NOT_REPRODUCIBLE 不计 E3；同一实验重复运行 ≠ 多项目验证；计算明细必须保存；
E0→知识/MAY、E1→SHOULD 候选、E2→EXPERIMENTAL、E3→STABLE SHOULD 候选、
E4→可讨论 MUST。安全类确定性规则走 Security Exception Path（威胁模型/确定性风险/
安全 ADR/可执行验证/误报分析/人工批准）。

## 7. Candidate 与 Rule ID

* Candidate：`CAND-<数字>`（由稳定 dedup key 的哈希派生十进制，非 DB 自增；
  内容修改产生新版本，ID 不变）；
* 正式规则：`AES-<domain>-<seq>`（如 AES-500-001；domain 为 AES-100…AES-1400）；
* 规则版本：语义化 `MAJOR.MINOR.PATCH`；状态与等级分离
  （DRAFT/PROPOSED/EXPERIMENTAL/STABLE/DEPRECATED/REMOVED ×
   MUST/MUST_NOT/SHOULD/SHOULD_NOT/MAY）。

## 8. Verification Spec

类型 STATIC/RUNTIME/SEMANTIC/MANUAL/COMPOSITE/NOT_AUTOMATABLE；
字段 verification_type/validator_capability/inputs/expected_evidence/
pass_condition/fail_condition/review_condition/false_positive_risks/
false_negative_risks/applicable_languages/applicable_frameworks/parameters。
MUST 尽可能确定性；SEMANTIC 不产生确定性 MUST 失败；MANUAL 未完成→REVIEW_REQUIRED；
缺失 Validator Capability 只标记实现缺口，不阻止建模（S8 消费，不在 S6 实现检测）。

## 9. 依赖与冲突

依赖类型 REQUIRES/RECOMMENDS/MUTUALLY_REQUIRES/SUPERSEDES/REFINES/
CONFLICTS_WITH/EXCLUDES；REQUIRES 环阻止；删除规则前检查依赖；依赖废弃生成影响报告；
等级不因依赖隐式提升；Profile 组合解析依赖闭包。
冲突类型 DIRECT_CONTRADICTION/OVERLAPPING_SCOPE/INCOMPATIBLE_PARAMETERS/
PROFILE_CONFLICT/VERSION_CONFLICT/EVIDENCE_CONFLICT/IMPLEMENTATION_CONFLICT；
确定性冲突自动检测；语义冲突→REVIEW_REQUIRED；不自动删一方；保留冲突历史；
Release 前阻断冲突必须解决。

## 10. Profile

10 个内置 Profile 骨架（base-agent 为基础，可继承/组合）；组合确定性；
不得取消 `protected_rule_scope`（AES-600 安全 MUST）；参数覆盖有明确优先级
（规则默认 < Profile < 项目）；冲突显式解决，禁止静默后加载覆盖；
发布生成展开后的规则清单；项目使用版本化 Profile Snapshot。

## 11. 豁免

状态 REQUESTED/APPROVED/REJECTED/EXPIRED/REVOKED/SUPERSEDED；必须有期限与理由；
MUST 豁免要求风险接受；安全 MUST 默认更高级人工确认；过期自动失效；
Profile 不能隐式创建豁免；豁免不修改规则本身；只影响指定范围；进入报告；
项目升级时重新评估。

## 12. 版本/Release/Snapshot

Rule Version（单规则语义版本）< Profile Version < Standard Release（如 AES 1.0.0）
< Standard Snapshot（不可变展开内容+哈希）< Project Lock（S13 消费）。
MAJOR=不兼容语义/治理变化；MINOR=新增兼容规则/Profile；PATCH=不改变语义修正；
实现版本影响分析；全局升级不自动改变项目锁定。

## 13. 规则迁移

Migration Manifest（from/to/rule_changes/profile_changes/parameter_changes/
deprecated_rules/replacement_rules/breaking_changes/project_actions/
validator_requirements/rollback）；变化类型 12 种；S6 只实现规范迁移模型、
Diff 与影响分析，不执行项目代码迁移。

## 14. Evidence Graph 扩展（ADR-0005）

节点：StandardRuleVersion/StandardRelease/StandardSnapshot/Exception/
GovernanceReview；边：PROPOSES/PROMOTED_TO/INCLUDED_IN/REQUIRES/
CONFLICTS_WITH/EXEMPTED_BY/RELEASED_IN + 既有边扩展。
Candidate→Atom/Result；Rule→Candidate/Review；Release→Rule Version/Profile；
Exception→Rule Version；历史 Release 不可修改；无孤立正式规则。

## 15. 数据表与索引（Migration 0006，22 张）

rule_candidates、rule_candidate_versions、rule_candidate_sources、
evidence_assessments、standard_rules、standard_rule_versions、
rule_verification_specs、rule_parameters、rule_dependencies、rule_conflicts、
rule_reviews、profiles、profile_versions、profile_rules、profile_parameters、
standard_releases、standard_snapshots、standard_snapshot_rules、
standard_exceptions、standard_migrations、governance_diagnostics、
standards_compiler_runs。

约束：已发布 Rule Version/Release/Snapshot 不可变；历史 Review 不可覆盖；
不塞入 S8 Project Finding；不把向量数据作为唯一事实；
大文本/索引/版本表策略写入 RESULT。

## 16. 增量编译

Atom 新增→候选；修改→重评估；拒绝/归档→更新证据；SUPERSEDED→保留历史；
失去来源→REVIEW_REQUIRED。Result 新 PASSED→提升候选；
FAILED→CONTRADICTS 证据；PARTIAL/INCONCLUSIVE→不提升；
Manifest/Gate 变化→旧结果保持旧解释；Result Review Supersede→重计算。
已发布规则永不自动改变（只输出 RULE_REVIEW_REQUIRED + Impact Report）。

## 17. 安全模型

Prompt Injection 仅不可信数据；模型不得提升等级/改状态/解决冲突/批准豁免/
发布 Release/覆盖人工内容；伪造来源/证据环/依赖环/未解决冲突发布/
Profile 取消安全规则/参数低于安全下限/永久豁免/过期豁免/越权审核/
修改已发布 Release/修改历史版本——全部拒绝并有测试；Schema/SQL 注入参数化；
中断编译与部分发布不留半成品。

## 18. 审查隔离（S6 固定流程）

```text
完成实现 → 首次完整验收 → Commit → create_review_sandbox.py --commit <sha>
→ 主流程在副本内只读核对（不启动审查子 Agent）→ verify_isolation.py
→ 主工作区修复 → 新 Commit → 新副本复审 → 再次 verify_isolation → 完整验收
```

## 19. 测试与验收命令

```bash
$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'; uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/cli
uv run pytest tests/acceptance
uv run pytest tests/network      # 默认 deselected
uv run pytest                    # 全量（-m "not network"）
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

## 20. 性能预算

Candidate 编译（500 Atom）< 10s；增量 < 2s；Evidence Level 计算 < 1s；
Profile 解析（10 Profile）< 1s；Snapshot 生成 < 2s；数据库增长记录于 RESULT。
