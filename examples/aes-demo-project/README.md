# AES Demo Project

这是一个用于 AES Lab 体验的最小 Python 项目。它足够小，不访问真实网络，
不需要 API Key，初始测试全部通过。

## 项目结构

```text
aes-demo-project/
├── README.md
├── TASK.md
├── pyproject.toml
├── src/
│   └── aes_demo/
│       ├── __init__.py
│       └── client.py
└── tests/
    └── test_client.py
```

## 在 AES Lab 中完成第一次 Agent Coding

推荐从 AES Lab 的「首次引导」进入（首页 → 开始首次引导 → 创建体验项目），
也可以手动导入本项目目录。完整流程：

```text
导入示例项目
    ↓
选择执行配置（Agent Host + Provider）
    ↓
新建任务（目标见 TASK.md）
    ↓
生成计划 → 批准计划
    ↓
启动任务：Agent 修改代码 → 运行测试 → 生成 Review
    ↓
查看 Diff / 测试结果 / Review 结论 → 批准或拒绝
```

导入与执行步骤详见 [EXAMPLE-WORKFLOW.md](../../docs/EXAMPLE-WORKFLOW.md)。

## 第一次任务

任务目标见 [TASK.md](TASK.md)：为 `httpx` 请求设置显式连接超时与读取超时、
补充单元测试并输出变更说明。

允许修改：

```text
src/aes_demo/client.py
tests/test_client.py
```

## 预期结果

- `src/aes_demo/client.py`：`httpx.get` 使用显式 `httpx.Timeout(connect=..., read=...)`；
- `tests/test_client.py`：新增测试，验证超时参数被实际传递（使用 Mock，
  不发起真实网络请求）；
- 测试全部通过（`pytest` exit 0）。

## 成功判断标准

在 AES Lab 中执行任务后：

1. Diff 只涉及 `src/aes_demo/client.py` 与 `tests/test_client.py`；
2. 测试通过（pytest exit 0）；
3. AES Lab Review 结论为通过（only_allowed_files / tests_passed /
   no_secret_leak / explicit_timeout 四项检查）。

## 独立运行命令（Windows PowerShell）

需要 Python 3.12：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

预期输出：1 个测试全部通过（`1 passed`）。

## 离线与安全

* 测试使用 Mock，不发起真实网络请求；
* 不访问生产服务；
* 不包含任何 API Key 或凭据；
* 不包含恶意或破坏性操作。

## 恢复示例项目

* 独立副本：从仓库重新复制本目录；
* Git 仓库：`git restore .` 后重新运行测试。
