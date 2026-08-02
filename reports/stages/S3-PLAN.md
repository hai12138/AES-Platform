# S3 阶段实施计划：Book Compiler

文档状态：IMPLEMENTATION PLAN（S3）
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 5、7.2、15 节；
`docs/architecture/`（BOOK-KERNEL-DESIGN、DOMAIN-MODEL、STORAGE-MODEL、SECURITY-MODEL）；
`MILESTONES.md` S3 节；`AGENTS.md`；`docs/adr/ADR-0001`
执行人：AES Lab 主开发 Agent（root）
基线：S2 Commit `fe87a93` / Tag `aes-s2-accepted`（已验收；冻结契约扩展需 ADR）

## 1. 阶段目标

将 S2 不可变 `ai-agent-book` 快照确定性编译为可追溯、可增量更新的结构化 Source Block：

1. 正式 Markdown AST 编译流水线（AST 为主解析器，禁止正则粗切分）；
2. Source File 分类（可追溯、非仅扩展名）；
3. 21 类 Source Block（冻结 14 类 + 扩展 7 类，见 ADR-0002）；
4. 双 ID：`snapshot_block_id`（冻结 `AAB:<commit>:<file>:<heading-hash>:<ordinal>`）
   与 `logical_block_id`（跨快照对齐，ADR-0002 新增）；
5. Source Location 结构化映射（行/列/AST 路径/标题路径/前后兄弟/父节点/双哈希）；
6. 标题层级、代码块、表格、图片与资源引用、链接与外部仓库、实验结构识别；
7. 编译状态机、原子持久化、失败回滚、幂等；
8. 基于 S2 Source Diff 的增量编译（显式 `--full-rebuild` 为可选）；
9. `aes` CLI：`aes book compile/inspect/inspect-block/validate/diff/status`（冻结命令不更名）；
10. 确定性、可复现、安全限制、性能基线。

## 2. 范围边界

* 只执行 S3；不实现 S4 知识原子/模型辅助提取、S5 实验运行器、S6 规范候选、S7 检索；
* 实验识别仅输出来源层结构（块/注解），不判断成败、不创建 Experiment Run；
* 只读取 S2 已验证不可变快照；不读远程仓库、不执行代码、不安装依赖、不改原始快照；
* 图片/资源只做引用登记与存在性校验，不下载、不解析内容。

## 3. 基线核验与环境事实

| 核对项 | 结果 |
| --- | --- |
| `git rev-parse HEAD` | `fe87a9370baf906b803c0a096d15e3b93ffd91d5` |
| `git rev-parse 'aes-s2-accepted^{commit}'` | 与 HEAD 一致 |
| `git status --porcelain` | 空（工作区干净） |
| S0/S1/S2 契约测试与阶段报告可读 | 通过 |
| S2 九张来源表/快照/Adapter/License/Diff 兼容 | 通过（未改动） |

环境事实：uv 缓存目录权限限制同 S1/S2（`$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache'`）；
新增 Python 依赖（markdown-it-py、mdit-py-plugins）需一次网络解析（记录于环境文档）。

## 4. 契约变更：ADR-0002（先行提交）

冻结 `schemas/source-block.schema.yaml` 需要向后兼容扩展，按协议先提交
`docs/adr/ADR-0002-source-block-contract-extension.md`：

* `source_block_id` 语义明确为 **snapshot_block_id**（特定快照不可变实例），冻结 pattern
  `^AAB:[a-f0-9]{40}:.+:.+:[0-9]+$` 不变（40 位指 commit SHA；整个 ID 非 40 位）；
* 新增可选 `logical_block_id`（跨快照内容对齐），格式
  `AABL:<file>:<heading-hash>:<norm-hash-32>:<occurrence>`，pattern
  `^AABL:.+:.+:[a-f0-9]{32}:[0-9]+$`；
* `block_type` 枚举向后兼容扩展：保留全部冻结值，新增
  DOCUMENT/FRONT_MATTER/SECTION/LIST_ITEM/TABLE_ROW/HTML_BLOCK/EXPERIMENT_DECLARATION/
  EXPERIMENT_STEP/METRIC_DECLARATION/LICENSE_REFERENCE/UNKNOWN_BLOCK/LINK_REFERENCE/
  EXTERNAL_REPOSITORY_REFERENCE（LINK_REFERENCE 用于引用式链接，冻结 LINK 用于内联链接；
  EXTERNAL_REPOSITORY_REFERENCE 用于单仓库引用，冻结 EXTERNAL_REPOSITORY_MAP 用于附录映射）；
* 新增可选结构化定位字段 start_line/end_line/start_col/end_col/ast_path/
  raw_content_hash/normalized_content_hash；冻结 `source_location` 字符串格式保持；
