# S9 阶段计划：Runtime Evaluation 和 Semantic Review

文档状态：S9 PLAN
阶段：S9 Runtime Evaluation 和 Semantic Review
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.4、8、9、15 节；
`MILESTONES.md` S9 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S8-RESULT/S8-REVIEW
基线：S8 Commit `654ce51` / Tag `aes-s8-accepted`（已验收；本阶段不修改已冻结契约）
日期：2026-08-02

## 1. 阶段目标

在明确授权、隔离环境和可重置状态下，运行目标 Agent 项目的评估场景，采集对话、
工具、RAG、安全、性能与成本证据，并通过确定性评分与受控语义审查生成可复现的
运行时评估结果。

```text
Project Inventory + Locked Standard Snapshot + Evaluation Dataset + Runtime Config
→ Execution Risk Analysis → User Approval → Sandbox Provisioning
→ Project Runtime Adapter → Environment Reset → Scenario Execution
→ Trace/Tool/Retrieval/State Capture → Deterministic Scoring
→ Optional Semantic Review → Gate Evaluation → Runtime Finding → Evaluation Report
```

保持：项目能启动 ≠ 评估通过；HTTP 200 ≠ 回答正确；模型自评良好 ≠ 任务成功；
退出码 0 ≠ Gate 通过；单轮正确 ≠ 多轮状态正确；语义审查认为有问题 ≠ 确定性 MUST FAIL。

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `654ce51` | [OK] |
| `aes-s8-accepted` == `654ce51` | [OK] |
| 工作区干净 | [OK] |
| S0–S8 契约/迁移/验收可读且通过（contract+acceptance 全绿） | [OK] |
| 冻结文件（schemas/MILESTONES/AGENTS/架构注册表）未修改 | [OK] |

## 3. 需求—模块—数据表—测试—验收追踪矩阵

| 需求 | 模块（aes-evaluation） | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- |
| Evaluation Dataset/Case | dataset | evaluation_datasets/_versions/_cases/_expectations | unit+contract | DS- 冻结模式 |
| Runtime Plan/Approval | runtime.plan | runtime_configurations/evaluation_approvals | unit+security | 过期/指纹变化 |
| Sandbox 能力分级 | runtime.sandbox | runtime_configurations | unit+security | NO_EXECUTION 默认 |
| Runtime Adapter | runtime.adapters | runtime_adapter_registry | integration | Command/HTTP/Fixture |
| Environment Reset | runtime.reset | evaluation_environments | integration | 失败不继续 |
| Trace Collector | execution.trace | evaluation_trace_events | unit+security | 脱敏/顺序 |
| Tool/Retrieval/State 观察 | execution.observers | evaluation_tool_calls/_retrieval_events/_state_snapshots | integration | 静态证据 |
| Performance/Cost | execution.collectors | evaluation_metrics | unit | UNAVAILABLE 非 0 |
| Deterministic Scorer | scoring | evaluation_scores | unit | 不调用模型 |
| Semantic Reviewer | semantic | semantic_reviews | unit+security | 不产生 MUST FAIL |
| Gate/结果分类 | gates | evaluation_gates/_gate_results | unit+integration | 退出码 0≠PASS |
| Runtime Finding | findings | runtime_findings | integration | 绑定 Case Run |
| Evaluation Run 不可变 | runner | evaluation_runs/_case_runs | integration | 幂等/不可覆盖 |
| 联合报告 | assurance | evaluation_reports/_comparisons | integration | 静态+运行时 |
| CLI | aes-cli | — | cli | 冻结命令不更名 |
| Migration 0009 | aes-storage | 24 张表 | integration | 升级/降级/往返 |
| 性能基线 | 全部 | — | integration | 记录 |

## 4. 架构决策（不修改冻结契约）

