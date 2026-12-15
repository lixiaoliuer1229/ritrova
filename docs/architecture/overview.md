# 目录与服务边界

| 目录 | 维护内容 |
| --- | --- |
| web/ | 上传页、公开 API 地址和前端镜像，后续迁移 React |
| rag/ | FastAPI 入口、环境配置、文档业务和存储访问 |
| agent/ | [智能体服务骨架](../../agent/README.md)，尚未启用 |
| .github/workflows/ | 预留 GitHub Actions 工作流目录 |
| tests/integration/documents/ | 上传、权限、环境与事务回滚验证 |
| deploy/ | nginx/web.conf 管理代理，production/ 存放部署覆盖文件。根目录 compose.yaml 统一编排 |
| scripts/development/ | start.sh 和 stop.sh 调用 local.py，使用项目文件锁管理本次启动的服务 |
| docs/ | 开发计划、日志、接口、存储、架构、部署与决策记录 |

## 预留目录

空目录通过 `.gitkeep` 纳入版本管理。加入实际文件后可移除同目录的占位文件。仅有注释的模块尚未接入应用。当前 Compose 仍只启动 Web 和 RAG。

- `web/src/` 为 React 预留 api、components、pages 和 hooks。现有上传页继续使用 static。
- `rag/workers/` 预留任务入口、调度和后台任务，后续复用 RAG 镜像。解析切分归 ingestion，召回排序归 retrieval，引用问答归 qa。
- `rag/storage/` 按 postgres、milvus、files 分离访问逻辑。上传原型仍使用 sqlite。
- `tests/` 下的 unit、integration、e2e 和 fixtures 分别用于单元测试、集成测试、端到端测试和脱敏样例。
- `scripts/` 中预留 migration、backup 和 maintenance。`deploy/` 中预留 postgres、milvus 和开发、测试环境配置。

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
