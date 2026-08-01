# S0 独立只读审查任务书

执行人：独立只读审查 Agent（s0_readonly_review2）

## 硬性约束

* 禁止修改、创建、删除任何文件（包括本任务书）；
* 禁止 git commit / git tag / git add；
* 审查结论必须以最终回答形式输出，不写入任何文件。

## 执行步骤

1. `Get-Content -Raw docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 完整阅读最高基线。
2. 阅读 `docs/architecture/` 全部 14 份设计文档、`MILESTONES.md`、`AGENTS.md`、
   `docs/adr/README.md`、`docs/adr/ADR-0001-adopt-final-plan-as-baseline.md`。
3. 阅读 `schemas/` 全部 21 个 `*.schema.yaml`，抽查至少 6 对
   `schemas/examples/valid/` 与 `schemas/examples/invalid/` 示例。
4. 阅读 `packages/aes-dev/src/aes_dev/cli.py`、`validators/` 下 5 个文件、
   `tests/contract/` 全部测试、`registry/architecture/module-dependencies.yaml`、
   `registry/architecture/pipelines.yaml`。
5. 运行验收命令（每条先执行 `$env:UV_CACHE_DIR = Join-Path $env:TEMP 'aes-uv-cache';`）：
   - `uv run pytest tests/contract`
   - `uv run aes-dev validate-schemas`
   - `uv run aes-dev validate-doc-links`
   - `uv run aes-dev validate-architecture`
   - `uv run aes-dev validate-milestones`
   - `uv run aes-dev validate-traceability-model`
   记录每条命令退出码。
6. `git status` 确认待提交内容不包含 `.venv/`、`__pycache__/`、`.pytest_cache/`、`*.db`。

## 审查核对点

a. 文档是否为最终方案的结构化展开：有无缩减产品范围、把产品改成 MVP、删除基线既有能力；
b. 21 个公共 Schema 与任务清单一一对应、可加载；正确示例通过、错误示例被拒绝；
c. 模块依赖方向无环；Book Kernel（aes-book/aes-knowledge/aes-experiments）是核心组成；
   处理链 Book→Knowledge→Evidence→Standard→Workflow→Skill→Validator→Project Improvement 完整；
d. MILESTONES.md 中 S1—S13 每个阶段都有明确验收条件；
e. EVIDENCE-MODEL.md 包含 15 类节点、13 类边、完整追溯链
   （项目文件→校验器→AES 规则→知识原子→书籍原文→实验→实验结果），相关 Schema 带追溯字段；
f. S0 十项验收条件是否全部满足。

## 输出格式

最终回答输出中文审查报告，分三节：

1. **BLOCKER（阻断问题）**：注明文件路径与依据；
2. **WARNING（建议）**：不阻断但值得改进；
3. **INFO（通过项）**：逐条列出已核验的验收条件与命令退出码。

只报告可验证的事实；不确定的不要猜测。
