# Registry schema v1

默认目录 `~/.config/model-access/` 包含 `providers.yaml` 与 `models/*.yaml`；可用 `MODEL_ACCESS_REGISTRY` 或 `--registry` 改写。脚本 `validate --registry DIR` 检查结构、重复 YAML 键、引用和策略；配置内容仅限 JSON 可表达的值。

## 接入

`providers.yaml`：`schema_version: 1`，以及 `accesses` 映射。access ID 使用字母、数字、点、下划线或连字符。每个 access 都有 `provider` 和 `kind`：

- `kind: api`：`endpoint`、`protocol`、`credential: {env: VARIABLE_NAME}`，或 `{env: VARIABLE_NAME, file: /absolute/path/existing.env}`。文件读取规则见 [setup](setup.md)。协议支持 `openai-chat-completions`、`openai-responses`、`anthropic-messages`。endpoint 不含认证信息、query 或 fragment；密钥只经引用注入。
- `kind: native-runtime`：`runtime` 和 `account_profile`。后者是引用，由消费配置的 Agent 按所选运行时解释，不是登录命令，也不推断账户配额。

同一 Provider 可以有多个 access。同一 endpoint 的不同凭据、不同协议入口可以分别命名；每个 access 只有一个凭据引用。未来统计可按 access ID 聚合，当前没有调度、费用查询或账户管理行为。

## 模型、路由和 development

每个模型文件包含：

```yaml
schema_version: 1
id: example-model
selection:
  strategy: fixed
  route: main
routes:
  main:
    access: example-api
    model: provider-wire-model-id
    developments:
      standard:
        parameters:
          temperature: 0
          max_tokens: 4096
```

`id` 是模型的逻辑身份；`model` 是 provider 的原始模型 ID（原生账号 route 则用原生 CLI 模型名），可包含 provider 自己的命名空间，例如 ZenMux 的 `openai/gpt-5.6-sol`。不要提前添加 LiteLLM 等框架的额外路由前缀；执行 Agent 按所选 agent 的接口转换。解析器只保留字符串，不猜测或剥离前缀。调用者仍需核实逻辑身份与实际远端模型一致；字符串相似不能证明等价。

`parameters` 完整描述这套 development 的显式推理配置，具体名称与值由使用它的 Agent 结合目标运行时检查并映射。空对象表示保留任务/运行时默认值，不能将其宣称为固定了全部推理参数。API 密钥、endpoint、model、messages 等连接/消息字段不能藏在 parameters 中。

参数只有这一个配置来源，没有 campaign 覆盖或多层 inheritance。需要另一个参数组合时新增 development。各 route 下同名 development 不自动被认定等价；固定路由不会做跨来源轮转或灾备。

resolve 输出是引用已展开的 JSON，包含 `reference/model_id/route/development/access_id/access/model/parameters`。调用者应保存解析快照与源文件摘要，历史计划无需重读已修改的 registry。示例里的 `.invalid` 地址和模型名仅用于离线验证，投入使用前由使用者填写自己的配置。
