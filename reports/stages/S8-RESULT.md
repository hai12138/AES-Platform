# S8 阶段结果：Project Inspector 和静态 Validator

文档状态：S8 RESULT
阶段：S8 Project Inspector 和静态 Validator
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.3、8、9、15 节；
`MILESTONES.md` S8 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S7-RESULT/S7-REVIEW
执行人：AES Lab 主开发 Agent（root）
基线：S7 Commit `cca3bc5` / Tag `aes-s7-accepted`（已验收；S8 未修改任何已冻结契约）
日期：2026-08-02

## 1. 目标

在不执行、不导入、不安装目标项目代码的前提下，安全识别 Agent 项目的技术栈、
架构与能力，依据版本化 Profile 和 Standard Snapshot 解析适用规则，并通过
确定性静态检查生成带文件、行号、证据和修复建议的项目审查报告
（详见 S8-PLAN §1）。保持：识别 ≠ 正确使用；关键字 ≠ 能力实现；
找不到证据 ≠ 不存在；模型推测 ≠ 静态验证事实；语义建议 ≠ 确定性违规。

## 2. 完成内容

### 2.1 aes-inspector（24 个模块）

```text
packages/aes-inspector/src/aes_inspector/
├── scan/        SecurityBoundary + FileInventory（路径穿越/符号链接/Junction/
│                Windows 保留名/大小写/超大文件/最大数量/最大深度/二进制/无效 UTF-8/
│                .gitignore+AES 排除/可配置忽略/中断恢复/部分扫描状态）
├── detectors/   Detector 接口 + Registry + 20 个检测器（Python/JS-TS/通用/
│                LLM Provider/Agent 框架/Prompt/Tool/MCP/RAG/Memory/拓扑/
│                评估/可观测/部署/CI/安全控制；冲突保留多方证据；崩溃隔离）
├── inventory_builder.py  ProjectInventory（版本化、相对路径、无秘密、指纹）
├── capability.py         Capability Graph（19 节点/13 边，静态证据，无悬空节点）
├── profiles.py           Profile 推荐（可解释，证据驱动，冲突 REVIEW_REQUIRED）
├── service.py            inspect 编排（scan→detect→inventory→graph→recommend）
└── storage/              12 张表 ORM + InspectorRepository
```

### 2.2 aes-validator（24 个模块）

```text
packages/aes-validator/src/aes_validator/
├── project_config.py  .aes/project.yaml / aes.lock / exceptions（不静默覆盖，原子写）
├── resolution.py      Standard Resolution（lock→project→user→active；无 Release 报错）
├── applicability.py   Rule Applicability（Profile/Scope/Excludes/异常；不适用≠PASS）
├── validators/        7 个 Static Validator（AES-100-001/200-001/400-001/500-001/
│                      600-001/600-002/700-001/700-002；RUNTIME 规则→NOT_CHECKED）
├── evidence.py        Evidence（15 类型，脱敏，限长，哈希随内容变化，可复验）
├── findings.py        Finding 分类（8 状态；稳定 ID；不编造行号）
├── scoring.py         评分（MUST/SHOULD 分离；Coverage；NOT_CHECKED≠PASS；
│                      REVIEW_REQUIRED≠FAIL；阻断 MUST FAIL→FAILED；版本化）
├── audit.py           AuditService（持久化不可变 Audit；Changed-only 增量差异报告；
│                      Validator 崩溃隔离；compare）
├── reports/           Terminal/JSON/Markdown/HTML（转义）/SARIF（AES Rule ID、
│                      相对 URI、行列一致、REVIEW_REQUIRED→note）
└── storage/           11 张表 ORM + ValidatorRepository
```

### 2.3 数据表与迁移（Alembic 0008，23 张表）

Inspector 12 张 + Validator 11 张（清单见 S8-PLAN §13）。升级/降级（0008→0007）/
往返/备份/幂等测试通过；S1–S7 表零改动；Audit/Finding/历史报告不可变；
文件正文不无界入库（仅 Evidence 与哈希）；S9 Runtime Result 不混入静态 Finding 表；
项目绝对路径不作为公开实体 ID。

### 2.4 CLI

```text
aes project init / inspect / inventory / profiles / lock / status
aes validate <path> [--profile --standard --format terminal|json|markdown|html|sarif
                    --changed-only --dry-run]
aes audit <path>            # 运行审计
aes audit inspect <id> / compare <old> <new> / report <id>
```

