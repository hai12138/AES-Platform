# S8 阶段计划：Project Inspector 和静态 Validator

文档状态：S8 PLAN
阶段：S8 Project Inspector 和静态 Validator
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md`（FROZEN BASELINE）第 7.3、8、9、15 节；
`MILESTONES.md` S8 节；`AGENTS.md`；`docs/adr/ADR-0001..0005`；S7-RESULT/S7-REVIEW
基线：S7 Commit `cca3bc5` / Tag `aes-s7-accepted`（已验收；本阶段不修改已冻结契约）
日期：2026-08-02

## 1. 阶段目标

在不执行、不导入、不安装目标项目代码的前提下，安全识别 Agent 项目的技术栈、
架构与能力，依据版本化 Profile 和 Standard Snapshot 解析适用规则，并通过
确定性静态检查生成带文件、行号、证据和修复建议的审查报告。

```text
Project Path → Security Boundary → File Inventory → Detector Pipeline
→ Project Inventory → Capability Graph → Profile Recommendation
→ Standard Resolution → Rule Applicability → Static Validator Selection
→ Evidence Collection → Finding Classification → Score and Compliance
→ Audit Report
```

保持：识别技术 ≠ 正确使用；关键字 ≠ 能力实现；找不到证据 ≠ 不存在；
模型推测 ≠ 静态验证事实；语义建议 ≠ 确定性违规。未实现 S9 Runtime
Evaluation、S10 Skill Compiler、S11 MCP/Adapter、自动修复或 Worktree 改造。

## 2. 权威基线核验（已完成）

| 检查项 | 结果 |
| --- | --- |
| HEAD == `cca3bc5` | [OK] |
| `aes-s7-accepted` == `cca3bc5` | [OK] |
| 工作区干净 | [OK] |
| S0–S7 契约/迁移/验收可读且通过（contract+acceptance 全绿） | [OK] |
| 冻结文件（schemas/MILESTONES/AGENTS/架构注册表）未修改 | [OK] |

## 3. 需求—模块—数据表—测试—验收追踪矩阵

| 需求 | 模块（aes-inspector / aes-validator） | 数据表 | 测试 | 验收 |
| --- | --- | --- | --- | --- |
| 安全项目扫描 | inspector.scan | project_scans/_files/_file_fingerprints | unit+security | 执行=0/逃逸=0 |
| Detector 插件体系 | inspector.detectors | detector_registry/detections | unit+integration | 16 类接口 |
| 语言/生态识别 | inspector.detectors | detections | integration | Python/JS/通用 |
| Project Inventory | inspector.inventory | project_inventories | unit+integration | 版本化可比较 |
| Capability Graph | inspector.capability | project_capabilities/_edges | unit+integration | 静态证据 |
| Profile 推荐 | inspector.profiles | profile_recommendations/_selections | unit+integration | 可解释可覆盖 |
| Standard Resolution | validator.resolution | project_lock_snapshots | integration | 优先级正确 |
| Rule Applicability | validator.applicability | audit_rule_applicability | unit+integration | 不适用≠PASS |
| Static Validator | validator.validators | validator_registry/_runs | unit+integration | 声明支持规则 |
| Evidence Collector | validator.evidence | finding_evidence | unit+security | 脱敏/复验 |
| Finding/评分 | validator.findings, scoring | findings/audit_scores | unit+integration | NOT_CHECKED≠PASS |
| 基线/对比 | validator.audit | audit_comparisons | integration | 标准变化标记 |
| 报告（5 格式） | validator.reports | audit_reports | integration+security | SARIF/HTML 安全 |
| 项目配置 | validator.project_config | projects/_instances | unit | 不静默覆盖 |
| CLI | aes-cli | — | cli | 冻结命令不更名 |
| Migration 0008 | aes-storage | 24 张表 | integration | 升级/降级/往返 |
| 性能基线 | 全部 | — | integration | 记录 |

## 4. 架构决策（不修改冻结契约）

1. **模块归属**：扫描/Detector/Inventory/Capability/Profile 推荐放入 `aes-inspector`
   （依赖 aes-core/aes-storage/aes-standards，符合冻结清单）；Validator/Applicability/
   Finding/评分/报告放入 `aes-validator`（依赖 aes-core/aes-storage/aes-inspector/
   aes-standards/aes-evaluation/aes-evidence，符合冻结清单）；跨模块组合在 CLI 层。
2. **Detector 只识别**：Detector 输出 Detection（能力证据），不直接产生违规
   Finding；Finding 只能由 Static Validator 依据证据生成。
3. **Validator 只处理声明支持的规则**：validator_id 显式声明 supported_rule_ids/
   capabilities/languages；缺失 Validator → NOT_CHECKED；缺失证据 → NOT_CHECKED
   或 REVIEW_REQUIRED（按规则 Verification Spec）；确定性 Validator 不调用模型。
4. **规则解析以 S6 冻结 Verification Spec 为准**：Composite 子检查按 spec 逻辑组合；
   SEMANTIC 默认 REVIEW_REQUIRED；MANUAL 未完成 → REVIEW_REQUIRED。
5. **S7 检索边界**：报告可通过 CLI 层可选注入的 `RetrievalExplainer` 补充规则
   说明/来源/修复建议（非权威）；违规判定只由 Validator 证据决定；检索失败不改
   变确定性 Finding；候选知识不进入整改依据。
6. **标准解析优先级**：项目 `.aes/aes.lock` → `.aes/project.yaml` → 用户指定 →
   当前激活 Release；无 Release 时停止规则审查并明确报错。
7. **ID 生成**：project_id = `PRJ-<sha256(逻辑标识)>`；instance_id 含扫描时间；
   audit_id/finding_id 稳定哈希；不使用绝对路径作为公开 ID。
8. **审查冻结窗口**：提交待审查 Commit 后记录主工作区树哈希与 Git 状态，进入冻结
   窗口；窗口内禁止任何主工作区写入（含 REVIEW 文档、缓存、格式化、git 操作、
   子 Agent）；副本审查 + verify_isolation 通过后才写正式 REVIEW 文档。

## 5. 安全扫描模型

目标项目一律不可信。规则：不执行脚本/不 Import 包/不加载插件/不运行构建与 Git
Hooks/不初始化子模块/不解析模板表达式/不跟随越界符号链接/不读 `.env` 秘密值/
不访问主目录其他路径/无网络/不解压未知归档/不渲染 HTML/JS/Notebook。
限制：根目录规范化、路径穿越与符号链接逃逸防护（Windows Junction 覆盖）、
Windows 保留名、大小写不敏感文件系统、超大文件/最大文件数/最大深度/单文件超时、
二进制识别、无效 UTF-8、`.gitignore` + AES 排除、可配置忽略目录、中断恢复与
部分扫描状态。敏感文件只记录存在性/路径类型/权限风险/哈希或脱敏元数据。

## 6. Detector 架构与支持矩阵

接口：ProjectDetector、FileDetector、LanguageDetector、FrameworkDetector、
ModelProviderDetector、PromptDetector、ToolDetector、MCPDetector、RAGDetector、
MemoryDetector、AgentTopologyDetector、EvaluationDetector、
ObservabilityDetector、DeploymentDetector、CICDDetector、SecurityControlDetector。
Detection 含 detection_id/detector_id/version/capability/status/confidence/
evidence/files/locations/reason/alternatives/diagnostics；状态含 DETECTED/
PARTIALLY_DETECTED/NOT_DETECTED/UNKNOWN/CONFLICTING/REVIEW_REQUIRED。

支持矩阵（S8 首批，最终可扩展）：

| 生态 | 识别对象 | 解析方式（不执行/不 Import） |
| --- | --- | --- |
| Python | pyproject.toml/uv.lock/poetry.lock/requirements/setup.py|cfg/包结构/pytest/Ruff/mypy/FastAPI/Pydantic/SQLAlchemy/Alembic/LangChain/LangGraph/AutoGen/CrewAI/LlamaIndex/OpenAI/Anthropic/Ollama/MCP SDK | AST/TOML/YAML/JSON/锁文件/静态调用模式 |
| JS/TS | package.json/锁文件/tsconfig/Jest/Vitest/ESLint/Next.js/Node/AI SDK/LangChain.js/OpenAI/Anthropic/MCP SDK | JSON/AST 样式静态解析 |
| 通用 | Dockerfile/Compose/K8s/GH Actions/GitLab CI/Jenkins/Makefile/.env.example/README/AGENTS.md/CLAUDE.md/MCP 配置/Prompt 文件/YAML-JSON Agent 配置/测试目录/Eval Dataset/日志 Trace | 结构解析 + 安全子串（非单一关键词） |
| Java/Go 等 | 基础识别（构建文件/源码目录/测试框架） | 通用扩展接口 |

## 7. Project Inventory 与 Capability Graph

Inventory（版本化扫描产物）：project_id/root_ref/scan_id/scan_version/scanned_at/
languages/package_managers/frameworks/model_providers/agent_frameworks/
agent_entrypoints/prompts/tools/mcp_servers/mcp_clients/rag_components/
memory_components/vector_stores/databases/state_management/agent_topology/
evaluation_assets/tests/observability/security_controls/deployment/ci_cd/
documentation/configurations/sensitive_file_indicators/capabilities/unknowns/
conflicts/content_fingerprint。路径为项目内相对安全引用；不同扫描不覆盖；
Project ID 不用绝对路径生成；不保存秘密内容。

Capability Graph 节点：PROJECT/LANGUAGE/FRAMEWORK/AGENT/PROMPT/
MODEL_PROVIDER/TOOL/MCP_SERVER/MCP_CLIENT/RAG_PIPELINE/MEMORY/VECTOR_STORE/
DATABASE/STATE_STORE/EVALUATION_SUITE/OBSERVABILITY_BACKEND/DEPLOYMENT_TARGET/
CI_PIPELINE/SECURITY_CONTROL；边：USES/DECLARES/CALLS/EXPOSES/READS_FROM/
WRITES_TO/RETRIEVES_FROM/STORES_IN/EVALUATED_BY/OBSERVED_BY/DEPLOYED_AS/
PROTECTED_BY/DEPENDS_ON；边必须有静态证据；与 S4–S6 Evidence Graph 逻辑分离。

## 8. Profile 推荐与 Standard Resolution

推荐基于 Inventory 证据（不是依赖包名猜测）：base-agent 默认；RAG 需要调用+
配置证据；工具写操作 → high-risk-agent；多 Agent 类 ≠ multi-agent；
推荐含 REQUIRED/RECOMMENDED/POSSIBLE/NOT_APPLICABLE/REVIEW_REQUIRED；
用户可显式覆盖（写入 project.yaml），覆盖进入报告；不自动创建豁免。

Standard Resolution 优先级：aes.lock → project.yaml → 用户指定 → 当前激活
Release；每次 Audit 记录实际使用版本；历史 Audit 不受全局升级影响；
过期豁免不生效；参数解析为最终值；报告含标准指纹（content_hash）。

## 9. Validator 与首批静态检查

接口：StaticValidator/RuleApplicabilityResolver/EvidenceCollector/
FindingClassifier/RemediationProvider/ScoringPolicy；Validator 声明
validator_id/version/supported_rule_ids/supported_capabilities/languages/
frameworks/required_inventory/verification_types/confidence_model。

首批检查（对应 S6 首批规则 + 场景）：

* 项目基础：说明/依赖声明/配置示例/测试入口/验收命令/版本锁定；
* Agent 循环：显式最大步数/终止条件/超时；无法确定 → REVIEW_REQUIRED；
* 工具工程：HTTP Timeout/重试上限/输入 Schema/写操作授权/`shell=True` 与拼接
  Shell/任意命令执行/幂等保护；
* RAG：来源元数据/引用返回/索引与事实分离/检索评估资产/未审核内容混入；
* 安全：明文 API Key/Secret 提交风险/`.env` 入库/路径未限制/未确认写操作/
  Prompt 拼接不可信输入/工具权限/MCP 暴露任意文件命令；
* 评估：可执行测试/Evaluation Dataset/退出码与 Gate 区分/测试证据/完成门禁。

无法可靠证明 → REVIEW_REQUIRED（不得强行判定）。

## 10. Finding / Evidence / 评分

Finding：finding_id/audit_id/rule_id/rule_version/profile_ids/validator_id/
version/status/severity/confidence/title/message/file/行列/evidence_hash/risk/
remediation/exception/related/detected_at；状态 PASS/FAIL/WARNING/
REVIEW_REQUIRED/NOT_APPLICABLE/NOT_CHECKED/ERROR/EXEMPTED。

Evidence 类型：FILE_EXISTS/FILE_MISSING/TEXT_MATCH/AST_NODE/CALL_EXPRESSION/
CONFIG_VALUE/DEPENDENCY_DECLARATION/LOCKFILE_ENTRY/PATH_RELATION/
CONTROL_FLOW_HINT/SCHEMA_DECLARATION/TEST_DECLARATION/CI_STEP/
PERMISSION_DECLARATION/COMPOSITE；excerpt 限长、敏感值脱敏、可复验、
二进制不作文本证据、AST 记录解析器与语言版本、Evidence Hash 随内容变化。

评分：MUST/ SHOULD Compliance 分开、Coverage、Review Required、Not Checked、
Validator Errors、Overall Score（版本化）；NOT_CHECKED 不计 PASS；
NOT_APPLICABLE 不进分母；EXEMPTED 单独显示；阻断 MUST FAIL → 总体 FAILED；
Validator ERROR → 可信度降级；报告同时给原始数量与百分比。

## 11. 审计基线与 Changed-only

Audit Baseline + Current Audit + Compare：新增/已解决/状态变化/规则版本/
Profile/标准/Validator 版本/Coverage/MUST/REVIEW_REQUIRED/文件证据变化；
不同 Standard Snapshot 明确标记，不直接声称质量提高；历史报告不可修改。
Changed-only：先全量扫描计算指纹，变化文件重新检测；受依赖关系影响的规则
（Applicability 输入变化）重算，不得漏检。

## 12. 报告格式

Terminal（摘要/Profile/Release/MUST 失败/高风险/REVIEW_REQUIRED/Coverage/
下一步命令）、JSON（完整结构化）、Markdown（可入库）、HTML（纯本地静态、
内容转义防注入、不加载远程资源）、SARIF（AES Rule ID、相对 URI、行列一致、
REVIEW_REQUIRED 不伪装 error）。报告生成失败不影响原始 Audit 数据。

## 13. 数据表与 Migration 0008

`projects`、`project_instances`、`project_scans`、`project_files`、
`project_file_fingerprints`、`detector_registry`、`detections`、
`project_inventories`、`project_capabilities`、`project_capability_edges`、
`profile_recommendations`、`project_profile_selections`、`audits`、
`audit_rule_applicability`、`validator_registry`、`validator_runs`、`findings`、
`finding_evidence`、`audit_scores`、`audit_reports`、`audit_comparisons`、
`project_lock_snapshots`、`project_diagnostics`（23 张）。升级/降级/往返/备份/
回滚；Audit/Finding/历史报告不可变；文件正文不无界入库（只存 Evidence 与哈希）；
不混入 S9 Runtime Result；项目删除保留历史报告。

## 14. 项目配置

`.aes/project.yaml`（project_id/显式 Profile/排除目录/扫描限制/Detector 与
Validator 配置/报告策略/本地参数覆盖）、`.aes/aes.lock`（Standard Release/
Snapshot/Profile 版本/Rule 版本/参数/Exception/Validator 版本/Retrieval Index
Snapshot）、`.aes/exceptions.yaml`。不自动创建永久豁免；不静默覆盖用户配置；
配置写入用 S1 文件事务与备份；Lock 变更给 Diff；配置无法解析时报错不猜测。

## 15. 审查冻结窗口

```text
完成实现 → 首次完整验收 → 提交待审查 Commit
→ 记录主工作区树哈希与 Git 状态 → 进入审查冻结窗口
→ 从 Commit 创建独立只读副本 → 副本内只读审查
→ verify_isolation → 退出冻结窗口 → 修复 → 新 Commit → 重复冻结/复审
```

冻结窗口内禁止修改主工作区文件、写 S8-REVIEW.md、生成缓存/JUnit/日志/临时文件、
自动格式化、git 操作、启动可访问主工作区的子 Agent。审查结论先输出到副本或
仓库外临时路径，verify_isolation 通过后才写正式 REVIEW 文档。

## 16. 测试与验收命令

```text
pytest tests/unit tests/integration tests/contract tests/security
       tests/cross-platform tests/cli tests/acceptance
pytest tests/network            # 默认 1 deselected
pytest                          # 全量
aes-dev validate-schemas / validate-doc-links / validate-architecture
       / validate-milestones / validate-traceability-model
```

质量门禁：Fixture 项目代码执行次数=0；网络=0；已知秘密明文进报告=0；
路径逃逸=0；确定性 MUST 误判率=0（Fixture 内）；REVIEW_REQUIRED 不计 FAIL；
NOT_CHECKED 不计 PASS；SARIF 行号一致；重复审查可复现；Changed-only 不遗漏
依赖规则；Validator 崩溃不丢其他规则结果。

## 17. 性能预算

Fixture 规模（约 20–60 文件）：扫描 < 2s；全量审计 < 5s；单文件 P95 < 50ms；
报告生成 < 1s；峰值内存 < 512MB。记录文件数/字节/扫描时间/各 Detector 与
Validator 耗时/Inventory/推荐/Resolution/报告时间/内存/DB 增长/Changed-only 对比。
