# S2 阶段实施计划：ai-agent-book 镜像和来源治理

文档状态：IMPLEMENTATION PLAN（S2）
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.1、15 节；
`docs/architecture/` 全部设计文档；`MILESTONES.md` S2 节；`AGENTS.md`；
`docs/adr/ADR-0001`（已接受 ADR）
执行人：AES Lab 主开发 Agent（root）
基线：S1 Commit `6f0c7ac` / Tag `aes-s1-accepted`（已验收；冻结公共契约未修改）

## 1. 阶段目标

S2 实现最终产品的来源镜像与来源治理能力（Book Kernel 的镜像部分），全部直接进入最终产品：

1. Source Adapter 抽象（Git / 本地 Git Fixture / 后续本地目录、文档、网页来源扩展边界）；
2. 不可变 Git 快照（Commit 固定、SHA 校验、幂等同步、新 Commit 新快照、禁止覆盖、内容哈希、文件清单、状态、激活指针、切换、回滚、原子写入与失败清理）；
3. `ai-agent-book` 来源策略（`book/` 中文权威正文、翻译隔离、实验数量动态发现、`EXPERIMENT_STATUS.md` 单独登记、状态字段分离、外部仓库只登记不自动克隆）；
4. License Manifest（来源与外部引用，未知许可证一律 `REVIEW_REQUIRED`，不猜测、不打包）；
5. Source Diff 与影响基础数据（来源层 Diff，输出模型可被 S3+ 消费）；
6. 来源治理状态机（DISCOVERED / CONFIGURED / SYNCING / READY / FAILED / REVIEW_REQUIRED / SUPERSEDED / ARCHIVED，失败保存结构化错误）；
7. 安全边界（URL/路径校验、目录穿越、符号链接逃逸、恶意文件名、子模块不自动初始化、Hooks 不执行、不执行仓库脚本/不装依赖/不跑实验、超时、网络失败、磁盘不足、中断恢复、临时目录清理）；
8. 独立审查隔离机制（技术手段保证只读，禁止仅靠提示词声明只读）。

## 2. 范围边界

* 只执行 S2；不实现 S3 的 Markdown AST Book Compiler、S4 知识原子、S5 实验执行器及后续检索/规则能力；
* 允许解析同步治理所必需的仓库级元数据、目录与状态文件（文件清单、状态文件登记、实验目录计数、外部仓库 URL 登记），不提前建立后续阶段的内容模型；
* 不修改任何已冻结的 21 个公共 Schema；如确需修改，按 ADR 流程；
* 新增错误码、配置键为向后兼容扩展（新增枚举成员/可选键，不改变既有值），不属于冻结 Schema 变更；
* 外部仓库默认只登记、不自动克隆；未确认许可证不进入发行包。

## 3. 基线核验与环境事实

### 3.1 基线核验（S2 开始前，已执行）

| 核对项 | 结果 |
| --- | --- |
| `git rev-parse HEAD` | `6f0c7ac036aceeeee491c00ba867cafd6e749880` |
| `git rev-parse 'aes-s1-accepted^{commit}'` | 与 HEAD 一致 |
| `git status --porcelain` | 空（工作区干净） |
| S0/S1 报告、Schema、ADR、迁移、测试可读 | 通过 |

### 3.2 环境事实（记录，不作为产品缺陷）

* 本机默认 uv 缓存目录（`C:\Users\董志海\AppData\Local\uv\cache`）存在权限限制（os error 183）；
* 所有 uv 命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；
* 该问题记录于 `docs/development/environment.md`，产品代码严禁硬编码本机临时路径/用户名；
* S2 测试全部使用本地 Git Fixture（`tests/fixtures` 构建器 + tmp 目录），真实网络测试默认不执行；
* Windows 符号链接用例在无开发者模式/管理员权限时跳过（与 S1 相同），S2 补充前置检查与补跑命令。

## 4. 需求追踪矩阵（需求 → 模块 → Schema → 数据表 → 迁移 → 测试 → 验收项）