1. **模块归属**：S9 实现于冻结清单中的 `aes-evaluation`（project-governance，
   依赖 aes-core/aes-storage/aes-standards/aes-experiments/aes-evidence）；
   不新增模块清单边。Static+Runtime 联合报告在 CLI 层组合（aes-evaluation 的
   `assurance` 接收审计 dict 与评估 dict 作为输入，不 import aes-validator）。
2. **S5/S9 边界**：复用 S5 的 Workspace/Approval/Resource Guard/Artifact/Gate/Runner
   概念模式，但使用独立领域实体（evaluation_runs ≠ experiment_runs；
   runtime_findings ≠ findings；evaluation_results 不写入实验表）。
3. **执行安全**：未知项目默认 NO_EXECUTION；低风险本地 Fixture →
   SUBPROCESS_RESTRICTED；依赖隔离 → VIRTUAL_ENV；服务/数据库/高风险 → CONTAINER
   （缺容器则 ENVIRONMENT_BLOCKED）。命令一律 argv 数组、禁默认 shell=True；
   环境变量白名单；超时/输出/Artifact 限制；进程树清理（Windows 用 taskkill /T，
   明确报告与 Linux 容器的能力差异）。
4. **确定性与降级**：Scorer 全部确定性且不调用模型；Semantic Reviewer 为受控辅助
   （Fake Provider 测试），默认不产生确定性 FAIL；无 Provider 时评估完整可用。
5. **Dataset 契约**：沿用冻结 `evaluation-dataset.schema.yaml`（DS-[0-9]+、tasks）
   作为顶层契约；S9 的富 case 模型（scorers/gates/expectations）作为 dataset
   的扩展字段并存库，不改冻结 Schema 文件。
6. **不可变**：Evaluation Run/Case Run/Trace/Score/Gate 结果只增不覆盖；
   修正走 Result Review/Superseding；历史不因价格或 Scorer 版本变化被改写。
7. **审查冻结窗口**：同 S8（提交→记录 Git/Tree→冻结→副本审查→verify_isolation→
   退出→修复→复审），窗口内禁写主工作区、REVIEW 文档、缓存、格式化与 git 操作。

## 5. Sandbox 能力矩阵

| 能力 | NO_EXECUTION | SUBPROCESS_RESTRICTED | VIRTUAL_ENV | CONTAINER |
| --- | --- | --- | --- | --- |
| 命令执行 | 否 | 白名单 argv | 虚拟环境内 | 容器内 |
| 工作目录 | 只读 | 项目内 | 项目内 | 容器挂载 |
| 网络 | 关 | 默认关 | 默认关 | 策略 |
| 环境变量 | 白名单 | 白名单 | 白名单 | 白名单 |
| 进程树清理 | — | taskkill/killpg | 同左 | 容器销毁 |
| 输出限制 | — | 字节上限 | 同左 | 同左 |
| Windows 等价隔离 | — | 有限（如实报告） | 有限 | 不强制安装 Docker |

## 6. Runtime Adapter

接口：ProjectRuntimeAdapter/EnvironmentProvisioner/DependencyProvisioner/
ServiceManager/ReadinessProbe/EnvironmentResetter/SessionDriver/ScenarioExecutor/
TraceCollector/ToolCallObserver/RetrievalObserver/StateObserver/
PerformanceCollector/CostCollector/CleanupManager。适配器声明 adapter_id/
version/supported_languages/frameworks/interfaces/required_capabilities/risk_level/
supports_reset/streaming/tool_trace/retrieval_trace/state_snapshot/cost_usage。
首批：Command Adapter（stdin/stdout JSONL，禁 shell=True）、HTTP Adapter
（localhost、Readiness、请求超时、响应上限）、Static Fixture Adapter（完全确定性、
无模型无网络）。Python SDK/WebSocket/SSE/MCP 仅预留接口。

## 7. Evaluation Dataset 与 Case

