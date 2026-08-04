# 示例体验流程（Example Workflow）

本页提供一条完整的用户体验路径：从启动 AES Lab 1.0.0-rc.3 到查看最终报告。
示例任务固定为：

```text
修改示例项目中的 HTTP 客户端，
为 httpx 请求设置明确的连接超时和读取超时，
补充对应单元测试，并输出变更说明。
```

## 体验路径总览

```text
启动 AES Lab
→ 导入 examples/aes-demo-project
→ 查看示例任务
→ 让 Claude Code 执行任务
→ AES 生成计划
→ 限定允许修改文件
→ 修改代码
→ 添加测试
→ 运行测试
→ 查看 Diff
→ 查看审查结果
→ 查看最终报告
```

## 0. 角色说明

* **Claude Code** 是实际执行者：阅读 `TASK.md`，在项目内修改代码、添加测试、
  运行测试；
* **AES Lab** 负责项目级计划、约束（允许/禁止修改文件）、执行证据与审查：
  建立基线、生成迁移计划、比对 Diff、重新审计并输出报告；
* **Xiaomi MiMo** 是本体验使用的模型服务，详见
  [CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md)。

## 1. 启动 AES Lab

```text
aes ui start
```

浏览器打开 http://127.0.0.1:8766，完成首次 Setup（见
[FIRST-RUN.md](FIRST-RUN.md)）。

## 2. 导入示例项目

示例项目位于仓库的 `examples/aes-demo-project`。把它复制到你的体验目录
（例如 `%USERPROFILE%\AES-Experiences\aes-demo-project`），然后初始化：

```text
aes project init <示例项目路径>
aes project baseline <示例项目路径> --skip-runtime
```

`aes project init` 创建 `.aes/project.yaml`；`aes project baseline` 捕获项目
基线（`--skip-runtime` 跳过需要模型的运行时评估，纯离线）。

## 3. 查看示例任务

打开 [TASK.md](../examples/aes-demo-project/TASK.md) 查看任务描述，确认：

* 任务目标（为 httpx 请求设置连接超时与读取超时）；
* 允许修改的文件；
* 禁止修改的文件；
* 完成标准（测试通过 + 变更说明）。

## 4. 接入 Claude Code + Xiaomi MiMo

按 [CLAUDE-CODE-MIMO-SETUP.md](CLAUDE-CODE-MIMO-SETUP.md) 完成：

```text
aes tools integrate claude-code --target <示例项目路径> --dry-run
aes tools approve <plan-id> --reason "审阅通过，开始体验任务"
aes tools integrate claude-code --target <示例项目路径> --approval-id <批准-id>
aes tools verify claude-code
```

并在项目内配置 MiMo 的 Anthropic 兼容端点（`.claude/settings.local.json`）。

## 5. AES 生成计划

在体验目录运行：

```text
aes migrate plan aes-demo-project
```

记录输出的 `plan_id`，然后查看阶段与阶段计划：

```text
aes migrate stages <plan-id>
aes migrate stage-plan <stage-id> --project-root <示例项目路径>
```

`stage-plan` 输出本次改造的变更集与文件边界（允许修改/禁止修改），这就是
AES 为项目生成的受控改造计划。计划也会在 Dashboard 的迁移页面可见。

> 说明：AES 迁移计划由标准差距驱动。对于本示例项目，如果审计未发现对应
> 差距，计划中可能没有可执行阶段；此时任务执行与审查仍可按第 6～10 步完成，
> AES 的计划/审查能力通过 `migrate plan` 与重新审计展示。

## 6. 让 Claude Code 执行任务

进入示例项目目录，启动 Claude Code：

```text
cd <示例项目路径>
claude
```

在会话中输入：

```text
请阅读 TASK.md 并完成其中的任务。完成后运行测试并输出变更说明。
```

Claude Code 会按照 `TASK.md` 与 `CLAUDE.md`（AES 托管块）的约束修改代码。
也可以无头执行：