* 不新增 Schema 文件（EXPECTED_SCHEMA_COUNT 保持 21）；valid 示例追加扩展字段演示；
* 数据迁移：S3 新增 8 张表（0003）；S2 表不动；回滚/回归见 ADR。

## 5. 需求追踪矩阵

| # | 需求 | 模块 | 表/接口 | 测试 | 验收项 |
| --- | --- | --- | --- | --- | --- |
| R1 | Markdown AST 解析（CommonMark + GFM 扩展） | compiler.parser | — | unit/test_parser.py | 全部语法用例通过 |
| R2 | Source File 分类（13 类） | compiler.classification | source_documents | unit/test_classification.py | 分类可追溯 |
| R3 | AST→Source Block 映射（21 类型） | compiler.blocks | source_blocks | unit/test_blocks.py | 结构不扁平化 |
| R4 | 稳定 ID（snapshot/logical） | compiler.ids | source_blocks、block_identity_mappings | unit/test_ids.py、contract | 重复编译一致 |
| R5 | Source Location | compiler.locations | source_blocks | unit/test_locations.py | 行/列/AST 路径齐全 |
| R6 | 标题层级/文档层级 | compiler.blocks | source_blocks、source_block_edges | unit/test_heading_structure.py | 异常不丢内容 |
| R7 | 代码块完整性 | compiler.blocks | source_blocks.meta | unit/test_code_blocks.py | 原文/语言/fence 保留 |
| R8 | 表格结构 | compiler.blocks | source_blocks.meta | unit/test_tables.py | 行列/对齐保留 |
| R9 | 图片/资源引用安全 | compiler.resources | source_resources | security/test_resource_security.py | 越界/远程/缺失处理 |
| R10 | 链接与外部仓库关联 | compiler.resources | source_resources、source_block_edges | unit/test_links.py | 与 S2 external_references 关联 |
| R11 | 实验结构识别（注解级） | compiler.experiments | source_block_annotations | unit/test_experiments.py | 不判断成败 |
| R12 | 编译状态机/原子持久化/回滚 | compiler.compiler | compile_runs、compile_diagnostics | integration/test_compile_runs.py | 无半成品 READY |
| R13 | 增量编译（基于 S2 Diff） | compiler.incremental | block_identity_mappings | integration/test_incremental.py | 未变化文件不重解析 |
| R14 | 幂等/可复现/哈希 | compiler.manifest | compile_runs.output_hash | integration/test_determinism.py | 重复编译一致 |
| R15 | Migration 0003 | aes-storage.migrations | 8 张表 | integration/test_compiler_migrations.py | 升降级/往返/备份 |
| R16 | CLI（aes book *） | aes-cli | — | tests/cli 或 acceptance | 命令可用 |
| R17 | 安全限制（超大/深嵌套/恶意输入） | compiler | diagnostics | security/test_compiler_security.py | 不崩溃、不留半成品 |
| R18 | 审查隔离固定流程 | scripts/review-isolation | verify_isolation | security/test_review_isolation.py | 审查期间主工作区零变化 |
| R19 | S0/S1/S2 契约回归 | 全仓库 | — | tests/contract + 5 个 validate-* | 退出码 0 |

## 6. Parser 选型与理由

**选型：`markdown-it-py`（CommonMark/GFM 兼容）+ `mdit-py-plugins`
（front_matter、footnote、tasklists、texmath）。**

理由：
1. 严格 CommonMark 语义（ATX/Setext、嵌套列表、引用、围栏/缩进代码、HTML 块、转义、引用式链接）；
2. GFM 表格、脚注、任务列表、数学公式经官方/主流插件支持，满足 S3 语法清单；
3. 块级 token 带行号区间（`map`），可计算精确行位置，块起始列由行扫描确定；
4. 确定性纯 Python 实现，无原生依赖，跨平台一致；
5. 拒绝"正则主解析器"：正则仅用于补充列位置/前导空白等定位细节，不承担语法解析。

扩展语法无法完整解释时：保留原文（raw_content 不变）、标记 `UNKNOWN_BLOCK` 或诊断
`REVIEW_REQUIRED`（不阻止其余文档编译）。

## 7. AST → Source Block 映射