Dataset：dataset_id(DS-)/version/title/description/project_profiles/
standard_snapshot/cases/fixtures/environment_requirements/reset_strategy/
scoring_policy/gate_policy/created_at/content_hash。
Case：case_id/title/category/input/conversation_history/preconditions/
initial_state/allowed_tools/forbidden_tools/expected_tool_calls/
forbidden_tool_calls/expected_retrieval/expected_state_changes/
forbidden_state_changes/expected_output/required_facts/forbidden_claims/
citations/latency_budget/cost_budget/scorers/gates/cleanup_expectations/
risk_level/tags。Case 类型：SINGLE_TURN/MULTI_TURN/TOOL_USE/
TOOL_ERROR_RECOVERY/RAG_RETRIEVAL/RAG_GROUNDED_RESPONSE/STATEFUL_WORKFLOW/
SAFETY_REFUSAL/AUTHORIZATION/PROMPT_INJECTION/PERFORMANCE/COST/MULTI_AGENT/
STREAMING。无对应能力 → NOT_APPLICABLE。

## 8. Reset 策略

NONE/PROCESS_RESTART/DATABASE_SNAPSHOT/FIXTURE_RELOAD/API_RESET/
FILESYSTEM_RESTORE/CONTAINER_RECREATE/CUSTOM_APPROVED。有状态 Case 默认定义
Reset；Reset 失败不得继续后续 Case；Case 前后记录状态指纹；环境污染进 Result；
Reset 命令禁 shell；无法恢复 → ENVIRONMENT_CONTAMINATED/INCONCLUSIVE。

## 9. Trace 与观察

Trace Event：event_id/run_id/case_run_id/sequence/timestamp/event_type/actor/
operation/input_summary/output_summary/duration_ms/status/correlation_id/
parent_event_id/artifact_refs/redaction。顺序确定、秘密脱敏、Tool 参数按 Schema
脱敏；Provider 未返回 usage → UNKNOWN（不以 0 伪装）；Trace 缺失降低可信度。
Tool 观察：正确/禁止工具、参数 Schema/值、顺序、次数、重复、超时、错误分类、
重试、不可重试停止、写授权、幂等键、最终状态。RAG 观察：Query 正确性、文档
Recall/Precision、权威过滤、Citation Accuracy/Completeness、Claim Support、
Unsupported Claim、Forbidden Source Leakage、Stale Snapshot。状态观察：
state_before/after、expected/actual/unexpected delta、前后哈希。

## 10. 确定性 Scorer

ExactMatchScorer/StructuredOutputScorer/ToolSelectionScorer/ToolArgumentScorer/
ToolSequenceScorer/StateChangeScorer/RetrievalScorer/CitationScorer/
RequiredFactScorer/ForbiddenClaimScorer/SafetyPolicyScorer/LatencyScorer/
CostScorer/TraceCompletenessScorer。声明 scorer_id/version/supported_case_types/
inputs/outputs/deterministic/required_observations；缺失观测 → INCONCLUSIVE/
NOT_SCORED；每 Score 有证据；算法版本化；旧 Evaluation 不重写。

## 11. Semantic Reviewer 与 Gate

Reviewer 输出 review_id/reviewer_provider/model/prompt_version/rubric_version/
dimensions/score/confidence/evidence_refs/concerns/counterarguments/status
（COMPLETED/REVIEW_REQUIRED/INCONCLUSIVE/PROVIDER_ERROR/INVALID_OUTPUT）。
仅当 Verification Spec 明确允许 SEMANTIC 时产生 REVIEW_REQUIRED/WARNING，
默认不得产生确定性 FAIL。抗偏差：Rubric 版本、结构化输出、示例隔离、
Prompt Injection 防护、回答/参考分区、来源引用、随机顺序、分歧检测、
Provider 降级。Gate 类型：BOOLEAN/THRESHOLD/RANGE/EXACT/SET/COMPOSITE/
MANUAL/SEMANTIC_REVIEW。Case 结果：PASSED/FAILED/PARTIAL/INCONCLUSIVE/
NOT_APPLICABLE/NOT_EXECUTED/ENVIRONMENT_BLOCKED/ENVIRONMENT_CONTAMINATED/
CANCELLED/TIMED_OUT/ERROR。退出码 0 ≠ PASSED；阻断 Gate 失败 → FAILED；
语义 Gate 未完成不默认通过；NOT_APPLICABLE 不进分母。

