# Agent Host Adapter 开发指南（S13 E3）

AES Lab 通过通用 Agent Host Adapter 接入不同的 Coding Agent。新增一个 CLI
Agent 只需实现 `AgentHostAdapter` 契约并注册。

## 契约

实现位于 `packages/aes-api/src/aes_api/e3/contracts.py`：

```python
class AgentHostAdapter(Protocol):
    host_type: str
    def detect(self) -> HostDetectionResult: ...
    def validate_configuration(self, configuration: HostConfiguration) -> dict: ...
    def capabilities(self) -> HostCapabilities: ...
    def prepare_execution(self, request: HostExecutionRequest) -> PreparedExecution: ...
    def start(self, execution, event_sink) -> HostExecutionHandle: ...
    def cancel(self, handle) -> dict: ...
    def collect_result(self, handle) -> HostExecutionResult: ...
    def cleanup(self, execution) -> dict: ...
```

## HostCapabilities

能力通过 `HostCapabilities` 字段声明（structured_events、working_directory、
allowed_file_scope、tool_allowlist、tool_denylist、model_selection、
provider_selection、request_budget、cancellation、process_tree_control、
native_diff、native_test_execution、project_configuration、
global_configuration_required 等）。不支持的能力保持 `False`，UI 会显示
`UNSUPPORTED_BY_HOST`，禁止伪装支持。

## 注册

在 `ProductServices.e3`（`packages/aes-api/src/aes_api/services.py`）中：

```python
host_registry = AgentHostRegistry()
host_registry.register(FixtureAgentHost())
host_registry.register(CommandAgentHost())
host_registry.register(ClaudeCodeAgentHost())
```

## 事件协议

Host 原始输出必须归一化为标准事件（`aes_api/e3/events.py`）：category 为
HOST / MODEL / PLAN / POLICY / FILE / COMMAND / TEST / DIFF / REVIEW /
SYSTEM。原始输出保存在 Artifact 中，普通 UI 只展示标准事件。核心状态机不得
依赖某个 Host 的特定输出文本。

## 生命周期

```text
detect → validate_configuration → capabilities → prepare_execution
→ start（spawn 子进程，返回 handle）→ [监控 budget/文件范围]
→ collect_result → cleanup → [AES: diff / test / review / report]
```

监控线程在 `start` 之后拿到**真实 handle**，budget / 文件越界 / 取消都调用
`adapter.cancel(handle)` 终止宿主进程树。`start` 返回自定义 handle 的宿主必须
同时覆写 `collect_result(handle)`（基类实现只接受自己的私有 handle 类型）。
取消后运行直接以 `CANCELLED` 结束，不再执行测试/审查。

## 如何新增一个 CLI Agent

1. 创建 `hosts.py` 中的适配器类，实现全部契约方法；
2. 参数使用数组，禁止 Shell 拼接（防命令注入）；
3. 检测用真实可执行文件探测（如 `--version`），不猜测路径；
4. 把 Host 特定 CLI 参数、解析、取消逻辑只放在该 Adapter 内；
5. 注册进 `AgentHostRegistry`；
6. 通过 Host Contract Tests（`tests/contract/test_e3_host_contracts.py`）；
   claude-code 的真实执行属于真实 Host Gate，不进入自动测试（避免调用付费模型）。

## 禁止进入核心层

- 核心领域模型 / 编排 / Policy / 通用 API Schema / 数据库列不得出现品牌词
  （claude、mimo、deepseek、codex、cursor 等）；
- 通用事件协议不得依赖某个 Host 的 stdout 格式；
- 不允许某个 Host 绕过 Policy Engine。