| AST 节点 | Source Block 类型 | 说明 |
| --- | --- | --- |
| 文档根 | DOCUMENT | 每文件一个 |
| front_matter | FRONT_MATTER | 保留原文 |
| heading | HEADING | 含标题路径；level 记录于 meta |
| paragraph | PARAGRAPH | 含内联子节点扁平化但保留 markdown 原文 |
| list | LIST / LIST_ITEM | 嵌套列表保留层级；task list 标记 meta |
| table | TABLE / TABLE_ROW | 表头/对齐/单元格入 meta，原文保留 |
| fence/code_block | CODE_BLOCK | 语言、fence 类型/长度、疑似可执行、是否来自实验说明 |
| blockquote | QUOTE | 嵌套块保留 |
| image | IMAGE_REFERENCE | 资源登记 |
| link（内联/引用式） | LINK / LINK_REFERENCE | 目标登记 |
| html_block | HTML_BLOCK | 不渲染不执行 |
| footnote | FOOTNOTE | 保留原文 |
| math | FORMULA | 保留原文 |
| 实验描述/步骤/指标/外部仓库/许可证 | EXPERIMENT_DESCRIPTION（冻结）/ EXPERIMENT_DECLARATION / EXPERIMENT_STEP / METRIC_DECLARATION / EXTERNAL_REPOSITORY_REFERENCE / LICENSE_REFERENCE | 注解级识别 |
| 无法分类 | UNKNOWN_BLOCK | 不静默丢失 |

## 8. Stable ID 算法

### 8.1 snapshot_block_id（冻结）

```text
AAB:<commit40hex>:<file>:<heading-hash>:<ordinal>
```

* `<commit40hex>`：快照 commit SHA（40 位）；
* `<file>`：快照内相对路径（正斜杠）；
* `<heading-hash>`：`sha256(标题路径 join('\n'))` 前 6 位 hex（冻结示例风格）；
* `<ordinal>`：文件内块序号（0 起，稳定递增），同标题重复内容由 ordinal 区分；
* 不依赖 DB 自增/时间/随机数。

### 8.2 logical_block_id（ADR-0002 新增）

```text
AABL:<file>:<heading-hash>:<norm-hash-32>:<occurrence>
```

* `<norm-hash-32>`：`sha256(block_type + '\x00' + normalized_content)` 前 32 位 hex；
* `<occurrence>`：同（file, heading-hash, norm-hash-32）先前出现次数（0 起），区分同标题下重复内容；
* 与 snapshot_id/commit 无关 → 跨快照内容对齐；文件重命名/移动后仍可匹配（file 变化时发生
  变化，由 `block_identity_mappings` 记录 RENAMED/MOVED 匹配）。

### 8.3 关系

* snapshot_block_id：特定快照不可变实例（唯一主键）；
* logical_block_id：内容身份（跨快照稳定）；
* `block_identity_mappings` 记录 (snapshot_id, block_id, logical_block_id, previous_block_id,
  match_kind) 供增量对齐。

## 9. 增量编译策略

* 输入：S2 `source_diffs` + `source_diff_changes`（ADDED/MODIFIED/DELETED/RENAMED）；
* 新增文件 → 编译；修改文件 → 重编译；删除文件 → 无新块，identity mapping 记 REMOVED；
* 重命名 → logical_block_id 匹配，mapping 记 RENAMED；
* 未变化文件 → 复用上一 compile_run 的解析结果（拷贝 AST 产物并重建 snapshot ID，
  不重新解析、不重新读盘哈希）；
* Compiler/Parser 版本变化 → 全量重编译（版本进入 config_hash）；
* 配置变化 → 影响范围写入 compile_runs.meta；
* 显式 `--full-rebuild` 强制全量；默认增量；
* 幂等：相同 (snapshot_id, compiler_version, config_hash) 重复编译返回既有 run。

## 10. 数据表与索引（Alembic 0003）

| 表 | 关键列 | 索引/约束 |
| --- | --- | --- |
| compile_runs | id PK、source_id、snapshot_id FK、compiler_version、parser_version、config_hash、status、input_hash、output_hash、block_count、usable、incremental、based_on_run_id | UNIQUE(snapshot_id, compiler_version, config_hash)；idx(snapshot_id,status) |
| source_documents | id PK、compile_run_id FK、snapshot_id FK、file_path、file_class、sha256、line_count、block_count、status、document_order | UNIQUE(compile_run_id, file_path) |
| source_blocks | id PK(=snapshot_block_id)、compile_run_id FK、snapshot_id FK、document_id FK、logical_block_id、block_type、ordinal、heading_path JSON、parent/previous/next FK、start/end line/col、ast_path JSON、raw_content、normalized_content、raw_content_hash、content_hash、language、meta JSON | UNIQUE(compile_run_id, document_id, ordinal)；idx(logical_block_id)；idx(snapshot_id, block_type) |
| source_block_edges | id PK、compile_run_id、snapshot_id、from_block_id FK、to_block_id FK、edge_type | UNIQUE(from,to,type)；idx(to_block_id) |
| source_block_annotations | id PK、compile_run_id、block_id FK、annotation_type、value、line_no、meta | idx(block_id) |
| source_resources | id PK、compile_run_id、snapshot_id、referenced_by_block_id FK、resource_path、kind、target_type、exists、inside_snapshot、is_remote、referenced_raw、meta | idx(referenced_by_block_id) |
| compile_diagnostics | id PK、compile_run_id、document_id FK NULL、block_id FK NULL、level、code、message、line_no、meta | idx(compile_run_id) |
| block_identity_mappings | id PK、snapshot_id、block_id FK、logical_block_id、previous_snapshot_id、previous_block_id、match_kind、content_hash | UNIQUE(snapshot_id, block_id)；idx(logical_block_id) |