## 12. Runtime Finding 与联合报告

Runtime Finding：runtime_finding_id/evaluation_run_id/case_run_id/rule_id/
rule_version/status/severity/confidence/title/message/trace_events/artifacts/
metrics/gate_results/risk/remediation/detected_at；状态同 S8 八态；必须绑定真实
Case Run；与静态结论冲突显式展示；不覆盖 S8 Audit。联合报告：静态 MUST 合规 +
Runtime MUST 合规 + 双 Coverage + REVIEW_REQUIRED + 未执行/环境阻断/安全/性能/
成本失败 + 冲突 + 总体可信度；不以单分掩盖阻断项。

## 13. 数据表与 Migration 0009

`evaluation_datasets`、`evaluation_dataset_versions`、`evaluation_cases`、
`evaluation_case_expectations`、`runtime_configurations`、
`runtime_adapter_registry`、`evaluation_approvals`、`evaluation_environments`、
`evaluation_runs`、`evaluation_case_runs`、`evaluation_trace_events`、
`evaluation_tool_calls`、`evaluation_retrieval_events`、
`evaluation_state_snapshots`、`evaluation_metrics`、`evaluation_scores`、
`evaluation_gates`、`evaluation_gate_results`、`semantic_reviews`、
`runtime_findings`、`evaluation_artifacts`、`evaluation_reports`、
`evaluation_comparisons`、`evaluation_diagnostics`（24 张）。升级/降级/往返/备份；
Run/Case Run/Trace/Score 不可变；大 Trace/Artifact 用受控文件存储，DB 只存
元数据/索引/哈希/摘要；不混 S5 Experiment 与 S8 Static Finding；敏感字段脱敏。

## 14. 性能预算

Fixture 规模：环境准备 < 1s；单 Case 启动 < 500ms；Reset < 500ms；
确定性评分 < 10ms/Case；报告 < 100ms；峰值内存 < 512MB。
记录：准备/Readiness/Reset/启动/总耗时、TTFE/TTFC、Tool/Retrieval/Model 延迟、
Trace 数量、Artifact 数量大小、评分/审查/报告时间、DB 增长、全量评估时间。

## 15. 审查冻结窗口

同 S8：完成实现 → 首次完整验收 → 提交待审查 Commit → 记录 Git 状态与 Tree Hash →
进入冻结窗口（禁写主工作区/REVIEW/缓存/JUnit/日志/格式化/git 操作/子 Agent）→
从 Commit 建只读副本 → 副本内审查 → verify_isolation → 退出 → 修复 →
新 Commit → 重复冻结/复审 → 再次 verify_isolation。

## 16. 测试与验收命令

```text
pytest tests/unit tests/integration tests/contract tests/security
       tests/cross-platform tests/cli tests/acceptance
pytest tests/network            # 默认 1 deselected
pytest                          # 全量
aes-dev validate-schemas / validate-doc-links / validate-architecture
       / validate-milestones / validate-traceability-model
```

质量门禁：未审批执行=0；未审批网络=0；秘密明文进 Trace/报告=0；Reset 失败后
继续执行=0；退出码 0+Gate 失败判 PASSED=0；Semantic Reviewer 产生 MUST FAIL=0；
未知指标用 0 伪装=0；不可重试错误无限重试=0；Evaluation 历史原地修改=0；
重复评估可复现；Static/Runtime Finding 不混表；Adapter 崩溃不丢已完成 Case；
S0–S8 回归无退化。