| # | 需求（MILESTONES S2 / 基线 7.1 / 用户约束） | 模块 | Schema/数据表 | 测试 | 验收项 |
| --- | --- | --- | --- | --- | --- |
| R1 | Git Source Adapter 与本地 Git Fixture | aes-book.adapters | source_definitions | unit/test_git_url_validation、integration/test_git_fixture_sync | 固定 Fixture 同步成功 |
| R2 | Commit 固定与 SHA 校验 | aes-book.mirror | source_snapshots | integration/test_git_fixture_sync | 非法/不存在 SHA 被拒绝 |
| R3 | 不可变快照：幂等、不覆盖、新 Commit 新快照 | aes-book.mirror | source_snapshots、source_files | integration/test_git_fixture_sync、security | 重复同步幂等；旧快照不被覆盖 |
| R4 | 内容哈希与文件清单 | aes-book.mirror | source_files、snapshot.content_hash | integration、contract/test_s2_contracts | 快照哈希可复算 |
| R5 | 激活指针、切换、回滚 | aes-book.mirror | active_snapshot_pointer、current.json | integration/test_git_fixture_sync、acceptance | 指针原子切换、可回滚 |
| R6 | License Manifest 与 REVIEW_REQUIRED | aes-book.license | license_manifests | unit/test_license_detector、security | 未知许可证不打包 |
| R7 | Source Diff（增/改/删/重命名/哈希/License/状态文件/外部引用） | aes-book.diff | source_diffs、source_diff_changes | unit/test_source_diff、integration | Diff 可解释、可被后续阶段消费 |
| R8 | ai-agent-book 来源策略（book/ 权威、翻译隔离、实验动态计数、状态文件登记、状态字段分离） | aes-book.policy | source_snapshots.meta/status_file_* | unit/test_book_policy、acceptance | 实验数量动态发现（不硬编码 95） |
| R9 | 外部仓库登记（不克隆、单独 Commit+License 记录） | aes-book.policy、aes-book.license | external_references | unit/test_book_policy、integration | 外部仓库只登记，未知许可证 REVIEW_REQUIRED |
| R10 | 来源状态机与失败结构化错误 | aes-book.model | source_definitions.status、source_sync_runs.error | unit、integration | 失败不留半成品快照 |
| R11 | 安全边界（URL/路径/符号链接/恶意文件名/子模块/Hooks/超时/中断/清理） | aes-book.adapters、aes-book.mirror | — | security/test_source_security、security/test_path_security | 全部安全用例通过 |
| R12 | 数据迁移 0002（升级/降级/往返/迁移前备份） | aes-storage.migrations | 全部 S2 表 | integration/test_source_migrations | 迁移可执行、可回滚 |
| R13 | 独立审查隔离机制 | scripts/review-isolation | — | security/test_review_isolation | 审查环境无法修改主工作区 |
| R14 | S0/S1 契约无退化 | 全仓库 | 21 个公共 Schema | tests/contract 全量 + 5 个 validate-* | 退出码 0 |
| R15 | 可选真实网络集成测试（默认不执行） | aes-book.mirror | — | network/test_ai_agent_book_network（-m network） | 显式启用、固定 Commit、超时、网络失败≠产品失败 |

## 5. 来源生命周期与快照状态机

### 5.1 来源生命周期

```text
DISCOVERED ──configure──▶ CONFIGURED ──sync──▶ SYNCING ──成功──▶ READY
     │                        │                  │  └─▶ 许可证未知 ─▶ REVIEW_REQUIRED
     │                        │                  └─ 失败 ─▶ FAILED（结构化错误，无半成品快照）
     ▼                        ▼
  ARCHIVED                SUPERSEDED（新快照激活后旧快照进入 SUPERSEDED）
```

### 5.2 快照状态机

```text
（暂存构建中，不落库）──校验通过──▶ READY ──新快照激活──▶ SUPERSEDED ──归档──▶ ARCHIVED
         │
         └─ 失败/中断 ─▶ 清理暂存目录，不产生快照记录；sync_run 记录 FAILED + 错误 JSON
```

