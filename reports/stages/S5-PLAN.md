# S5 阶段计划：Experiment Registry 和 Harness

文档状态：S5 PLAN
阶段：S5 Experiment Registry 和 Harness
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.6、7.7、15 节；
`MILESTONES.md` S5 节；`AGENTS.md`；`docs/adr/ADR-0001/0002/0003`；S4-RESULT/S4-REVIEW
基线：S4 Commit `ca21b7d` / Tag `aes-s4-accepted`（已验收；扩展经 ADR-0003）
日期：2026-08-02

## 1. 阶段目标

将 S3/S4 识别的实验声明转换为正式、版本化、可审核的 Experiment Registry，
并建立安全、可重复、以验收门禁为核心的 Experiment Harness。严格执行：

```text
书中提到实验 ≠ 已登记 ≠ 代码存在 ≠ 依赖可安装 ≠ 环境已准备
≠ 可执行 ≠ Smoke Test 成功 ≠ 实验通过
```

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `ca21b7d` | [OK] |
| `aes-s4-accepted` == `ca21b7d` | [OK] |
| 工作区干净 | [OK] |
| S0 冻结 21 Schema 可读 | [OK] |
| `knowledge-atom`/证据图枚举/`evidence-edges.yaml` 与 ADR-0003 一致 | [OK]（S4-REVIEW 复核） |
| `ExperimentDeclaration` 仅表示书籍实验声明 | [OK]（S3 注解层，无运行语义） |
| S1–S4 阶段报告可读 | [OK] |

## 3. 需求—模块—Schema—数据表—测试—验收追踪矩阵

