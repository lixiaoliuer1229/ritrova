# Ritrova

**回页 · 基于 RAG 与 Agent 编排的个人知识库**

Ritrova 是一个面向个人笔记和生活档案的知识库项目。项目计划支持导入 Markdown 和 PDF，通过自然语言问答找到答案并定位到原文件、Markdown 章节或 PDF 页码。Obsidian 笔记可作为普通 Markdown 文件导入。

项目目前处于筹备阶段。首版由 Web 前端、RAG 服务和 Agent 服务组成。两个后端服务使用 Python，可以独立构建和部署。

## 本地试传 PDF

在项目根目录启动 FastAPI 后端（Python 3.10 或更新版本）。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r rag/requirements.txt
.venv/bin/python -m uvicorn rag.app:create_app --factory --port 8000
```

在另一个终端从项目根目录启动静态前端。

```bash
python3 -m http.server 3000 --bind 127.0.0.1 --directory web
```

打开 [上传页面](http://127.0.0.1:3000/)，分别选择 `alice` 和 `bob`，上传同一个 PDF。默认上限为 20 MB。成功后可以在 `.ritrova-data/uploads/alice/` 和 `.ritrova-data/uploads/bob/` 找到各自的副本，文件以文档 ID 命名。原文件名、文档归属和 `pending` 导入任务保存在 `.ritrova-data/ritrova.sqlite3`。

`POST /documents` 接收 `multipart/form-data` 的 `file` 字段，通过 `Authorization: Bearer <上传密钥>` 确认用户，成功返回 `201`、文档 ID 和任务 ID。本地测试密钥来自 `config.ini` 的 `[local.users]`。接口定义与在线调试见 [FastAPI 接口文档](http://127.0.0.1:8000/docs)。

本地与服务器路径都由 `config.ini` 配置。`[app]` 的 `profile` 选择 `local` 或 `server`，相应配置段的 `data_dir` 控制原文件和数据库的位置。相对路径以配置文件所在目录为基准。

前端从 `web/config.json` 读取 `apiBaseUrl`。前后端使用不同域名或端口时，在后端当前配置段的 `web_origins` 填入允许的前端来源，多个来源用逗号分隔。来源包括协议和域名，使用自定义端口时也要写端口。

## 首版试用

首版采用邀请制。受邀用户登录后，可管理并查询自己的资料。

首版验收场景是跨文件整理行程。Agent 从机票、酒店确认单和行程笔记中汇总航班、住宿和日期。每项结果附文件名及对应的 PDF 页码或 Markdown 章节，资料不足的项目在结果中标出。

## 服务架构

- **Web 前端。** 正式界面采用 React，可独立打包和发布，提供对话、导入进度和引用预览。常规问答和资料管理调用 RAG 服务，跨文件任务交给 Agent 服务。当前上传页使用原生 HTML、CSS 和 JavaScript，用于验证上传和入库流程。
- **RAG 服务。** 通过 FastAPI 提供接口，负责文档导入、索引更新、检索问答和原文引用。首版使用 PostgreSQL、Milvus 和原始文件目录。
- **Agent 服务。** 负责拆解与编排跨文件任务。通过内部 API 调用 RAG 服务的资料搜索、原文读取和文件列表工具，汇总结果并附上出处。

### API 运行与后台任务

RAG 和后续的 Agent 统一使用 FastAPI + Uvicorn，由 Nginx 转发请求，Docker Compose 管理容器和重启策略。首版不引入 Gunicorn。Uvicorn 的进程数根据压测结果和内存占用调整。

当前 RAG 已用 Uvicorn 启动，上传接口保存原件、登记任务并返回任务 ID。后续由独立的后台 Worker 执行 PDF 解析、文本切分、向量化和索引写入。上传请求无需等待这些步骤完成。

## RAG 技术方案

- **文档处理与索引。** 在 PostgreSQL 登记文档和导入任务，异步解析、切分和生成向量，再写入 Milvus。Markdown 按章节切分，PDF 按页提取，扫描件后续接入 OCR。新版本索引就绪后切换当前版本。文档删除后立即停止返回相关引用，后台清理旧索引并重试失败的清理任务。
- **检索与问答。** 用 BGE-M3 生成向量，先在 Milvus 按调用用户的资料范围召回片段，再到 PostgreSQL 复核权限和当前文档版本，读回原文和出处。后续加入关键词检索和 RRF 融合，使用样例验证 BGE Reranker 的重排效果。证据不足时说明没查到。

## 部署

当前上传功能通过 Docker Compose 启动 Web 和 RAG 两个容器。在服务器上从 `config.ini` 复制 `config.server.ini`，设置 `profile = server`，为 `[server.users]` 中的每位用户配置独立密钥，可用 `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` 生成。保留 `[server]` 中的 `data_dir = /var/lib/ritrova`，Compose 会在该路径挂载存放原文件和 SQLite 的持久卷。

```bash
docker compose up -d --build --wait
docker compose ps
```

Web 默认绑定服务器的 `127.0.0.1:8390`，可用 `RITROVA_WEB_PORT` 选择其他端口。Web 在同一来源下通过 `/api/` 转发上传请求，RAG 服务使用 Compose 内部网络。服务器上的 HTTPS 入口可将流量转发至 `127.0.0.1:8390`。上传页使用服务端配置的密钥识别用户。

若服务器拉取 Nginx 基础镜像超时，可以从 Debian 官方软件源安装 Nginx 后构建 Web 镜像。

```bash
docker compose -f compose.yaml -f compose.debian.yaml up -d --build --wait
```

两个服务的镜像也可分别构建。

```bash
docker build -t ritrova-web ./web
docker build -t ritrova-rag ./rag
```

- **前端镜像**由 Nginx 提供静态文件。将部署版 `config.json` 挂载到 `/usr/share/nginx/html/config.json`，其中 `apiBaseUrl` 填浏览器可访问的后端 HTTPS 地址。
- **后端镜像**在容器内监听 `8000`。将独立的 `config.server.ini` 挂载到 `/etc/ritrova/config.ini`，并将持久卷挂到其中的 `data_dir`。当前端和后端使用不同来源时，在 `[server]` 的 `web_origins` 填允许的前端来源。

首版计划通过 Docker Compose 部署 Web、RAG 和 Agent，RAG 在内部网络上连接 PostgreSQL 和 Milvus。PostgreSQL 数据、Milvus 索引和原始文件分别持久化。

## 开发路线

1. **RAG 服务。** 将现有 SQLite 文档和导入任务迁到 PostgreSQL，保留原文件、文档 ID 和任务 ID。接通带文本层的 PDF 和 Markdown，用 Milvus 建立向量索引，完成问答与原文引用。
2. **邀请试用。** 接入 Web 前端和独立的 Agent 服务，完成邀请登录、按用户隔离资料和跨文件行程整理，通过 Docker Compose 部署应用服务和存储依赖。
3. **移动端 App。** Web 版稳定后，考虑将问答和原文查看做成移动端 App，复用后端 API，并评估上架发布。

具体任务和验收标准见[开发计划](docs/development-plan.md)，已完成的工作、验证结果和待解决的问题见[开发日志](docs/development-log.md)。

## 数据与存储

- **原始文件目录。** Markdown 和 PDF 保存在部署环境的挂载目录中。
- **PostgreSQL。** 保存试用账号、文档归属、文件路径、版本、入库任务状态，以及片段文本和对应的章节或页码。文档是否可访问以及引用对应的当前版本以这里的记录为准。
- **Milvus。** 保存片段向量、片段 ID 和筛选所需的字段。检索时返回候选片段，RAG 从 PostgreSQL 核对后取回文本和出处。Milvus 索引可以从已保存的片段重建。

原始文件和数据库文件保存在自托管服务器上，位于 Git 仓库之外。文档管理、关键词与向量检索、原文预览都以已认证用户的资料范围为准。Agent 调用 RAG 工具时沿用发起请求的用户权限。

向量化、重排和回答生成可调用选定的第三方模型 API。后端按处理步骤传递所需文本片段。开发和演示使用公开或脱敏样例。

*Ritrova* 取自意大利语 *ritrovare*，意为「重新找到」。
