# model-access

管理多个项目共用的模型接入。一个 access 描述 API 端点和凭据引用或原生账号。每个模型可配置多条 route，每条 route 单独定义 development 推理参数。解析器支持固定默认路由和显式选路。

[skills/model-access](skills/model-access/SKILL.md) 是完整的分发目录，包含 CLI、配置说明和离线示例。项目级 campaign 由各调用方维护。

## 本地开发

使用 Python 3.10 或更新版本。在仓库根目录运行以下命令即可用示例配置完成离线验证。

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests
.venv/bin/python skills/model-access/scripts/model_access.py validate --registry skills/model-access/assets/example-registry
.venv/bin/python skills/model-access/scripts/model_access.py resolve --registry skills/model-access/assets/example-registry --development example-solver/high
```

## 安装与联调

将整个 `skills/model-access/` 复制到宿主的 skill 目录。Codex 用户级安装位置为 `~/.codex/skills/model-access/`。使用 CLI 的 Python 环境需要安装 PyYAML。

在仓库根目录执行以下命令后，从同一终端切换到调用项目，即可让支持 `MODEL_ACCESS_SKILL` 的阅读器直接加载开发版。

```sh
export MODEL_ACCESS_SKILL="$PWD/skills/model-access"
```

用户数据默认存放在 `~/.config/model-access/`。通过 `--registry` 或 `MODEL_ACCESS_REGISTRY` 选择其他数据目录。真实配置和凭据保存在仓库外，测试使用随包示例和临时文件。

[配置与账号接入](skills/model-access/references/setup.md) · [配置格式](skills/model-access/references/schema.md)

## 许可证

本项目采用 [MIT + NO CLAUDE（MITNC-1.0）](LICENSE)。该协议提供类似 MIT 的授权，但不向 Anthropic, PBC、其关联方及协议列明的其他排除对象授予权利。