* 快照目录以 `<commit-sha>` 为键，一旦 READY 不可覆盖、不可原地修改；
* 相同 Commit 重复同步返回既有快照（幂等）；Commit 变化创建新快照；
* `verify(snapshot)` 可复算目录哈希与 DB 清单，篡改/损坏会被发现并拒绝使用。

## 6. 同步失败与回滚流程

```text
sync 开始 ─▶ 写入 sync_run(RUNNING)
  ├─ 校验定义/URL 失败 ─▶ sync_run(FAILED, error_json)；无文件副作用
  ├─ 镜像 fetch 失败/超时 ─▶ sync_run(FAILED)；镜像保留（fetch 幂等）
  ├─ 归档导出失败 ─▶ 清理 staging；sync_run(FAILED)
  ├─ 文件校验失败（穿越/符号链接/恶意名/磁盘不足） ─▶ 清理 staging；sync_run(FAILED)
  ├─ DB 写入失败 ─▶ 事务回滚；清理 staging；sync_run(FAILED)
  └─ 成功 ─▶ 原子移动 staging→snapshots/<sha>；写快照行+文件行+许可证+外部引用；
             写 current.json（如自动激活）；写 sync_run(SUCCEEDED)
```

回滚：`activate` 记录 `previous_snapshot_id`；`rollback` 将激活指针切回上一快照；指针写入为
DB 事务 + `current.json` 原子替换，启动时以 DB 为准做 `current.json` 校正。

## 7. License 判断流程

```text
扫描快照树（LICENSE / LICENSE.md / LICENSE.txt / COPYING / COPYING.md / NOTICE 等）
  ├─ 找到已知 SPDX 标识文件（签名匹配） ─▶ license_id=已知, confidence=1.0, 无需审核
  ├─ 找到许可证文件但无法识别 ─▶ REVIEW_REQUIRED, confidence=0.0, 禁止打包
  ├─ 未找到任何许可证文件 ─▶ REVIEW_REQUIRED, confidence=0.0, 禁止打包
  └─ 配置声明 license_id 但找不到文件 ─▶ REVIEW_REQUIRED（声明不可验证，不猜测）
外部引用（未克隆） ─▶ REVIEW_REQUIRED（commit/license 未知时如实置空，不推导主仓库许可证）
```

任何 `requires_review=True` 的来源或外部引用：`allow_local_clone`、`allow_redistribution`、
`allow_packaging` 默认 False，需人工审核后显式批准。

## 8. ai-agent-book 来源策略（S2 默认值）

* 来源 ID：`ai-agent-book`；类型：`git`；
* 权威正文：`book/`，`canonical_language=zh-CN`；
* 翻译内容（`translations/`、`book/<非 zh-CN 语言目录>`）默认不进入主知识来源，标记 `is_translation`；
* 实验数量：动态统计 `experiments/` 下目录，禁止硬编码 95；
* `docs/EXPERIMENT_STATUS.md`（或仓库实际位置）单独登记：路径 + 内容哈希 + 解析出的状态条目；
* 状态字段分离："代码目录存在""依赖可安装""实验可运行""实验通过" 为不同字段，登记不合并、不推导；
* 外部实验仓库：默认只登记（REGISTERED），不自动克隆；单独记录 URL、来源状态文件、可见 Commit、License（未知即 REVIEW_REQUIRED）；
* 未确认许可证的外部内容不得进入发行包；主仓库许可证不能自动推导为外部仓库许可证；
* 系统运行时不得直接依赖远程 `main`：所有快照固定 Commit。

## 9. 数据表与迁移设计（Alembic 0002_source_mirror）

