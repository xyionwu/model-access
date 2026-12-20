---
name: model-access
description: 管理可复用的 Provider 接入、模型多来源和具名推理参数 development；离线校验并解析固定路由。适用于项目间共享 API 或原生账号接入配置，不执行任务或轮转凭据。
---

# 模型接入与 development

把连接身份定义为 access，将模型来源定义为 route，在每条 route 下定义 development。多个模型复用同一个 access。需要新建或调整配置时按 [schema](references/schema.md) 编辑 YAML。首次使用参见 [用户配置与账号接入](references/setup.md)。

完整复制本目录即可安装到用户 skill 目录；脚本需要 Python 3.10+ 和 PyYAML。以实际安装路径代替下面的 `$MODEL_ACCESS_SKILL`。配置默认在 `~/.config/model-access/`，可通过 `MODEL_ACCESS_REGISTRY` 或优先级更高的 `--registry` 改写。skill 安装目录存代码，用户配置目录存数据；campaign 由调用项目管理。

```sh
python3 "$MODEL_ACCESS_SKILL/scripts/model_access.py" validate
python3 "$MODEL_ACCESS_SKILL/scripts/model_access.py" resolve --development MODEL/ROUTE/DEVELOPMENT
python3 "$MODEL_ACCESS_SKILL/scripts/model_access.py" validate --check-credentials
```

`resolve` 给出确定的 access、wire model、development 与参数。`model/development` 采用模型的固定默认 route；`model/route/development` 显式选路。当前只实现 fixed，其他策略报错。

API credential 只保存环境变量名和可选的已有 dotenv 文件路径。脚本不扫描项目 `.env`。普通 validate/resolve 不读取密钥；显式 `--check-credentials` 只在本机检查能否读取引用，不输出值、不请求 endpoint。执行者可复用 `scripts/credential_io.py`；不要将 `.env` 当 shell 脚本 source，也不要把 key 写入 registry、计划或命令行。密钥引用不提供 OS 级隔离，原生 CLI 的日志行为仍需单独核实。

native-runtime 保存 runtime 与 account_profile 引用；账号由原生客户端管理，此 skill 不改登录状态、不把订阅 token 转为 API key。消费配置的 Agent 按所选 agent/运行时的实际接口检查账号、角色、协议和参数能力；解析成功不证明端点可达、远端模型身份或推理参数已生效。

本 skill 不依赖任务框架、角色身份、campaign 或项目 CLI。调用方可导入 `scripts/model_access.py` 的 `Registry`，也可消费 resolve 的 JSON；无需复制一份解析逻辑。
