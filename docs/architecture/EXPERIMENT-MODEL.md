# AES Lab 实验模型（EXPERIMENT MODEL）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 7.5、7.6 节  
对应契约：`experiment-manifest.schema.yaml`、`experiment-result.schema.yaml`、`evidence.schema.yaml`

## 1. 目的

把 `ai-agent-book` 中的实验变成可验证、可复现、可追溯的证据，而不是“目录是否存在”的断言。

## 2. 自动发现

* 实验数量必须动态发现，禁止硬编码（包括禁止硬编码为 95）；
* 扫描快照内的实验目录与 `EXPERIMENT_STATUS.md`；
* 发现结果生成 Experiment Manifest；
* 外部仓库默认只登记（source_repository / source_commit / license / redistribution_allowed /
  local_clone_allowed / included_in_distribution），不自动克隆；
* 克隆外部仓库前检查许可证；未确认许可证的外部仓库不得打包进安装包。

## 3. Experiment Manifest

```yaml
experiment_id:
chapter:
title:
source_snapshot:
source_path:
external_repository:
external_commit:
license:
purpose:
hypotheses:
inputs:
environment:
dependencies:
hardware:
credentials:            # 只存引用/占位，禁止明文
execution_protocol:
metrics:
acceptance_gates:       # 真实验收门禁，至少 1 项
upstream_status:        # 上游声明状态
aes_status:             # AES 本地状态
last_run:
evidence_artifacts:
```

`upstream_status` 与 `aes_status` 是两个独立字段：

* upstream_status：书/上游仓库声明的状态；
* aes_status：AES Lab 本地复现的真实状态。

## 4. 实验状态机

```text
DISCOVERED
REGISTERED
DEPENDENCY_BLOCKED
READY
RUNNING
PASSED
FAILED
PARTIAL
NOT_REPRODUCIBLE
SKIPPED
```

迁移规则：

* DISCOVERED → REGISTERED：Manifest 保存成功；
* REGISTERED → READY：依赖/环境满足（仅表示可运行，不代表会通过）；
* READY → RUNNING → PASSED/FAILED/PARTIAL/NOT_REPRODUCIBLE；
* 任何前置缺失 → DEPENDENCY_BLOCKED；
* SKIPPED 必须记录原因。

## 5. 什么不算通过

禁止仅凭以下条件判定实验通过：

* 目录存在；
* 依赖安装成功；
* Import 成功；
* Smoke Test 成功；
* README 声称可运行；
* 上游 status 为 completed/passed。

实验通过的唯一依据：验收门禁全部通过 + 结果证据（Evidence Artifact）完整 + 可复现。

## 6. 验收门禁与结果证据

```yaml
result_id:
experiment_id:
run_id:
status: PASSED | FAILED | PARTIAL | NOT_REPRODUCIBLE | SKIPPED
started_at:
finished_at:
environment: {os, python_version, hardware}
acceptance_gate_results:   # 每个门禁：gate_id, passed, evidence
metrics:
evidence_artifacts:        # 路径 + 哈希
runner_version:
log_ref:
exit_code:
summary:
```

## 7. Runner 安全

* 不执行未批准脚本；
* 外部仓库脚本默认不运行，需显式批准并检查许可证；
* 在隔离环境（容器/虚拟环境/临时目录）中运行；
* 网络与凭据按需最小化；
* 每个运行记录审计日志。

## 8. 实验报告

`aes experiment report` 输出：

* 实验数量统计（动态）；
* 三态汇总：源码存在 / 可运行 / 已通过；
* 每实验状态与最后运行时间；
* 门禁结果与证据引用；
* 与书籍章节、快照的追溯链接。

## 9. 与证据模型的关系

Experiment 与 ExperimentRun 是证据图节点；ExperimentRun 通过 VERIFIES /
PARTIALLY_VERIFIES / INVALIDATES 边支持或否定知识原子、实验声明与规则候选，
构成 E2/E3 证据等级的基础。

## 10. 验收要点（S5）

* 实验数量动态发现；
* 目录存在不等于通过；
* Runner 不执行未批准脚本；
* 失败和部分完成被正确表示；
* 每个实验可追溯至书籍章节与快照。
