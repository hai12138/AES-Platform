# ADR-0004：Experiment Registry/Harness 证据图与结果契约向后兼容扩展

状态：ACCEPTED
日期：2026-08-02
关联文档：`docs/architecture/EVIDENCE-MODEL.md`（S0 冻结，ADR-0003 扩展）、
`schemas/experiment-result.schema.yaml`（S0 冻结）、`schemas/experiment-manifest.schema.yaml`（S0 冻结）、
`registry/architecture/evidence-edges.yaml`
影响阶段：S5（Experiment Registry 和 Harness）及后续 S6–S9

## 1. 背景

S5 需要把实验声明、登记、版本、运行、结果、门禁、环境与证据产物接入 Evidence Graph，
并表达结果分类（INCONCLUSIVE/INVALID/ENVIRONMENT_BLOCKED/DEPENDENCY_BLOCKED 等）。
冻结契约存在以下缺口：

1. 证据图节点缺少 `ExperimentVersion`、`ExperimentResult`、`Environment`、`ExperimentGate`；
   边缺少 `DECLARED_BY`、`REGISTERED_FROM`、`VERSION_OF`、`EXECUTED_AS`、`PRODUCED`、
   `MEASURED_BY`、`EVALUATED_BY`、`PASSED_GATE`、`FAILED_GATE`、`RUN_IN`；
   既有边（SUPPORTS/CONTRADICTS/VERIFIES/PARTIALLY_VERIFIES/INVALIDATES/SUPERSEDES/
   REVIEWED_AS/CONTAINS）缺少实验域允许组合。
2. `experiment-result.schema.yaml` 的 `status` 枚举只有
   PASSED/FAILED/PARTIAL/NOT_REPRODUCIBLE/SKIPPED，无法表达缺失指标（INCONCLUSIVE/INVALID）
   与准备/环境阻断（ENVIRONMENT_BLOCKED/DEPENDENCY_BLOCKED）。

## 2. 现有契约不足

* 无实验版本、实验结果、环境、门禁节点；无注册来源、版本、执行、产物、门禁通过/失败、
  环境运行等关系表达；
* 实验 Run 对声明的 VERIFIES/PARTIALLY_VERIFIES/INVALIDATES 组合未登记，无法支撑
  E2/E3 证据等级；
* 结果状态枚举缺少 S5 强制语义（缺失核心指标不得为通过）。

## 3. 决策

### 3.1 证据图契约（EVIDENCE-MODEL.md v1.1 → v1.2，纯追加）

新增节点（沿用冻结驼峰命名；用户需求中 SCREAMING_SNAKE 名称映射到冻结风格）：

```text
ExperimentVersion     # 用户需求 EXPERIMENT_VERSION
ExperimentResult      # 用户需求 EXPERIMENT_RESULT
Environment           # 用户需求 ENVIRONMENT
ExperimentGate        # 门禁追溯所需（Result 可追溯到 Gate）
```

新增边（沿用冻结大写命名）：

```text
DECLARED_BY      # Experiment DECLARED_BY ExperimentDeclaration（内容来源）
REGISTERED_FROM  # ExperimentVersion REGISTERED_FROM ExperimentDeclaration（登记来源版本）
VERSION_OF       # ExperimentVersion VERSION_OF Experiment
EXECUTED_AS      # ExperimentRun EXECUTED_AS Experiment（Run 是 Experiment 的执行实例）
PRODUCED         # ExperimentRun PRODUCED EvidenceArtifact
MEASURED_BY      # ExperimentResult MEASURED_BY EvidenceArtifact（结果由产物指标支撑）
EVALUATED_BY     # ExperimentResult EVALUATED_BY ReviewDecision
PASSED_GATE      # ExperimentResult PASSED_GATE ExperimentGate
FAILED_GATE      # ExperimentResult FAILED_GATE ExperimentGate
RUN_IN           # ExperimentRun RUN_IN Environment
```

既有边扩展允许组合：