大字段策略：raw/normalized_content 存 TEXT（SQLite 本地单机可接受）；meta/heading_path/ast_path
存 JSON TEXT；按 compile_run_id 分区查询；idx 只建查询热点（logical_block_id、snapshot_id）。

## 11. Migration 设计（0003）

* 位于 aes-storage 中央链（revises 0002）；升级/降级/往返/幂等/迁移前自动备份；
* 失败回滚；外键完整性；不将 Knowledge Atom 字段塞入 Source Block 表；
* compile_runs → source_documents → source_blocks → edges/annotations/resources/diagnostics/
  identity_mappings 依赖顺序建表。

## 12. 编译状态机

```text
PENDING ─▶ COMPILING ─▶ COMPILED（usable=true）
                 ├─▶ PARTIAL（部分文件失败；usable=false，诊断完整）
                 ├─▶ REVIEW_REQUIRED（存在未解释扩展语法；usable=false）
                 └─▶ FAILED（异常/中断；无半成品，行级回滚）
COMPILED ─▶ SUPERSEDED（同快照更新编译或快照被新快照取代）
```

失败回滚：编译期数据先写 staging 内存对象，全部成功后单事务插入；
任何文件失败 → 该文件标记 FAILED，事务性提交其余（PARTIAL），或整体失败（FAILED）；
中断 → 无 commit，DB 无残留；临时文件由 `finally` 清理。

## 13. 安全限制（S3）

* 单文件字节上限（默认 10 MB，可配置）；超限 → 诊断 + 跳过（不截断不静默）；
* 块数/深度上限（100000 块、64 层嵌套）→ 超限诊断；
* 无效 UTF-8 / 二进制伪装（NUL/非文本占比）→ 诊断 + 跳过；
* UTF-8 BOM：开头剥离并记录；Unicode 策略：normalized_content 固定 NFC；
* 换行：CRLF/CR → LF 归一化仅用于 normalized/hash，raw 保留原文；
* 资源路径：`resolve_within_root` 防穿越/符号链接逃逸；远程资源不下载；
* HTML/JS/代码：不渲染、不执行；压缩类资源不自动展开；
* 解析资源限制：字节/块数/深度预算 + 每文件异常捕获（平台无关，不用 signal）；
* DB 写入失败 → 整体回滚；临时文件清理；部分失败状态一致性（见状态机）。

## 14. 性能预算（记录基线，不牺牲结构完整性）

* 目标：100 个 markdown 文件（~2 MB）全量编译 < 30s；增量（10 个文件变化）< 5s；
* 记录：文件数、输入字节、Block 数、全量/增量耗时、峰值内存、DB 大小、单文件最大耗时。

## 15. 审查隔离固定流程（S3 起强制）

1. 主 Agent 完成实现与首次验收；
2. **先提交**待审查 Commit；
3. 用 `scripts/review-isolation/create_review_sandbox.py --commit <sha>` 从该 Commit 创建
   临时只读副本（git archive 内容 + 主工作区基线），副本不挂载主工作区；
4. 审查 Agent 仅在副本内运行（任务书位于副本内，任务消息不给出主工作区路径）；
5. 审查结论输出到标准输出/副本外临时结果文件；
6. 主 Agent 读取结论后，才在主工作区修复；
7. 修复 → 重新提交 → 对新 Commit 建新副本复审；
8. 每次复审前后运行 `verify_isolation.py`，证明主工作区零变化；
9. 若审查 Agent 再次越权写主工作区：**不审计保留**，立即中断、恢复被改文件、
   审查作废，改用主流程只读副本审查（用户规定兜底方式）。

## 16. 测试与验收命令

```bash
uv sync
uv run pytest tests/unit
uv run pytest tests/integration
uv run pytest tests/contract
uv run pytest tests/security
uv run pytest tests/cross-platform
uv run pytest tests/acceptance
uv run pytest tests/cli
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```

全部退出码 0；结果记录：命令、退出码、passed/failed/skipped/deselected、skip 原因、
是否网络、Parser/Compiler 版本、Fixture/快照 Commit、性能数据。

## 17. 完成定义

1. 同一 Commit 重复编译一致；2. 标题移动产生可解释 Diff；3. 代码块不被破坏；
4. 所有 Block 可追溯至文件和位置；5. 增量编译可用；6. 全部测试通过；
7. 独立审查（固定只读流程）无阻断；8. 验收命令退出码 0；9. Commit + Tag `aes-s3-accepted`；
10. 工作区干净。然后停止并询问是否进入 S4。