| 表 | 说明 |
| --- | --- |
| `source_definitions` | 来源定义（kind/URL/分支/Commit/规范路径/状态/结构化错误） |
| `source_snapshots` | 不可变快照（Commit、内容哈希、清单哈希、计数、状态、状态文件、meta） |
| `source_files` | 快照文件清单（路径、类型、大小、sha256、canonical/translation 标记） |
| `source_sync_runs` | 每次同步/验证运行记录（状态、起止、from/to commit、结构化错误） |
| `source_diffs` | 来源层 Diff（摘要、license/status/external 变化标记） |
| `source_diff_changes` | Diff 明细（ADDED/MODIFIED/DELETED/RENAMED、前后路径与哈希） |
| `license_manifests` | 来源与外部引用许可证（探测方式、置信度、允许克隆/再分发/打包、审核状态） |
| `external_references` | 外部仓库登记（URL、引用位置、Commit、许可证、状态） |
| `active_snapshot_pointer` | 激活指针（source_id PK、snapshot_id、previous、version 乐观锁） |

迁移策略：`0002` 位于 aes-storage 中央迁移链（与 `0001` 同链）；升级/降级/往返均有测试；
迁移前自动备份（S1 BackupManager）；失败回滚。业务字段不复用、不提前塞入后续阶段数据。

## 10. 独立审查隔离方案（本阶段强制）

* 机制文档：`docs/development/review-isolation.md`；
* 工具：`scripts/review-isolation/create_review_sandbox.py`（在临时目录创建工作区只读副本，
  生成 `main_workspace_baseline.json` 哈希基线）、`scripts/review-isolation/verify_isolation.py`
  （复算主工作区清单并与基线比对，任何差异 → 失败）；
* 审查 Agent 只能在隔离副本内读取，审查结论输出到标准输出/返回消息，禁止写主工作区；
* 审查结束由主 Agent 复算隔离校验 + `git status` 核对，通过后才将审查结果写入正式报告；
* `S2-REVIEW.md` 由主 Agent 在隔离校验通过后写入，并记录审查方式与隔离证据；
* 自动化证明：`tests/security/test_review_isolation.py`（沙箱内写文件不影响主工作区；
  只读副本写保护在平台允许时强制失败）。
* 本环境实测：子 Agent 无法被移除写工具，S2 中曾发生越权写入；故采用
  "只读副本 + 主流程审查" 兜底方式，审查只从隔离副本读取，结束强制运行
  `verify_isolation.py`，任何主工作区差异视为隔离失败并逐项审计；
  详见 `docs/development/review-isolation.md` 与 `S2-REVIEW.md`。

## 11. 网络与测试策略

* 全部必选测试使用本地 Git Fixture（`tests/fixtures/git_repo.py` 构建器），不依赖网络；
* 覆盖：初始同步、重复同步、新 Commit、增/改/删/重命名、License 变化、外部引用、无 License、
  损坏仓库、中断同步、非法路径、符号链接逃逸、回滚、并发同步、幂等；
* 可选真实网络测试：`tests/network/test_ai_agent_book_network.py`，`@pytest.mark.network`，
  默认不执行（`-m "not network"`）；URL/Commit 由环境变量提供；固定 Commit；超时；网络失败按
  SKIP/环境错误处理，不解释为产品逻辑失败；不执行仓库内任何脚本。

## 12. Windows 符号链接跳过测试处理

* S1 两个符号链接用例保留，继续在无权限 Windows 上 skip；
* 新增前置检查：检测 Windows 开发者模式/符号链接权限（`os.symlink` 探测），不可用时明确 skip 并记录原因；
* 提供补跑命令（Linux CI 或具备权限的 Windows）：`uv run pytest tests/security -k symlink -v`；
* 不得删除、弱化或伪造测试；`S2-RESULT.md` 报告实际执行与补跑状态。

## 13. 验收命令（S2 全部通过后执行）

```bash
uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/acceptance
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

全部退出码 0；独立只读审查无阻断；`S2-RESULT.md` 记录每条命令的退出码、passed/failed/skipped、
skip 原因、环境变量、是否依赖网络。

## 14. 完成定义

1. 固定 Fixture 仓库同步成功；2. 重复同步幂等；3. Commit 变更产生新快照且不覆盖旧快照；
4. 未知许可证不打包；5. 实验数量动态发现；6. 全部测试通过；7. 独立只读审查无阻断；
8. 验收命令退出码 0；9. Commit + Tag `aes-s2-accepted`；10. 工作区干净。

然后停止并询问用户是否进入 S3。
