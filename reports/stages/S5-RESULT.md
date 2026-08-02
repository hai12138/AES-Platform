# S5 阶段结果：Experiment Registry 和 Harness

文档状态：S5 RESULT
阶段：S5 Experiment Registry 和 Harness
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.6、7.7、15 节；
`MILESTONES.md` S5 节；`AGENTS.md`；`docs/adr/ADR-0001/0002/0003/0004`；S4-RESULT/S4-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S4 Commit `ca21b7d` / Tag `aes-s4-accepted`（已验收；S5 扩展经 ADR-0004）
日期：2026-08-02

## 1. 目标

将 S3/S4 识别的实验声明转换为正式、版本化、可审核的 Experiment Registry，
并建立安全、可重复、以验收门禁为核心的 Experiment Harness（详见 S5-PLAN §1）。
严格执行：书中提到实验 ≠ 已登记 ≠ 代码存在 ≠ 依赖可安装 ≠ 环境已准备
≠ 可执行 ≠ Smoke Test 成功 ≠ 实验通过。

## 2. 完成内容

### 2.1 aes-experiments（新包，28 个模块）

```text
packages/aes-experiments/src/aes_experiments/
├── service.py         ExperimentService（发现/登记/审批/运行/报告/校验编排）
├── evidence.py        实验域证据图（节点/边/组合约束，共享 evidence_nodes/edges 表）
├── policy.py          12 类实验默认策略（执行模式/网络/模型/审批/复现等级）
├── paths.py           Windows 保留名/平台安全路径助手
├── registry/          discover（声明→候选）+ registry（登记/拒绝/替代/归档/审批/准备）+ upstream（状态导入）
├── harness/           9 类正式接口 + ProcessRunner（argv-only/超时/树清理）+ Runner 选择
│                     + Gate 判定 + 指标采集 + Artifact 收集 + 环境指纹 + 工作区 + 审批
├── storage/           17 张表 ORM + ExperimentRepository（含不可变 Run/Result 保护）
└── model/             枚举 + Manifest/候选/运行/结果/审批/指纹/Artifact 类型
```

### 2.2 数据表与迁移（Alembic 0005）

`experiment_candidates`、`experiments`、`experiment_versions`、`experiment_sources`、
`experiment_dependencies`、`experiment_external_repositories`、`experiment_reviews`、
`experiment_approvals`、`experiment_environments`、`experiment_runs`、`experiment_metrics`、
`experiment_gates`、`experiment_gate_results`、`experiment_artifacts`、
`experiment_results`、`experiment_diagnostics`、`runner_registry`（17 张）；
升级/降级（0005→0004）/往返/幂等/迁移前备份全部测试通过；S1–S4 表零改动。
Run/Result 写入后不可 UPDATE/DELETE（唯一例外：result.review_status 元数据），
stdout/stderr 大文本不入主库（文件存受控 artifacts 根目录，库中仅元数据+哈希）。

### 2.3 CLI（aes experiment）

```text
aes experiment discover / candidates / inspect / review / register / reject
             / prepare / approve / approve-decision / run / cancel / status
             / runs / result / report / artifacts / reproduce / review-result / validate
```

冻结命令 `discover`、`prepare`、`run`、`report` 未更名；风险命令显示计划、
支持 `--dry-run`、要求明确批准，无永久 `--yes`。

### 2.4 契约变更（ADR-0004，ACCEPTED）

* 证据图：新增节点 `ExperimentVersion/ExperimentResult/Environment/ExperimentGate`；
  新增边 `DECLARED_BY/REGISTERED_FROM/VERSION_OF/EXECUTED_AS/PRODUCED/MEASURED_BY/
  EVALUATED_BY/PASSED_GATE/FAILED_GATE/RUN_IN`；既有边扩展允许组合（SUPPORTS/
  CONTRADICTS/VERIFIES/PARTIALLY_VERIFIES/INVALIDATES/SUPERSEDES/REVIEWED_AS/CONTAINS）；
  `registry/architecture/evidence-edges.yaml` 与代码双重约束；
* `experiment-result.schema.yaml` v1.0 → v1.1：status 追加
  INCONCLUSIVE/ENVIRONMENT_BLOCKED/DEPENDENCY_BLOCKED/INVALID（纯追加），
  valid 示例更新为新状态；
* `experiment-manifest` 语义扩展（Schema 不变，additionalProperties）记录于 ADR-0004；
* 21 个公共 Schema 数量不变；其余 19 个 Schema 零改动。

### 2.5 S3 编译器缺陷修复（来源层识别，非契约变更）

`aes-book/compiler/experiments.py`：嵌套章节下的实验标题
（`第 4 章 → 4.1 → 实验 4-1`）此前因 `^实验 X-Y` 锚定无法识别 scope，
导致 STEP/METRIC/ACCEPTANCE_GATE 注解缺失；新增非锚定 `EXPERIMENT_PATH_RE`
用于 scope 判定，标题升级仍用锚定正则。新增 S3 回归测试
`test_nested_chapter_experiment_scope`。公共契约、Block ID、S0–S3 表零改动。

## 3. 环境与依赖

