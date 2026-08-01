# AES Lab 兼容性矩阵（COMPATIBILITY MATRIX）

文档状态：S0 FREEZE  
依据：`docs/product/AES-LAB-FINAL-DEVELOPMENT-PLAN.md` 第 5、12、19 节  
对应契约：`compatibility-manifest.schema.yaml`、`adapter-capability.schema.yaml`

## 1. 平台兼容性

| 平台 | 安装 | 更新 | 回滚 | 卸载 | 状态 |
| --- | --- | --- | --- | --- | --- |
| Windows | 安装脚本 | 支持 | 支持 | 支持 | 目标：SUPPORTED（S13 验收） |
| Linux | 安装脚本 | 支持 | 支持 | 支持 | 目标：SUPPORTED（S13 验收） |
| macOS | 安装脚本 | 支持 | 支持 | 支持 | 目标：SUPPORTED（S13 验收） |

Python：3.12+（默认 3.12.x）。架构：x86_64 为主，arm64 列入 UNTESTED 直至验收。

## 2. 开发工具兼容性

| 工具 | Skill | MCP | 规则/指令 | 状态 |
| --- | --- | --- | --- | --- |
| Claude Code | 原生 | 支持 | 支持 | 目标：SUPPORTED |
| Codex | 原生/AGENTS.md | 支持 | 支持 | 目标：SUPPORTED |
| GitHub Copilot | 规则文件 | 支持 | 支持 | 目标：SUPPORTED |
| Cursor | 规则文件 | 支持 | 支持 | 目标：SUPPORTED |
| Gemini CLI | AGENTS.md | 支持 | 支持 | 目标：SUPPORTED |
| Generic Agent Skills | 开放格式 | — | — | 目标：SUPPORTED |
| AGENTS.md | — | — | 项目指令 | 目标：SUPPORTED |
| MCP-only | — | 支持 | — | 目标：SUPPORTED |
| CLI-only | — | — | CLI 命令 | 目标：SUPPORTED（兜底） |

## 3. MCP 传输

| 传输 | 支持 |
| --- | --- |
| STDIO | 目标：SUPPORTED |
| 本地 Streamable HTTP | 目标：SUPPORTED（仅 127.0.0.1） |

## 4. 模型 Provider

| Provider | Embedding | Reranker | 提取 | 语义审查 |
| --- | --- | --- | --- | --- |
| 本地 Sentence Transformers | 支持 | — | — | — |
| Ollama | 支持 | 支持 | 支持 | 支持 |
| OpenAI-compatible API | 支持 | 支持 | 支持 | 支持 |
| 无模型（默认） | 降级 | 降级 | 仅确定性 | 降级 |

推荐默认：Embedding `BAAI/bge-m3`；Reranker `BAAI/bge-reranker-v2-m3`。

## 5. 功能随模型可用性的降级矩阵

| 功能 | 有模型 | 无模型 |
| --- | --- | --- |
| 原文镜像 | ✅ | ✅ |
| AST 解析 / Book Compiler | ✅ | ✅ |
| 全文检索 | ✅ | ✅ |
| 规则查询 | ✅ | ✅ |
| 静态校验 | ✅ | ✅ |
| CLI / Skill / MCP | ✅ | ✅ |
| 语义提取 | ✅ | 不可用（明确提示） |
| 向量检索 | ✅ | 不可用（明确提示） |
| 语义审查 | ✅ | 不可用（明确提示） |

## 6. 存储兼容性

| 存储 | 角色 | 状态 |
| --- | --- | --- |
| SQLite | 事实来源 | SUPPORTED |
| SQLite FTS5 | 全文索引 | SUPPORTED（目标） |
| LanceDB | 派生向量索引 | SUPPORTED（目标） |
| 本地文件系统 | 快照/产物/报告/更新包/备份 | SUPPORTED |

## 7. Web UI 兼容性

* 浏览器：现代 Chromium / Firefox / Safari（目标）；
* 监听：仅 127.0.0.1；
* 依赖本地 FastAPI API。

## 8. 适配降级阶梯

```text
原生 Skill + MCP + Hooks
    ↓
原生 Skill + MCP
    ↓
规则文件 + MCP
    ↓
AGENTS.md + MCP
    ↓
AGENTS.md + CLI
    ↓
CLI-only
```

## 9. 兼容性维护

* 每个版本生成 Compatibility Manifest 并校验（validate-compatibility 属 S13 验收项）；
* 新平台/新工具支持必须先有兼容性条目再声称支持；
* 标记为 UNTESTED 的能力不得声明为已验证；
* 更新前用 manifest 判断是否允许应用。
