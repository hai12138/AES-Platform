# S2 阶段结果：ai-agent-book 镜像和来源治理

文档状态：S2 RESULT
阶段：S2 ai-agent-book 镜像和来源治理
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.1、15 节；
`MILESTONES.md` S2 节；`AGENTS.md`；`docs/adr/ADR-0001`
执行人：AES Lab 主开发 Agent（root）
基线：S1 Commit `6f0c7ac` / Tag `aes-s1-accepted`（已验收；冻结契约未修改）
日期：2026-08-02

## 1. 目标

按最终方案与 MILESTONES S2，实现最终产品的来源镜像与来源治理能力，全部直接进入最终产品：

1. Source Adapter 抽象（Git / 本地 Git Fixture / 扩展边界）；
2. 不可变 Git 快照（Commit 固定、SHA 校验、幂等、不覆盖、内容哈希、文件清单、激活指针、切换/回滚、原子写入、失败清理、中断恢复）；
3. `ai-agent-book` 来源策略（book/ 权威、翻译隔离、实验动态计数、状态文件登记、四状态分离、外部仓库只登记）；
4. License Manifest（已知识别、未知 REVIEW_REQUIRED、不打包）；
5. Source Diff（增/改/删/重命名、哈希、License、状态文件、外部引用）；
6. 来源治理状态机与结构化错误；
7. 安全边界（URL/路径/符号链接/恶意文件名/子模块/Hooks/脚本/超时/磁盘/中断/清理）；
8. 独立审查隔离机制（技术隔离 + 自动化证明）。

## 2. 完成内容

### 2.1 aes-book（Book Kernel 来源镜像）

```text
packages/aes-book/src/aes_book/
├── model/           SourceKind/SourceStatus/SnapshotStatus/ChangeKind 等枚举 +
│                    SourceDefinition/SnapshotMetadata/LicenseManifest/
│                    ExternalReference/DiffSummary/SyncResult 领域对象
├── adapters/        SourceAdapter 抽象 + GitSourceAdapter（远程/本地 Fixture）+
│                    适配器注册表
├── mirror/          MirrorManager 编排、layout（基线 7.1 布局）、scan（清单/哈希/恶意名）
├── license/         确定性 License 探测（14 类已知许可证 + REVIEW_REQUIRED）
├── policy/          ai-agent-book 来源策略（默认值面向官方仓库）
├── diff/            来源层 Diff 构建（含重命名检测）
├── storage/         9 张来源表 ORM + SourceRepository（事务化读写）
├── util/            GitRunner（隔离/超时/Hooks 禁用/refspec 修复）+ 跨平台 FileLock
├── fixtures/        本地 Git Fixture 构建器（无网络依赖）
└── errors.py        基于 aes-core 错误模型的来源错误类型
```

### 2.2 aes-core 扩展（向后兼容）

* `ErrorCategory.SOURCE` 与 16 个来源错误码（source.*/git.*/snapshot.*/sync.*/mirror.*/license.*/external.*/diff.*）；
* 对应异常类型（SourceError/GitError/SnapshotError/SyncError/MirrorError/LicenseError/DiffError）。

### 2.3 数据表与迁移（Alembic 0002）

`source_definitions`、`source_snapshots`、`source_files`、`source_sync_runs`、
`source_diffs`、`source_diff_changes`、`license_manifests`、`external_references`、
`active_snapshot_pointer`（9 张）；升级/降级/往返/幂等/迁移前备份全部测试通过。

## 3. 环境事实与网络策略

* uv 缓存目录环境问题同 S1（记录于 `docs/development/environment.md`，非产品缺陷）；
* 全部必选测试使用本地 Git Fixture，不依赖网络；
* 真实网络测试 `tests/network/test_ai_agent_book_network.py` 默认不执行
  （`-m "not network"`，本次 1 deselected）；显式启用需设置
  `AES_AI_AGENT_BOOK_URL` + `AES_AI_AGENT_BOOK_COMMIT`；固定 Commit、超时 300s；
  网络失败按 skip 处理，不解释为产品逻辑失败；不执行仓库内任何脚本。

## 4. Schema 与契约变化

* S0 冻结的 21 个公共 Schema、`registry/architecture/`、`docs/adr/`、`docs/architecture/`、
  `MILESTONES.md`、`AGENTS.md` 自 `c09cd35` 起零改动（`git diff c09cd35..HEAD` 机器核对）；
* 新增错误码/错误类别为向后兼容扩展；
* `STORAGE_SCHEMA_VERSION` 保持 1：0002 为纯增量迁移（仅新增表），Alembic revision head
  升为 `0002`；兼容门槛语义不变（S1 契约测试保持绿色）；
