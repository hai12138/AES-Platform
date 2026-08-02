# S9 阶段结果：Runtime Evaluation 和 Semantic Review

文档状态：S9 RESULT
阶段：S9 Runtime Evaluation 和 Semantic Review
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.4、8、9、15 节；
`MILESTONES.md` S9 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S8-RESULT/S8-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S8 Commit `654ce51` / Tag `aes-s8-accepted`（已验收；S9 未修改任何已冻结契约）
日期：2026-08-02

## 1. 目标

在明确授权、隔离环境和可重置状态下，运行目标 Agent 项目的评估场景，采集对话、
工具、RAG、安全、性能与成本证据，并通过确定性评分与受控语义审查生成可复现的
运行时评估结果（详见 S9-PLAN §1）。保持：项目能启动 ≠ 评估通过；
HTTP 200 ≠ 回答正确；模型自评良好 ≠ 任务成功；退出码 0 ≠ Gate 通过；
单轮正确 ≠ 多轮状态正确；语义审查认为有问题 ≠ 确定性 MUST FAIL。

## 2. 完成内容

### 2.1 aes-evaluation（29 个模块）

```text
packages/aes-evaluation/src/aes_evaluation/
├── dataset.py        Evaluation Dataset/Case（DS- 冻结契约，15 类型 Case，内容哈希）
├── runtime/          plan（ExecutionPlan+审批绑定指纹/版本/过期）、sandbox（5 级能力矩阵）、
│                     process（argv-only 安全子进程、输出/超时限制、进程树清理）、
│                     adapters（Command/HTTP localhost/Fixture，by_category 行为分发）、
│                     reset（8 种 Reset 策略，失败停止后续 Case）
├── execution/        trace（脱敏、顺序、完整性）、observers（Tool/Retrieval/State）、
│                     collectors（性能 UNAVAILABLE 语义、版本化 Fixture 定价）
├── scoring/          14 个确定性 Scorer（不调用模型，错误隔离，INCONCLUSIVE 语义）
├── semantic.py       Semantic Reviewer（Rubric 版本、抗注入、Provider 降级、不产生 MUST FAIL）
├── gates.py          Gate（8 类型）+ Case 结果分类（11 态）
├── findings.py       Runtime Finding（独立于 S8 Static Finding，绑定 Case Run）
├── service.py        EvaluationService（plan/approve/run/cancel/compare/semantic-review-run，
│                     不可变 Run、Reset 失败停止、Adapter 崩溃不丢已完成 Case）
├── reports.py        Evaluation 四格式 + Combined Assurance（静态+运行时联合报告）
└── storage/          24 张表 ORM + EvaluationRepository
```

### 2.2 数据表与迁移（Alembic 0009，24 张表）

清单见 S9-PLAN §13。升级/降级（0009→0008）/往返/备份/幂等测试通过；
S1–S8 表零改动；Evaluation Run/Case Run/Trace/Score/Gate 结果只增不覆盖；
S5 Experiment Run 不写入项目评估表；S8 Static Finding 不写入 Runtime Finding 表；
大 Trace/Artifact 受控文件存储（DB 存元数据/哈希）；敏感字段脱敏。

### 2.3 CLI

```text
aes evaluate dataset list / inspect / validate
aes evaluate plan / approve / run / cancel / status / inspect / cases / trace
            / report / compare
aes semantic-review run / inspect
aes assurance report <audit-id> <evaluation-run-id>
```

风险操作先出 Plan、支持 dry-run、显示命令/网络/文件权限、要求绑定范围审批，
无永久 `--yes` 绕过；未知项目默认 NO_EXECUTION。

### 2.4 契约（本阶段无 ADR，零冻结契约修改）

`git diff 654ce51..feb5bf2` 只含 S9 实现、测试、S9-PLAN、uv.lock；
`schemas/`、`MILESTONES.md`、`AGENTS.md`、`registry/`、`docs/architecture/`、
`docs/product/` 零改动；21 个公共 Schema 数量不变；
`evaluation-dataset.schema.yaml`（DS-[0-9]+、tasks）按冻结契约测试。

## 3. 环境与依赖

