# S7 阶段独立审查：混合检索和检索评估

文档状态：S7 REVIEW
阶段：S7 混合检索和检索评估
日期：2026-08-02
审查方式：指向待审查 Commit 的隔离只读副本 + 主流程复核（S4 起永久禁止审查子 Agent）

## 0. 审查执行说明（如实记录）

1. 完成实现与首次完整验收（671 passed / 5 skipped / 1 deselected）后提交
   待审查 Commit `a903e2c`（feat(s7): hybrid retrieval and evaluation）；
2. 用 `create_review_sandbox.py --repo-root D:\product\AES-Platform --commit a903e2c`
   构建只读副本 `C:\Users\董志海\AppData\Local\Temp\aes-review-2c0ll5kr`
   （git archive，与主工作区物理隔离，不含 .venv）；
3. **不启动任何可接触主工作区的审查子 Agent**，由主流程在副本内完成核对；
4. 副本内以 PYTHONPATH 指向副本 src 运行 S7 全量测试（107 项）→ 全部通过；
5. 核对期间运行 `verify_isolation.py` → **[OK]**（主工作区零变化）；
6. 首轮审查 BLOCKER 无、WARNING 无；主流程对 CLI 终端输出做一处显示修复
   （`_terminal` 支持检索报告），amend 为 `a095fd7` 后用新 Commit 的新副本复审
   （`aes-review-he4bgiva`，107 项测试通过；该轮 verify 报警——主流程在窗口内
   编辑了 S7-REVIEW 文档（修正副本名），隔离机制如实捕获）；
7. 用当前工作区重新建副本（`aes-review-_nnpkx6w`，同样指向 `a095fd7`）复审，
   107 项测试通过，`verify_isolation` → **[OK]**（主工作区零变化）；
8. 复审 BLOCKER 无、WARNING 无；随后提交 S7-RESULT/S7-REVIEW 文档并创建
   `aes-s7-accepted` Tag（见 §6）。

## 1. 审查结论

**BLOCKER：无。WARNING：无。**

## 2. 核对点

### A. 冻结契约（43925e7..a095fd7）

* 变更文件仅为 S7 实现/测试/S7-PLAN/uv.lock（lancedb）；`schemas/`、
  `MILESTONES.md`、`AGENTS.md`、`module-dependencies.yaml`、
  `evidence-edges.yaml`、`docs/architecture/` 零改动；
* 21 个公共 Schema 数量不变；`evaluation-dataset`（DS-[0-9]+）与
  `evaluation-result` 冻结模式原样通过契约测试；
* 检索模块归属 aes-knowledge（冻结架构无独立检索模块），跨域投影器在 CLI 层
  组合，模块依赖 DAG 无新增边，validate-architecture [OK]。

### B. 范围边界

* 新代码 0 命中 S8–S10 符号（ValidatorCheck/ProjectFinding/RuntimeEvaluation/
  SkillCompiler/MCP）；无项目文件级违规检测、无运行时评估、无 Skill 编译、
  无自动项目改造；检索只返回结果与引用。

### C. 权威层级与过滤

* L0–L8 正式枚举；默认普通查询排除 REJECTED/ARCHIVED/REMOVED，隐藏
  REVIEW_REQUIRED/GENERATED；`--include-candidates`/`--include-deprecated`
  显式扩大；过滤在返回前确定性执行；相关度与权威状态分开展示；
  正式规则不被未审核 Atom 压过（未审核 Atom 默认不进结果）。

### D. 精确查询与混合检索

* 精确 ID（AES-/CAND-/SNAP-/EXP-/blk:/Commit）优先分组置顶，不依赖 Embedding；
  FTS5 每快照独立虚拟表（快照不可变、回滚安全）；LanceDB 每快照独立表、
  可由事实重建；RRF 记录各路排名；Reranker 失败回退融合排序；
  无模型时精确+FTS 完整可用（降级路径有测试）。

### E. 引用与上下文

* Citation 必须引用真实 Source Block（存在性 + 行号/位置 + 内容哈希），
  引用文本补充校验；治理实体（Profile/Release/Candidate）走明确的
  governance-reference 校验；缺失/伪造来源 → invalid；
  Context Assembly 顺序固定（正式规则→已接受知识→实验证据→原始来源），
  预算截断发生在知识单元边界，去重防堆叠。

### F. 索引生命周期

* 幂等（相同输入相同 Snapshot）；增量复用未变化文档（投影/哈希/FTS/向量）；
  Full Rebuild 与增量一致；失败快照不激活、清理部分产物、旧 READY 保留；
  激活/回滚通过配置指针原子切换；index-validate 校验成员/FTS/向量/哈希一致。

### G. 安全

* FTS 查询全部带引号转义（语法注入中性化）；SQL 参数化；恶意 Reranker 无法
  重注入未知实体；Embedding 维度不匹配禁用 Dense；并发搜索（WAL）通过；
  Prompt Injection 文本仅作可检索文档；产品代码无本机路径/无 shell=True。

### H. 持久化与迁移

* 0007 升级/降级（→0006）/往返/迁移前备份/失败回滚测试通过；
  S1–S6 表零改动；READY Snapshot、Search Run、Eval Run 历史不可覆盖；
  向量文件在 LanceDB/本地存储，SQLite 只存元数据与哈希。

### I. 评估

* DS-7001（19 cases）覆盖精确 ID、中英文、反模式、Profile、来源章节、
  版本、候选、废弃、冲突、代码标识符、模糊/长查询、无答案、权威区分、
  状态过滤、Citation、多来源、完整章节；13 项指标确定性实现；
  五条基线对比，Hybrid ≥ 最佳单路；重复评估幂等（reused）；
  指标、延迟、索引信息写入 retrieval_metrics。

### J. 可复现性

* 投影哈希、Embedding（NFC + CJK 字符/双字 + ASCII token）、Snapshot ID、
  Eval Run ID 全部确定性；CRLF/LF、UTF-8 BOM、平台路径语义有测试；
  Parser/Tokenizer/Projection/Fusion/Index 版本进入 Manifest。

## 3. 遗留说明（非阻断）

* Deterministic Embedding 为离线词法 n-gram（1024 维），用于无模型降级与测试；
  真实模型（如 BAAI/bge-m3）经同一 EmbeddingProvider 接口接入后自动进入
  Dense 索引（模型/维度/版本进入 Manifest），无需改核心逻辑；
* Citation 文本校验为补充检查，权威校验为 Source Block 存在性 + 位置 + 哈希。

## 4. 修复记录

* 首轮审查后仅一处显示修复：CLI `_terminal` 对检索报告（snapshot/status/
  documents/dense/elapsed）输出完整字段（原回退到通用 JSON 打印）。

## 5. 隔离证据

```text
首轮：verify_isolation.py --repo-root D:\product\AES-Platform
      --review-root aes-review-2c0ll5kr  → [OK] review isolation held
复审：verify_isolation.py --repo-root D:\product\AES-Platform
      --review-root aes-review-he4bgiva  → [FAIL]（主流程窗口内编辑 REVIEW 文档，
      隔离机制如实报警；非审查 Agent 写入）
终审：verify_isolation.py --repo-root D:\product\AES-Platform
      --review-root aes-review-_nnpkx6w  → [OK] review isolation held
```

## 6. 复审与 Tag 提交

复审在文档提交前对 `a095fd7` 完成；随后提交：

```text
docs(s7): stage reports        （S7-RESULT/S7-REVIEW）
aes-s7-accepted → 最终文档提交
```