```text
claude -p "请阅读 TASK.md 并完成任务，运行测试，输出变更说明" --model YOUR_MODEL_NAME
```

## 7. 限定允许修改文件

任务边界（与 `TASK.md` 一致）：

| 范围 | 文件 |
| --- | --- |
| 允许修改 | `src/aes_demo/client.py`、`tests/test_client.py` |
| 可选新增 | `CHANGES.md`（变更说明） |
| 禁止修改 | `pyproject.toml`、`README.md`、`TASK.md` 及其它所有文件 |

Claude Code 会话中可显式重申：

```text
只允许修改 src/aes_demo/client.py 与 tests/test_client.py；
如需输出变更说明，可新增 CHANGES.md；禁止修改其它文件。
```

## 8. 修改代码与添加测试

预期修改（`src/aes_demo/client.py`）：

```python
from __future__ import annotations

import httpx


DEFAULT_TIMEOUT = httpx.Timeout(connect=5.0, read=30.0)


def get_status(url: str) -> int:
    """Fetch a URL and return its HTTP status code."""
    response = httpx.get(url, timeout=DEFAULT_TIMEOUT)
    response.raise_for_status()
    return response.status_code
```

预期新增测试（`tests/test_client.py`）：

```python
def test_get_status_uses_explicit_timeouts(monkeypatch):
    captured = {}

    def fake_get(url, **kwargs):
        captured["kwargs"] = kwargs
        return httpx.Response(200, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    get_status("https://example.invalid/health")

    timeout = captured["kwargs"]["timeout"]
    assert timeout.connect == 5.0
    assert timeout.read == 30.0
```

测试使用 Mock（`monkeypatch` 替换 `httpx.get`），不发起真实网络请求。

## 9. 运行测试

在示例项目目录运行：

```text
python -m pytest
```

预期结果：全部测试通过（基线测试 + 新增超时测试）。测试全部离线，不需要
API Key，不访问外网。

## 10. 查看 Diff

如果示例项目是 Git 仓库：

```text
git diff
```

也可以查看 AES 的计划比对：

```text
aes migrate compare <plan-id>
```

预期 Diff：`client.py` 增加 `DEFAULT_TIMEOUT` 并在 `httpx.get` 传入
`timeout=DEFAULT_TIMEOUT`；`tests/test_client.py` 新增超时断言测试；
可选新增 `CHANGES.md` 变更说明。

## 11. 查看审查结果

重新审计并比对前后审计：

```text
aes audit <示例项目路径> --format markdown
aes audit compare <旧审计-id> <新审计-id>
```

预期审查结论：

* 任务目标已满足：显式连接超时与读取超时已设置；
* 测试覆盖已补充且通过；
* 变更未引入网络依赖、未访问生产服务、未写入密钥；
* 审计中的 `REVIEW_REQUIRED` 项（如有）逐条说明，不伪装成确定性失败。

## 12. 查看最终报告

```text
aes migrate report <plan-id> --format markdown
```

最终报告包含计划、执行证据、测试结果与审查结论，也可在 Dashboard 查看。
如需将本次经验沉淀到知识库：

```text
aes experience distill aes-demo-project
```

## 失败时如何恢复示例项目

* 如果示例项目是独立副本：直接从仓库重新复制一份，重新执行
  `aes project init` 与 `aes project baseline`；
* 如果示例项目是 Git 仓库：放弃所有改动并恢复到基线：

```text
git restore .
git clean -fd
```

* 如果 Claude Code 改了禁止修改的文件：按 `TASK.md` 要求恢复，再重跑任务；
* 测试失败时：查看 `pytest` 输出，确认是否为任务要求的预期行为差异，修复
  后重跑；不要为了通过测试而删除测试。

## 相关文档

* [快速开始（中文）](QUICKSTART.zh-CN.md)
* [Claude Code + Xiaomi MiMo 接入](CLAUDE-CODE-MIMO-SETUP.md)
* [故障排查](TROUBLESHOOTING.md)
* [示例项目 README](../examples/aes-demo-project/README.md)
