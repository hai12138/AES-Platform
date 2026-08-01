# AES Lab — Agent Engineering Standard Laboratory

Agent 工程规范与实验平台（个人使用、开源、本地单机运行）。

核心链路：

```text
Book → Knowledge → Evidence → Standard → Workflow → Skill → Validator → Project Improvement
```

权威文档：

* [最终产品与开发方案](docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md)（FROZEN BASELINE）
* [MILESTONES.md](MILESTONES.md)
* [AGENTS.md](AGENTS.md)
* [文档索引](docs/README.md)

开发命令：

```bash
uv sync
uv run pytest tests/contract
uv run aes-dev validate-schemas
uv run aes-dev validate-doc-links
uv run aes-dev validate-architecture
uv run aes-dev validate-milestones
uv run aes-dev validate-traceability-model
```
