# 本地开发与验证

## 本地启动

在项目根目录执行以下命令（macOS 或 Linux，Python 3.10 及以上）。前两行只需在首次设置或依赖变化时执行。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
./scripts/development/start.sh
```

打开[上传页](http://127.0.0.1:3000/)或[接口文档](http://127.0.0.1:8000/docs)。按 Ctrl+C 或在另一个终端运行 `./scripts/development/stop.sh` 停止。脚本固定使用开发配置。如果已从 PyCharm 启动后端，请先停止该进程，或按下文只启动前端。

## 分别启动服务


在项目根目录启动 FastAPI 后端（Python 3.10 或更新版本）。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r rag/requirements.txt
.venv/bin/python -m uvicorn rag.app:create_app --factory --port 8000
```

首次安装依赖后，也可以在 PyCharm 直接运行 `rag/app.py`，它会优先使用项目的 `.venv/bin/python`。两种后端启动方式选一种即可。建议将项目解释器也设置为该虚拟环境，方便编辑器解析依赖。

在另一个终端从项目根目录启动静态前端。

```bash
python3 -m http.server 3000 --bind 127.0.0.1 --directory web
```

打开 [上传页面](http://127.0.0.1:3000/)，分别选择 `alice` 和 `bob`，上传同一个 PDF。默认上限为 20 MB。成功后可以在 `.ritrova-data/uploads/alice/` 和 `.ritrova-data/uploads/bob/` 找到各自的副本，文件以文档 ID 命名。原文件名、文档归属和 `pending` 导入任务保存在 `.ritrova-data/ritrova.sqlite3`。

`POST /documents` 接收 `multipart/form-data` 的 `file` 字段，通过 `Authorization: Bearer <上传密钥>` 确认用户，成功返回 `201`、文档 ID 和任务 ID。本地测试密钥来自开发环境 YAML 的 `users`。接口定义与在线调试见 [FastAPI 接口文档](http://127.0.0.1:8000/docs)。

### 环境配置

`rag/conf/env_config.py` 读取 `RITROVA_ENV`，按环境加载 YAML 并用 Pydantic 校验。`storage_config.py` 管理存储目录和上传限制，相对路径以项目根目录为准。不依赖主机名。

| 环境 | 配置文件 | 数据目录 |
| --- | --- | --- |
| development（本机默认） | `rag/conf/development/system-development.yaml` | `.ritrova-data` |
| testing | `rag/conf/testing/system-testing.yaml` | `.ritrova-test-data` |
| production | `rag/conf/production/system-production.yaml` | `/var/lib/ritrova` |

在 PyCharm 的运行配置中设置环境变量，或在项目根目录执行 `RITROVA_ENV=testing .venv/bin/python rag/app.py`。切换前先停止已有后端。只有开发环境会把演示账号返回给页面。容器必须显式指定环境，Compose 固定选择 production。旧的 `RITROVA_CONFIG` 需移除。

浏览器统一请求 `config.json`。本地 `web/config.json` 链接到 `web/conf/development/config.json`，直连本机 API。两个 Web 镜像都复制 `web/conf/proxy/config.json`，使用同源 `/api`。测试环境按访问方式复用对应配置。两份 JSON 只保存公开的 `apiBaseUrl`，禁止写入密钥。

## 上线前本地验证

先启动受影响的服务，运行相关测试并实际走通改动涉及的业务流程。上传功能需验证页面可用、上传返回文档和任务 ID、原件和任务记录均已保存。将结果记入开发日志，验证通过后才能上线。

```bash
.venv/bin/python -m pip install -r tests/requirements.txt
.venv/bin/python -m unittest discover -s tests
```

上传集成测试位于 `tests/integration/documents/`。新测试子目录需包含 `__init__.py`，以便 unittest 递归发现。
