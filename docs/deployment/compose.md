# Compose 部署与升级

先完成[本地验证](../development/local.md)。以下命令均在仓库根目录执行。Nginx 规则位于 `deploy/nginx/web.conf`，更新旧部署时需同步整个 `deploy/` 目录。

## 部署

首次部署前，在服务器项目根目录创建 `users.production.yaml`，每行写一个用户 ID 和带引号的密钥，例如 `alice: "替换为生成的独立密钥"`。用 `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'` 为每个账号分别生成密钥，文件权限设为 600。文件已加入 Git 忽略列表，Compose 只读挂载到 RAG。

从旧版升级时，先把 `config.server.ini` 的 `[server.users]` 逐项转入上述文件，保留原账号和密钥，并核对原有上传大小、跨域来源和数据卷路径。旧 INI 不再加载。生产密钥缺失、重复或不足 32 个字符均会阻止启动。

```bash
docker compose up -d --build --wait
docker compose ps
```

Web 默认绑定服务器的 `127.0.0.1:8390`，可用 `RITROVA_WEB_PORT` 选择其他端口。Web 在同一来源下通过 `/api/` 转发上传请求，RAG 服务使用 Compose 内部网络。服务器上的 HTTPS 入口可将流量转发至 `127.0.0.1:8390`。上传页使用服务端配置的密钥识别用户。

若服务器拉取 Nginx 基础镜像超时，可以从 Debian 官方软件源安装 Nginx 后构建 Web 镜像。

```bash
docker compose -f compose.yaml -f deploy/production/compose.debian.yaml up -d --build --wait
```

两个服务的镜像也可分别构建。

```bash
docker build -t ritrova-web ./web
docker build -t ritrova-rag ./rag
```

- **前端镜像**由 Nginx 提供静态文件。单独部署且没有同源代理时，将部署版 `config.json` 挂载到 `/usr/share/nginx/html/config.json`，其中 `apiBaseUrl` 填浏览器可访问的后端 HTTPS 地址。
- **后端镜像**在容器内监听 `8000`。指定 `RITROVA_ENV=production`，将账号文件只读挂载到 `/run/secrets/ritrova-users.yaml`（可通过 `RITROVA_USERS_FILE` 改路径），持久卷挂到 `/var/lib/ritrova`。跨域部署时，在生产 YAML 的 `web_origins` 中列出允许的前端来源。修改镜像内的配置后需重新构建。

首版计划通过 Docker Compose 部署 Web、RAG 和 Agent，RAG 在内部网络上连接 PostgreSQL 和 Milvus。PostgreSQL 数据、Milvus 索引和原始文件分别持久化。

## PostgreSQL 独立服务

服务器在项目根目录保留独立的 postgres.password，权限 600，归容器 postgres 用户对应的 UID 所有。务必保留原凭据与 ritrova_postgres-data 卷。现有服务器的 compose.override.yaml 保留原端口和 Web 构建方式。

```bash
docker compose -f compose.yaml -f compose.override.yaml -f deploy/postgres/compose.yaml up -d --no-deps --wait postgres
```

内网地址为 postgres:5432，库名 ritrova。已建表至 0001，应用账号 ritrova_app 的独立密钥保存在服务器 postgres-app.password，未挂载到上传服务。维护其他服务时保留上述配置组合，避免误清理数据库容器。

## 将上传服务切换到 PostgreSQL

仅在 PostgreSQL 的 0001 结构、业务账号及独立密码文件就绪后启用。保留 SQLite 文件和原件。先停止 Web 及旧 RAG，备份 rag-data 与 PostgreSQL。以下命令在仓库根目录执行，使用包含新代码的 RAG 镜像。

```bash
export COMPOSE_FILE=compose.yaml:compose.override.yaml:deploy/postgres/compose.yaml:deploy/postgres/rag.yaml
docker compose run --rm --no-deps -T -v "$PWD/scripts/migration:/app/scripts/migration:ro" rag python -m scripts.migration.sqlite_to_postgres
```

重复执行，核对源库和目标库的文档、版本、任务 ID、账号与文件大小。确认无差异后把同一 COMPOSE_FILE 保存至服务器 .env，启动 RAG，验证通过后开放 Web。应用账号密码保存在 postgres-app.password，禁止提交。新库开始写入后不可直接切回 SQLite，必须先停写并对账。

本地默认继续使用 SQLite。显式设置 RITROVA_STORAGE=postgres、RITROVA_PG_HOST、RITROVA_PG_PORT 和 RITROVA_PG_PASSWORD_FILE 可切换到完成迁移的开发库。账号在迁移时同步，新增账号需先写入 users。