`aes project lock <path>` 因锁文件必须写入项目目录而采用路径参数（实现说明）；
扫描/审查命令支持 `--dry-run`、排除路径、文件/大小限制、输出格式与明确的无网络状态。

### 2.5 契约（本阶段无 ADR，零冻结契约修改）

`git diff cca3bc5..06a6551` 只含 S8 实现、测试、S8-PLAN、uv.lock；
`schemas/`、`MILESTONES.md`、`AGENTS.md`、`module-dependencies.yaml`、
`evidence-edges.yaml`、`docs/architecture/`、`docs/product/` 零改动；
21 个公共 Schema 数量不变（project-inventory/validation-result/project-lock
冻结 Schema 原样存在）。

## 3. 环境与依赖

* 新增工作区包 aes-inspector / aes-validator（冻结模块清单中已存在，无清单改动）；
* 无网络测试、无真实模型、无项目代码执行；全部本地 Fixture；
* uv 缓存环境问题同前（非产品缺陷）。

## 4. 测试命令与结果（最终状态）

Detector 版本 0.1.0；Validator 版本 0.1.0；Standard Release AES 1.0.0（S8 测试标准，
8 条规则全量入快照）；Fixture：合规/违规 Python Agent、RAG Agent、JS-TS、通用配置。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 50 packages（aes-inspector/aes-validator 入栈） |
| `pytest tests/unit -k "inspector or validator"` | 0 | 55 passed，1 skipped |
| `pytest tests/integration/test_project_*` | 0 | 25 passed |
| `pytest tests/security/test_project_security.py` | 0 | 11 passed，1 skipped |
| `pytest tests/cross-platform/test_project_cross_platform.py` | 0 | 4 passed |
| `pytest tests/contract/test_s8_contracts.py` | 0 | 6 passed |
| `pytest tests/cli/test_project_cli.py` | 0 | 4 passed |
| `pytest tests/acceptance/test_s8_acceptance.py` | 0 | 1 passed |
| `pytest`（全量） | 0 | 761 passed，7 skipped，1 deselected |
| `aes-dev validate-schemas` | 0 | [OK] |
| `aes-dev validate-doc-links` | 0 | [OK] |
| `aes-dev validate-architecture` | 0 | [OK] |
| `aes-dev validate-milestones` | 0 | [OK] |
| `aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（7 项，全部为既有 Windows 符号链接/Junction 权限问题）

```text
tests/security -k symlink（含 S8 Junction 2 项）：Windows 上符号链接创建需管理员权限；
保留补跑命令：uv run pytest tests/security -k symlink -v
```

### deselected（1 项）

`tests/network`：真实 ai-agent-book 网络测试默认不执行（`-m "not network"`）。

## 5. 质量门禁

| 门禁 | 结果 |
| --- | --- |
| Fixture 项目代码执行次数 | 0（只读扫描 + 静态解析） |
| 网络访问次数 | 0 |
| 已知秘密明文进入报告 | 0（脱敏测试覆盖 HTML/SARIF/Evidence） |
| 文件路径逃逸 | 0（穿越/符号链接/Junction 测试） |
| 确定性 MUST 误判 | 0（合规项目 0 FAIL；违规项目稳定 FAIL） |
| REVIEW_REQUIRED 不计 FAIL | [OK]（评分单元 + 集成测试） |
| NOT_CHECKED 不计 PASS | [OK] |
| SARIF 行号与原始文件一致 | [OK]（AES-200-001 FAIL 行号断言） |
| 重复审查可复现 | [OK]（同 audit_id + findings 完全一致） |
| Changed-only 不遗漏规则 | [OK]（全规则重算 + 增量差异报告） |
| Validator 崩溃不丢其他规则 | [OK]（ERROR 单规则隔离） |

## 6. 性能基线（本地 Fixture：45 文件 / 1455 字节）

| 指标 | 值 |
| --- | --- |
| 全量 inspect | 561 ms |
| 全量 audit | 167 ms |
| 报告生成（Terminal/HTML） | 0.08 / 0.14 ms |
| 峰值内存 | 1.0 MB |
| Finding / Applicability 行 | 8 / 8 |

## 7. 结论

S8 全部验收通过：安全扫描、Detector 体系、Project Inventory、Capability Graph、
Profile 推荐、Standard Resolution、Rule Applicability、首批静态检查、
Finding/Evidence、评分、五种报告、审计基线与对比、Changed-only 均实现并有测试；
S0–S7 全量回归通过；无阻断问题。
