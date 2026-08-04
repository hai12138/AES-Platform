# 体验任务：为 HTTP 客户端设置显式超时

## 目标

修改示例项目中的 HTTP 客户端，为 `httpx` 请求设置明确的连接超时和读取
超时，补充对应单元测试，并输出变更说明。

## 允许修改的文件

```text
src/aes_demo/client.py
tests/test_client.py
```

如需输出变更说明，可额外新增 `CHANGES.md`。

## 禁止修改的文件

```text
pyproject.toml
README.md
TASK.md
其它任何未列出的文件
```

## 要求

1. 使用 `httpx.Timeout` 设置显式连接超时（connect）与读取超时（read）；
2. 补充单元测试，验证超时参数被实际传递；测试必须使用 Mock，不发起真实
   网络请求；
3. 不访问生产服务，不写入任何 API Key 或凭据；
4. 运行 `python -m pytest` 确认全部测试通过；
5. 输出变更说明：改动文件、Diff 摘要、测试结果。

## 完成标准

```text
测试全部通过
显式超时已生效（connect 与 read）
变更说明已输出
未修改允许范围之外的文件
```