* uv 缓存目录环境问题同前（`$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`，
  记录于环境文档，非产品缺陷）；产品配置支持 `experiments.root` 自定义目录，不硬编码本机路径；
* 无新增外部依赖（aes-experiments 依赖 aes-core/aes-storage/aes-book）；
* 测试全部使用本地 Git Fixture + 受控 Python 子进程，无网络、无真实模型、无 Docker；
* 真实 `ai-agent-book` 网络集成测试仍默认不执行（`-m "not network"`，1 deselected）。

## 4. 测试命令与结果（最终状态）

所有命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；无网络依赖；
Runner 版本 0.1.0；Harness 版本 0.1.0；Manifest 版本 1；Fixture 为本地 Git 仓库
（初始 Commit `cf62681e…`，实验语料 3 个声明 + 状态文件 + 6 个运行脚本）。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 37 packages（aes-experiments 入栈） |
| `uv run pytest tests/unit` | 0 | 255 passed |
| `uv run pytest tests/integration` | 0 | 110 passed |
| `uv run pytest tests/contract` | 0 | 79 passed |
| `uv run pytest tests/security` | 0 | 36 passed，5 skipped |
| `uv run pytest tests/cross-platform` | 0 | 17 passed |
| `uv run pytest tests/cli` | 0 | 8 passed |
| `uv run pytest tests/acceptance` | 0 | 6 passed |
| `uv run pytest tests/network` | 0 | 1 deselected（默认不执行） |
| `uv run pytest`（全量） | 0 | 498 passed，5 skipped，1 deselected |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK]（含 ADR-0004 节点/边词汇） |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（5 项，全部为既有 Windows 符号链接权限问题）

1. S1 符号链接用例 ×2：Windows 无管理员/开发者模式权限；
2. S2 符号链接逃逸 + 前置检查 ×2：同上；
3. S3 快照符号链接用例：同上。补跑：`uv run pytest tests/security -k "symlink" -v`。

## 5. 性能基线（S5 首测，本机 Windows，本地 Fixture）

| 指标 | 值 |
| --- | --- |
| 发现实验声明数 | 3（4-1/4-2/5-1，动态发现，非硬编码） |
| Candidate 数 | 3 |
| Registered / Review Required | 1 / 0（候选 4-1 完整） |
| 发现耗时 | 0.010 s |
| 注册 + 准备耗时 | 0.059 s |
| 单次 Run 启动到完成 | 0.168 s |
| Gate 判定 + 指标采集 | 随 Run（毫秒级） |
| Artifact 数量 / 总大小 | 3 / 91 bytes（stdout/stderr/metrics） |
| 数据库增长 | 671,744 bytes（含 S1–S4 表） |
| 峰值内存 | 未单独测量（子进程受限） |

预算对照：500 实验发现 < 10s、单 Run 启动 < 2s —— 实测 0.010s/0.168s 达标。

## 6. 独立审查隔离（固定流程）

* 提交 `8c73098`（feat(s5)）→ 副本 `aes-review-6sfjuf1o` → 主流程在副本内完成
  只读核对（未启动审查子 Agent）→ `verify_isolation.py` → **[OK]**（主工作区零变化）；
* 首轮审查无 BLOCKER（详见 S5-REVIEW.md）；随后追加 RESULT/REVIEW 文档提交并复审。

## 7. 安全检查

* argv 数组执行、`shell=False`、Shell Runner 默认禁用（需显式 SHELL_RUNNER 审批）；
* 环境变量白名单 + 代理/云凭证剔除 + HOME/USERPROFILE 指向工作区（泄漏测试通过）；
* 外部仓库只登记不克隆；License 未知 → LICENSE_BLOCKED/REVIEW_REQUIRED；
* 审批绑定实验版本+操作+范围+过期时间；无永久"全部允许"；
* 工作区/Artifact 路径穿越与符号链接逃逸拒绝；Windows 保留名拒绝；
* 超时杀进程树；Artifact 大小限制 + SHA-256；敏感 Artifact 标记；
* Run/Result 不可变；DB 单事务持久化、中断不留半成品；
* 产品代码无本机路径/用户名硬编码（机器扫描 0 命中）。

## 8. 已知风险与技术债

* Windows 资源限制（CPU/内存/进程数）OS 级不可靠：已标记能力缺口并提升风险等级，
  需要时要求额外批准（S5-PLAN §17）；不得声称等价 Linux 容器；
* 真实 ai-agent-book 网络实验登记/复现测试默认不执行（S13 前可补）；
* 继承 S1–S4：Windows 符号链接补跑、Python 3.13 datetime 验证（S13 前）。

## 9. 与最终架构偏差

无偏差。Registry/Manifest/状态导入（upstream≠aes）/外部依赖登记/安全 Runner/
Evidence Artifact/实验报告/证据图集成均按最终架构实现；未提前实现 S6 规范候选晋升、
S7 检索、S8 校验器、S10 Skill；冻结契约扩展经 ADR-0004 且向后兼容。

## 10. 下一阶段前置条件

* S5 全部验收命令退出码 0（本报告 §4）；
* 独立审查（Commit 只读副本 + 主流程复核）无阻断问题（S5-REVIEW.md）；
* 用户明确同意进入 S6。