* 新工作区包 aes-evaluation（冻结模块清单中已存在，无清单改动；
  因 aes-evidence 为空占位包，从 pyproject 依赖中移除，本阶段未 import）；
* 无网络、无真实云端模型、无 Docker、无用户密钥；Fixture 确定性 Agent 驱动；
  Command Adapter 在审批下执行本地 fixture 脚本（argv-only）；
* uv 缓存环境问题同前（非产品缺陷）。

## 4. 测试命令与结果（最终状态）

Runtime Adapter 版本 0.1.0；Dataset DS-9001 v1.0.0；Scorer 0.1.0；
Rubric rubric-v1；Standard Snapshot SNAP-TEST；Fixture 全类别确定性 Agent。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 51 packages（aes-evaluation 入栈） |
| `pytest tests/unit -k evaluation` | 0 | 36 passed |
| `pytest tests/integration/test_evaluation_*` | 0 | 12 passed |
| `pytest tests/security/test_evaluation_security.py` | 0 | 8 passed |
| `pytest tests/cross-platform/test_evaluation_cross_platform.py` | 0 | 2 passed |
| `pytest tests/contract/test_s9_contracts.py` | 0 | 6 passed |
| `pytest tests/cli/test_evaluation_cli.py` | 0 | 2 passed |
| `pytest tests/acceptance/test_s9_acceptance.py` | 0 | 1 passed |
| `pytest`（全量） | 0 | 830 passed，7 skipped，1 deselected |
| `aes-dev validate-schemas` | 0 | [OK] |
| `aes-dev validate-doc-links` | 0 | [OK] |
| `aes-dev validate-architecture` | 0 | [OK] |
| `aes-dev validate-milestones` | 0 | [OK] |
| `aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（7 项，全部为既有 Windows 符号链接/Junction 权限问题）

```text
tests/security -k symlink：Windows 符号链接创建需管理员权限；
保留补跑命令：uv run pytest tests/security -k symlink -v
```

### deselected（1 项）

`tests/network`：真实 ai-agent-book 网络测试默认不执行（`-m "not network"`）。

## 5. 质量门禁

| 门禁 | 结果 |
| --- | --- |
| 未审批项目执行次数 | 0（run 强制有效审批；无审批/过期/指纹变化均拒绝） |
| 未审批网络访问次数 | 0（HTTP Adapter 仅 localhost，测试用回环端口） |
| 用户秘密明文进 Trace/报告 | 0（Trace 与观察值脱敏测试） |
| Reset 失败后继续执行 Case | 0（ENVIRONMENT_CONTAMINATED 后全部 NOT_EXECUTED） |
| 退出码 0+Gate 失败判 PASSED | 0（classify 测试） |
| Semantic Reviewer 产生 MUST FAIL | 0（只输出 COMPLETED/REVIEW_REQUIRED/错误态） |
| 未知指标用 0 伪装 | 0（available=False + UNAVAILABLE 语义测试） |
| 不可重试错误无限重复 | 0（ToolCallObserver._retry_sanity 测试） |
| Evaluation 历史原地修改 | 0（幂等同 run_id；无覆盖路径） |
| 重复评估可复现 | [OK]（同 run_id + case_counts 一致） |
| Static/Runtime Finding 不混表 | [OK]（分表断言） |
| Adapter 崩溃不丢已完成 Case | [OK]（逐 Case ERROR 记录） |

## 6. 性能基线（DS-9001，15 Case，本地 Fixture）

| 指标 | 值 |
| --- | --- |
| 全量评估时间 | 523 ms（34.9 ms/Case） |
| PASSED / FAILED / NOT_APPLICABLE | 9 / 5 / 1 |
| Trace Event 数量 | 38 |
| Score 数量 | 20 |
| 峰值内存 | 1.0 MB |
| Deterministic Score | 0.833 |

## 7. 结论

S9 全部验收通过：Evaluation Dataset/Case、执行计划与审批、Sandbox 能力分级、
三种 Runtime Adapter、环境重置、Trace/Tool/RAG/State 观察、性能/成本采集、
确定性 Scorer、受控 Semantic Reviewer、Gate 与 11 态结果、Runtime Finding、
不可变 Evaluation Run、联合保证报告均实现并有测试；S0–S8 全量回归通过；
无阻断问题。
