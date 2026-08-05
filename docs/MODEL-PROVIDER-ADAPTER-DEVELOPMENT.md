# Model Provider Adapter 开发指南（S13 E3）

AES Lab 通过通用 Model Provider Adapter 接入不同模型服务。新增一个
OpenAI-compatible 服务只需注册一个 Provider Profile；协议不兼容的服务则实现
`ModelProviderAdapter`。

## 契约

实现位于 `packages/aes-api/src/aes_api/e3/contracts.py`：

```python
class ModelProviderAdapter(Protocol):
    provider_type: str
    def validate_configuration(self, configuration: ProviderConfiguration) -> dict: ...
    def capabilities(self) -> ProviderCapabilities: ...
    def test_connection(self, request: ConnectionTestRequest) -> ConnectionTestResult: ...
    def create_completion(self, request: ModelRequest) -> ModelResponse: ...
    def stream_completion(self, request: ModelRequest) -> AsyncIterator[ModelEvent]: ...
```

## ProviderCapabilities

声明协议能力：chat_completions / responses_api / anthropic_messages /
streaming / tool_calling / structured_output / reasoning / usage_reporting /
model_identity_reporting / custom_base_url / local_model / request_timeout /
rate_limit_signals。不支持的能力通过 Capability 明确跳过，不能假通过。

## Profile 与 Adapter 分离

- **Adapter** = 协议实现（如 `OpenAICompatibleProvider` 只实现
  `/chat/completions`）；
- **Profile** = 服务商配置模板（如 `xiaomi-mimo`、`custom-openai`）。

禁止在 Adapter 内写 `if provider == "mimo": ... elif provider == "deepseek": ...`。
供应商特殊行为通过 Profile、Capability 或独立 Adapter 表达。

## Secret Reference

配置表只保存 `secret_ref`（如 `env:ANTHROPIC_AUTH_TOKEN`、`session:<id>`），
绝不写入明文 Key。运行时由 `env_secret_resolver` 解析，仅存内存，不进入日志、
事件或报告。

## 注册

在 `ProductServices.e3` 中：

```python
provider_registry = ModelProviderRegistry()
provider_registry.register(DeterministicProvider())
provider_registry.register(OpenAICompatibleProvider(secret_resolver=...))
for profile in default_provider_profiles():
    profile_registry.register(profile)
```

## 如何新增一个 OpenAI-compatible Provider Profile

在 `providers.py` 的 `default_provider_profiles()` 中加一项：

```python
ProviderProfile(
    profile_id="my-vendor",
    adapter_type="openai-compatible",
    display_name="My Vendor",
    default_base_url="https://...",
    supported_models=[],
)
```

## 连接测试

`test_connection` 必须发起真实最小模型请求，验证返回模型身份（reported model）
与请求模型一致，并返回 request_id / latency / error_category。不得只做
TCP/HTTP 200 检查后显示“模型可用”。

## Completion / Streaming 端点

`ModelRequest` 携带端点字段（`base_url` / `secret_ref` / `api_key` /
`request_timeout`），与 `ConnectionTestRequest` 同一模式，因此一个 Adapter
实例可服务任意配置端点；密钥在调用时解析，绝不持久化或日志化。声明了
`chat_completions` / `streaming` 能力的 Adapter 必须真正实现
`create_completion` / `stream_completion`（不能只是占位 NotImplementedError）。

## Contract Tests

所有 Provider Adapter 必须通过
`tests/contract/test_e3_provider_contracts.py` 的契约测试（配置校验、连接
测试、completion、streaming、timeout、鉴权失败、rate limit、模型身份、密钥
脱敏）。不支持的能力通过 Capability 跳过，不假通过。
所有 Host Adapter 必须通过 `tests/contract/test_e3_host_contracts.py`。
