# 用户配置与账号接入

## 配置位置

默认数据目录为 `~/.config/model-access/`，包含 `providers.yaml` 和 `models/*.yaml`。选择顺序是 `--registry` > `MODEL_ACCESS_REGISTRY` > 默认目录。相对 `--registry` 按当前工作目录解析；配置中的 `credential.file` 必须是绝对路径或 `~/...`，避免在不同项目中指向不同密钥。

首次可以将 `assets/example-registry/` 内容复制到一个新的配置目录，再填写实际端点、凭据引用和模型。示例地址/模型仅用于离线测试；不要覆盖已有配置。用户配置不放回任何项目源码中，项目只保留 campaign 的 `model/route/development` 引用。

## 已有 API 凭据

```yaml
schema_version: 1
accesses:
  provider-main:
    provider: your-provider
    kind: api
    endpoint: https://provider.example/v1
    protocol: openai-chat-completions
    credential:
      file: ~/.config/your-provider/existing.env
      env: EXISTING_PROVIDER_API_KEY
```

仅 `env` 时读取进程环境；同时指定 `file` 时只读取该文件中的具名变量，**不回退或优先使用进程同名变量**。文件可继续由原项目管理，key 轮换在原文件中完成，无需重生成引用相同路径的计划。移动/删除原文件后应更新引用并重新生成计划。

dotenv 支持单行 `NAME=value`、可选 `export`、成对单双引号及行尾注释；同名赋值采用最后一项。未加引号时，空白后的 `#` 开始注释。只提取目标变量，不执行命令、不展开变量、不解释转义或多行值。不支持的目标变量格式明确报错，错误不带原始行内容。需要复杂格式时使用纯环境变量引用。

`validate --check-credentials` 只验证本地引用有非空值，不验证 key 是否过期或具备目标模型权限。接入验证可另外查询 provider 模型目录；目录读取成功仍不等于推理、工具调用、参数或评测已通过。不要在日志中记录认证 header 或完整服务错误体。

## ChatGPT 订阅与 cfuse 账号

这两类接入交给原生运行时，配置中不填 API endpoint/key：

```yaml
  codex-subscription:
    provider: openai
    kind: native-runtime
    runtime: codex
    account_profile: ~/.codex
  cfuse-account:
    provider: codefuse
    kind: native-runtime
    runtime: cfuse
    account_profile: ANT_FAMILY:current-user
```

`account_profile` 是由执行 Agent 按目标运行时解释的引用，以上约定分别指当前用户的 Codex home 和 cfuse 当前用户的 ANT_FAMILY 账号；它不会自动设置 CODEX_HOME、选择登录身份或读取 token。模型仍在 `models/*.yaml` 中定义 route，引用上述 access；model 字符串和 development 参数应符合相应原生 CLI。

- Codex：先用 `codex login status` 查看当前登录方式；需要登录时由用户运行 `codex login`，在浏览器完成 ChatGPT 登录。官方支持 ChatGPT 订阅登录与 API key 登录两种方式，二者计费路径不同。[官方认证说明](https://developers.openai.com/codex/auth)。复用原生缓存，不抽取 `auth.json` 中的 token 给通用 API adapter 使用。
- cfuse：先查看本机 `cfuse auth --help` 与 `cfuse auth login --help`；已核对的 v2.6.50 支持 `cfuse auth login --method ANT_FAMILY`。登录由用户完成。Codex 引擎入口为 `cfuse --skip-update --cx`；不要为检查账号而发起推理。不同版本以本机帮助为准。

消费方应按所选 agent 的原生账号入口注入登录上下文；已有该能力时直接使用，无需为阅读 recipe 再开发 adapter。Harbor Codex 与 AgentEnv 的 Codex A2A 均已有订阅执行路径，具体入口以所选实现/版本为准。仅将 `kind` 改成 `api` 或填一个假 endpoint 不能获得订阅支持。独立 model-access 只负责描述和解析，不检查任意下游 agent 是否支持。