* S1 迁移集成测试中的 head 断言由 `0001` 适配为 `0002`（迁移链演进的必要更新，非契约退化）。

## 5. 独立审查隔离机制（本阶段强制）

* `docs/development/review-isolation.md`：副本隔离、verify 门槛、本环境实测结论；
* `scripts/review-isolation/create_review_sandbox.py` + `verify_isolation.py`；
* `tests/security/test_review_isolation.py`（4 项自动化证明）；
* 审查期间子 Agent 越权写入事件：已逐项审计保留并记录于 `S2-REVIEW.md` §0；
  最终复核使用修复后新基线副本，`verify_isolation.py` → [OK]。

## 6. 测试命令与结果（最终状态）

所有命令使用 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`；无网络依赖（除显式网络用例）。

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `uv sync` | 0 | 33 packages resolved（含 aes-book 入栈） |
| `uv run pytest tests/unit` | 0 | 106 passed |
| `uv run pytest tests/integration` | 0 | 44 passed |
| `uv run pytest tests/contract` | 0 | 57 passed（S0 38 + S1 6 + S2 13） |
| `uv run pytest tests/security` | 0 | 19 passed，4 skipped |
| `uv run pytest tests/cross-platform` | 0 | 9 passed |
| `uv run pytest tests/acceptance` | 0 | 3 passed |
| `uv run pytest tests/network` | 0 | 1 deselected（默认不执行） |
| `uv run pytest`（全量） | 0 | 238 passed，4 skipped，1 deselected |
| `uv run aes-dev validate-schemas` | 0 | [OK] |
| `uv run aes-dev validate-doc-links` | 0 | [OK] |
| `uv run aes-dev validate-architecture` | 0 | [OK] |
| `uv run aes-dev validate-milestones` | 0 | [OK] |
| `uv run aes-dev validate-traceability-model` | 0 | [OK] |

### skipped 原因（4 项）

1. S1 符号链接逃逸用例 ×2：Windows 无管理员/开发者模式权限（WinError 1314）；
2. S2 符号链接逃逸用例：同上；
3. S2 符号链接能力前置检查：Windows 无符号链接权限（明确报告原因）。

补跑命令（Linux CI 或具备权限的 Windows）：

```powershell
uv run pytest tests/security -k symlink -v
```

## 7. 性能指标

* 全测试套件：238 passed in ~46s（含本地 git 夹具同步与并发用例）；
* 单次 fixture 同步：约 1–3s（本地路径）；
* 5 个 `aes-dev` 校验器：各约 0.5–1s。

## 8. 安全检查

* Git URL/本地路径白名单校验，拒绝控制字符与 shell 元字符；
* 目录穿越、符号链接逃逸（tarfile `filter='data'` + 根内解析）拒绝；
* Windows 保留名（含 `CON.txt` 等 basename 变体）拒绝；
* 子模块不自动初始化、Hooks 不执行（core.hooksPath 空目录 + 归档导出）、仓库脚本不执行
  （测试断言无副作用）；
* 同步超时（GIT_TIMEOUT）、磁盘不足检测、失败清理 staging、失败不留半成品快照；
* 外部仓库只登记不克隆；未确认许可证不打包；
* 产品代码无本机路径/用户名硬编码（机器扫描通过）。

## 9. 跨平台检查

* Git URL 本地绝对路径归一化为正斜杠（Windows/POSIX 一致）；
* 快照内容哈希与清单哈希顺序无关、分隔符无关；
* FileLock（msvcrt/fcntl）跨平台可用；
* Windows 扩展路径前缀归一化（`\\?\`/UNC）修复路径安全误判；
* Windows 符号链接用例 skip 并记录原因；Linux/macOS 语义由 cross-platform 用例覆盖。

## 10. 已知风险与技术债

* 无阻断性技术债；
* `chapter_count`（S3 真实章节解析前为占位统计）与 `EXPERIMENT_STATUS.md`（S5 前为注册级解析）
  按阶段边界记录于 S2-REVIEW WARNING；
* 继承 S1 风险：session 自动提交语义、PluginContext 类型标注、Python 3.13 datetime 兼容（S13 前验证）。

## 11. 与最终架构偏差

无偏差。Source Adapter、不可变快照、License Manifest、Source Diff、来源治理状态、
安全边界均按最终架构实现；未提前实现 S3+ 业务能力；冻结公共契约零改动。

## 12. 下一阶段前置条件

* S2 全部验收命令退出码 0；
* 独立只读审查（技术隔离）无阻断问题（S2-REVIEW.md）；
* 用户明确同意进入 S3。