| 需求（用户 S5 任务书 / MILESTONES） | 模块 | Schema/契约 | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- | --- |
| Experiment Declaration 概念分层 | registry/discover | source-block（S3 冻结） | experiment_candidates / experiment_sources | unit+integration | 声明≠登记 |
| Manifest 全字段 + 版本 + 内容哈希 | manifest.py | experiment-manifest（冻结 v1.0，additionalProperties 扩展） | experiment_versions | unit | 版本化/不可变 Run 绑定版本 |
| 实验类型与默认策略 | policy.py | — | runner_registry | unit | 类型→策略 |
| Registry 状态机（DISCOVERED…ARCHIVED） | registry/registry | — | experiments / experiment_reviews | unit+integration | 全状态迁移 |
| 准备状态机（NOT_PREPARED…READY） | harness/environment | — | experiment_environments | unit | 依赖安装≠PASSED |
| Run 状态机（PENDING_APPROVAL…INTERRUPTED） | harness/harness | — | experiment_runs | integration+security | 超时/取消/中断 |
| Result 分类（PASSED…INVALID） | harness/gates | experiment-result v1.1（ADR-0004 扩展） | experiment_results / experiment_gate_results | unit+integration | 退出码 0≠通过 |
| 上游状态导入（upstream≠aes） | registry/upstream | experiment-manifest（upstream_status/aes_status） | experiment_candidates | unit+integration | 分离存储/REVIEW_REQUIRED |
| 外部仓库治理（只登记/固定 Commit/许可证） | registry/registry | license_manifests（S2 冻结） | experiment_external_repositories | security+integration | 未审批不克隆 |
| 安全 Harness（接口/隔离/审批/资源） | harness/* | — | experiment_approvals | security | 不执行未批准脚本 |
| 命令执行安全（argv/shell=False/白名单） | harness/process | — | experiment_runs | security | 注入拒绝 |
| 环境准备可重放（指纹） | harness/environment | — | experiment_environments | unit | 指纹记录 |
| 运行记录不可变 | storage/repository | experiment-result | experiment_runs | integration | 历史不可改 |
| 指标与 Gate 结构化判定 | harness/metrics, gates | experiment-result | experiment_metrics / experiment_gates / experiment_gate_results | unit+integration | 缺失指标≠通过 |
| Evidence Artifact（哈希/敏感/保留） | harness/artifacts | evidence（冻结） | experiment_artifacts | security+integration | 哈希/路径安全 |
| Evidence Graph 集成 | evidence.py | ADR-0004 证据图扩展 | evidence_nodes / evidence_edges（0004 已有） | integration+contract | 实验可追溯 |
| 增量更新 | registry/discover | source_diff（S2 冻结）/compile diff（S3） | experiment_candidates / experiments | integration | 不删历史 |
| CLI（冻结命令不更名） | aes-cli | — | — | cli | 命令可用 |
| Migration 0005 升级/降级/往返/备份 | aes-storage 0005 | ADR-0004 | 17 张实验表 | integration | 全通过 |
| 性能基线 | 所有模块 | — | — | integration | 记录数据 |

## 4. 契约变更方案（ADR-0004）

S5 需要三类正式契约扩展，全部走 ADR-0004 流程：

1. **Evidence Graph 扩展**（EVIDENCE-MODEL.md v1.1 → v1.2，evidence-edges.yaml 追加）：
   - 新节点（冻结驼峰命名）：`ExperimentVersion`、`ExperimentResult`、`Environment`、`ExperimentGate`；
   - 新边（大写命名）：`DECLARED_BY`、`REGISTERED_FROM`、`VERSION_OF`、`EXECUTED_AS`、
     `PRODUCED`、`MEASURED_BY`、`EVALUATED_BY`、`PASSED_GATE`、`FAILED_GATE`、`RUN_IN`；
   - 既有边扩展允许组合：`SUPPORTS`/`CONTRADICTS`（Experiment/ExperimentRun/ExperimentResult →
     KnowledgeAtom/ExperimentDeclaration）、`VERIFIES`/`PARTIALLY_VERIFIES`/`INVALIDATES`
     （ExperimentRun → ExperimentDeclaration/KnowledgeAtom）、`SUPERSEDES`（ExperimentVersion/ExperimentResult）、
     `REVIEWED_AS`（ReviewDecision → Experiment/ExperimentResult）、`CONTAINS`
     （Experiment → ExperimentVersion/ExperimentRun；ExperimentRun → ExperimentResult；
     ExperimentVersion → ExperimentGate）。
2. **experiment-result.schema.yaml v1.0 → v1.1**：`status` 枚举追加
   `INCONCLUSIVE`、`ENVIRONMENT_BLOCKED`、`DEPENDENCY_BLOCKED`、`INVALID`（向后兼容纯追加），
   同步 valid/invalid 示例与契约测试。
3. **experiment-manifest 语义扩展**：冻结 Schema `additionalProperties: true`，无需改 Schema；
   Manifest 模型通过附加字段承载 version/type/risk/network_policy/gates 等全字段，ADR 记录语义。

禁止未经 ADR 修改已冻结契约；其余 20 个公共 Schema 零改动。

## 5. Experiment Declaration → Registry 映射

```text
CompileRun（usable=COMPILED）
  → SourceDocument（file_class 过滤）
  → SourceBlock（EXPERIMENT_DECLARATION / EXPERIMENT_STEP / METRIC_DECLARATION）
  → source_block_annotations（EXPERIMENT_ID/TITLE/PURPOSE/STEP/ENVIRONMENT/METRIC/ACCEPTANCE_GATE）
  → ExperimentCandidate（缺失字段诊断）
  → Registry Review → Registered Experiment（Manifest v1）
```

状态文件（S2 已登记于 snapshot.meta.status_file_entries）与实验根目录
（snapshot.meta.experiment_roots）仅作上游状态/目录存在性输入，绝不直接判定通过。

## 6. Manifest 与 ID

* `experiment_id`：`EXP-<snapshot-slug>-<chapter>-<序号>`（匹配冻结 pattern
  `^EXP-([a-z0-9]+-)*[a-z0-9]+$`），不用数据库自增；
* Manifest `version` 从 1 起；修改执行协议/指标/Gate 产生新版本，旧版本只读保留；
* `content_hash` = SHA-256(规范化 JSON，排除 content_hash 自身与时间戳字段)；
* 命令一律结构化 `argv` 数组，禁止默认 shell；凭据只存引用/占位，禁止明文。

## 7. 状态机

### Registry
`DISCOVERED → CANDIDATE → REVIEW_REQUIRED → REGISTERED → (SUPERSEDED|ARCHIVED|REJECTED)`

### Preparation
`NOT_PREPARED → DEPENDENCY_BLOCKED | LICENSE_BLOCKED | CREDENTIAL_BLOCKED | HARDWARE_BLOCKED → READY → PREPARATION_FAILED`

### Run
`PENDING_APPROVAL → APPROVED → QUEUED → PREPARING → RUNNING → (COMPLETED|FAILED|TIMED_OUT|CANCELLED|INTERRUPTED)`，取消经 `CANCELLING`。

### Result
`PASSED | FAILED | PARTIAL | INCONCLUSIVE | NOT_REPRODUCIBLE | ENVIRONMENT_BLOCKED | DEPENDENCY_BLOCKED | SKIPPED | INVALID`

规则：Run COMPLETED ≠ Result PASSED；退出码 0 ≠ 通过；缺失核心指标 → INCONCLUSIVE/INVALID；
阻断 Gate 任一失败 → 不得 PASSED；Manual Review 未完成 → 不得 PASSED。

## 8. Harness 架构

```text
Experiment Manifest → Policy Resolution → Approval Check → Workspace Provisioning
→ Environment Preparation → Runner Selection → Resource Guard → Execution
→ Output Capture → Metric Adapter → Gate Evaluator → Artifact Collection
→ Cleanup → Immutable Run Record
```

正式接口（harness/base.py）：`ExperimentRunner`、`EnvironmentProvider`、`WorkspaceProvider`、
`ResourceLimiter`、`MetricCollector`、`GateEvaluator`、`ArtifactCollector`、`CleanupHandler`、
`ApprovalProvider`。核心代码不按标题/章节硬编码执行逻辑；Runner 按实验类型与策略选择。

隔离优先级（默认无执行 → 受控 Python 子进程 → 临时 venv → Docker → 用户自定义）；
Docker 非强制依赖，高风险实验无 Docker 则保持 BLOCKED。

## 9. 审批模型

必须审批：克隆外部仓库、安装第三方依赖、启用网络、远程模型 API、本地凭证、GPU、
Shell Runner、运行高风险代码、写 Workspace 外、超资源限制。审批绑定
experiment_id + manifest_version + operation + scope + 过期时间；无永久"全部允许"。

## 10. 指标与 Gate

* Metric：metric_id/name/value/unit/aggregation/source/collector/validity；
* Gate 类型：THRESHOLD/RANGE/BOOLEAN/EXACT_MATCH/SET_MEMBERSHIP/CUSTOM_DETERMINISTIC/MANUAL_REVIEW；
* Gate 结果记录 operator/expected/actual/passed/blocking/reason；Gate 版本绑定 Manifest 版本；
  阈值修改不得重新解释旧 Run。

## 11. Artifact 模型

Artifact 类型 13 种（STDOUT…CUSTOM）；记录 ID/类型/文件名/MIME/大小/SHA-256/生成时间/Run/
Producer/敏感标记/保留策略/本地路径/完整性。写入受控目录、原子写入、防路径逃逸、
超大限制；stdout/stderr 大文本不无界入主库（入库仅元数据+哈希，文件存受控 artifacts 目录）。

## 12. Evidence Graph 扩展（ADR-0004）

节点：ExperimentVersion/ExperimentResult/Environment/ExperimentGate 新增；复用
Experiment/ExperimentRun/EvidenceArtifact/ReviewDecision/ExperimentDeclaration。
边：10 条新增 + 既有边扩展允许组合（见 §4）。Experiment→DECLARED_BY→ExperimentDeclaration→
CONTAINS→SourceBlock 保证完整追溯；Run→Manifest 版本与 Commit；Result→Metric/Gate/Artifact。
实验结果不直接创建 Standard Rule（S6 消费 S5 已审核结果）。

## 13. 数据表与索引（Migration 0005）

17 张表：experiment_candidates、experiments、experiment_versions、experiment_sources、
experiment_dependencies、experiment_external_repositories、experiment_reviews、
experiment_approvals、experiment_environments、experiment_runs、experiment_metrics、
experiment_gates、experiment_gate_results、experiment_artifacts、experiment_results、
experiment_diagnostics、runner_registry。

索引/约束：experiments.experiment_id 唯一；runs(experiment_id, manifest_version) 唯一；
results.run_id 唯一；artifacts(run_id, artifact_id) 唯一；gate_results(run_id, gate_id) 唯一；
FK 到 compile_runs/source_snapshots/experiments 等；Run/Result/Artifact 写入后不可 UPDATE/DELETE
（repository 层强制 + 测试验证）。stdout/stderr 存 artifacts 文件，不入库。

## 14. Migration 设计

`0005_experiments.py`：upgrade 建 17 张表；downgrade 逆序删除；
升级/降级/往返/幂等/迁移前备份/失败回滚测试齐备；S1–S4 表零改动。

## 15. 增量更新

新声明→候选；修改→新候选版本；删除→保留已登记实验并标记来源变化；
外部仓库链接/许可证变化→REVIEW_REQUIRED；Manifest 变化→新版本；Gate 变化→旧 Run 原解释；
实验代码 Commit 变化→新 Run 绑定新 Commit；未变化→复用 Registry 数据。
不得因正文改动删除历史实验结果。

## 16. 中断与回滚

Run 生命周期记录状态；执行中断→INTERRUPTED + 结构化错误；workspace 清理；
审批过期拒绝执行；Manifest 版本不匹配拒绝执行；数据库写入失败单事务回滚。

## 17. 跨平台限制

Windows：资源限制（CPU/内存/进程数）OS 级不可靠时标记能力缺口、提升风险等级、
要求额外批准；不得声称等价 Linux 容器。符号链接用例沿用 S1 跳过原因与补跑命令。

## 18. 审查隔离（S5 固定流程）

```text
完成实现 → 首次完整验收 → Commit → create_review_sandbox.py --commit <sha>
→ 主流程在副本内只读核对（不启动审查子 Agent）→ verify_isolation.py
→ 主工作区修复 → 新 Commit → 新副本复审 → 再次 verify_isolation → 完整验收
```

禁止在主工作区启动审查子 Agent；审查期间主工作区零写入；结果写入 S5-REVIEW.md。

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
uv run pytest tests/network      # 默认 deselected，不依赖真实网络
uv run pytest                    # 全量（-m "not network"）
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

## 20. 性能预算

单实验 Run 启动 < 2s、Gate 判定 < 100ms、Artifact 校验 < 1s（100MB 内）；
500 实验发现 < 10s；数据库增长记录于 S5-RESULT。
