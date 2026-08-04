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

## 独立运行命令（Windows PowerShell）

需要 Python 3.12：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python -m pytest
```

预期输出：1 个测试全部通过（`1 passed`）。

## 体验任务

打开 [TASK.md](TASK.md) 查看体验任务：为 `httpx` 请求设置显式连接超时与
读取超时、补充单元测试并输出变更说明。

## 离线与安全

* 测试使用 Mock，不发起真实网络请求；
* 不访问生产服务；
* 不包含任何 API Key 或凭据；
* 不包含恶意或破坏性操作。

## 恢复示例项目

* 独立副本：从仓库重新复制本目录；
* Git 仓库：`git restore .` 后重新运行测试。

## 与 AES Lab 一起使用

导入步骤见 [EXAMPLE-WORKFLOW.md](../../docs/EXAMPLE-WORKFLOW.md)。