```text
Experiment CONTAINS ExperimentVersion / ExperimentRun
ExperimentRun CONTAINS ExperimentResult
ExperimentVersion CONTAINS ExperimentGate
ExperimentRun SUPPORTS KnowledgeAtom / ExperimentDeclaration
Experiment SUPPORTS KnowledgeAtom
ExperimentRun CONTRADICTS KnowledgeAtom
ExperimentResult SUPPORTS KnowledgeAtom / CONTRADICTS KnowledgeAtom / CONTRADICTS ExperimentDeclaration
ExperimentRun VERIFIES / PARTIALLY_VERIFIES / INVALIDATES ExperimentDeclaration / KnowledgeAtom
ExperimentVersion SUPERSEDES ExperimentVersion
ExperimentResult SUPERSEDES ExperimentResult
ReviewDecision REVIEWED_AS Experiment / ExperimentResult
```

语义说明：用户需求中的 `SUPPORTED_BY` 继续由冻结 `SUPPORTS` 承担（方向：支持方 → 被支持方）。
节点/边命名沿用 ADR-0003 确立的冻结风格（节点驼峰、边大写）。

### 3.2 experiment-result schema（v1.0 → v1.1）

`status` 枚举保留全部冻结值，追加：

```text
INCONCLUSIVE
ENVIRONMENT_BLOCKED
DEPENDENCY_BLOCKED
INVALID
```

其余字段与 required 不变；valid 示例追加新状态演示；invalid 示例保持无效语义。

### 3.3 experiment-manifest 语义扩展（Schema 不变）

冻结 Schema `additionalProperties: true`；Manifest 模型通过附加字段承载
`version`、`experiment_type`、`scope`、`risk_level`、`network_policy`、
`filesystem_policy`、`approval_policy`、`metrics`、`acceptance_gates`（结构化）、
`upstream_*`、`registry_status`、`preparation_status`、`latest_result` 等。
`aes_status` 保持冻结枚举值（由细粒度状态推导），公共 Schema 零改动。

## 4. 替代方案（否决）

* 用既有 CONTAINS/RELATED_TO 表达实验关系：丢失 DECLARED_BY/EXECUTED_AS/PASSED_GATE 等
  类型化语义，追溯不可靠，否决；
* 用 NOT_REPRODUCIBLE 表达 INCONCLUSIVE：语义混淆，否决；
* 新建独立 experiment schema：增加契约数量且不解决枚举问题，否决。

## 5. 向后兼容

* 全部既有节点/边/枚举值/示例语义不变；新增内容纯追加；
* EVIDENCE-MODEL.md 原有 15+5 节点、13+7 边与追溯链保持不变；
* experiment-result 冻结状态值保留，新增值不改变旧数据解释；
* 21 个公共 Schema 数量不变。

## 6. Schema 版本

* evidence 图契约：v1.1（ADR-0003）→ v1.2（本 ADR）；
* experiment-result：v1.0（S0 冻结）→ v1.1（本 ADR）；
* experiment-manifest：v1.0（Schema 不变，语义扩展记录于本 ADR）；
* 版本以本 ADR + git 提交为准；其余 19 个公共 Schema 不变。

## 7. 数据迁移

* 新增 Alembic 0005：17 张实验表（experiment_candidates、experiments、experiment_versions、
  experiment_sources、experiment_dependencies、experiment_external_repositories、
  experiment_reviews、experiment_approvals、experiment_environments、experiment_runs、
  experiment_metrics、experiment_gates、experiment_gate_results、experiment_artifacts、
  experiment_results、experiment_diagnostics、runner_registry）；
* 证据节点/边复用 0004 的 evidence_nodes/evidence_edges 表，无新表；
* S1–S4 表零改动；升级/降级/往返/迁移前备份/失败回滚有测试。

## 8. 回滚

* 0005 downgrade 删除全部 17 张实验表，S1–S4 表与数据保留；
* evidence-edges.yaml 可回退至 ADR-0003 组合集（实验边被运行时拒绝）；
* 结果状态新枚举值在旧版本消费者中不可见，不改变旧数据。

## 9. 回归测试

* S0 契约回归、S1–S4 全量回归、5 项 `aes-dev validate-*`；
* 新增 S5 契约测试：ADR-0004 组合集与代码双重约束一致；
* 新增 migration 0005 升级/降级/往返/备份测试；
* 全量 pytest 退出码 0。

## 10. 对后续阶段影响

* S6 只能消费 S5 已审核实验结果（E2/E3 证据等级依赖 RUN_IN/PASSED_GATE/VERIFIES 等边）；
* S7/S8/S9 可复用实验域节点/边做证据追溯；
* 结果状态扩展对下游报告/CI 为纯追加，无破坏。
