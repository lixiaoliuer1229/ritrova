# Ritrova

**回页 · 基于 RAG 与 Agent 编排的个人知识库**

Ritrova 是一个面向个人笔记和生活档案的知识库项目。项目计划支持导入 Markdown 和 PDF，通过自然语言问答找到答案并定位到原文件、Markdown 章节或 PDF 页码。Obsidian 笔记可作为普通 Markdown 文件导入。

当前已实现 PDF 上传和任务登记。首版由 Web 前端、RAG 服务和 Agent 服务组成。两个后端服务使用 Python，可以独立构建和部署。

## 本地启动

在项目根目录执行以下命令（macOS 或 Linux，Python 3.10 及以上）。前两行只需在首次设置或依赖变化时执行。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r tests/requirements.txt
./scripts/development/start.sh
```

打开[上传页](http://127.0.0.1:3000/)或[接口文档](http://127.0.0.1:8000/docs)。按 Ctrl+C 或在另一个终端运行 `./scripts/development/stop.sh` 停止。脚本固定使用开发配置。如果已从 PyCharm 启动后端，请先停止该进程，或按[本地开发指南](docs/development/local.md)只启动前端。

## 项目导航

- [目录与服务边界](docs/architecture/overview.md) · [技术决策](docs/decisions/README.md)
- [上传 API](docs/api/upload.md) · [数据存储](docs/database/storage.md)
- [部署与升级](docs/deployment/compose.md) · [开发计划](docs/development-plan.md) · [开发日志](docs/development-log.md)

## 首版试用

首版采用邀请制。受邀用户登录后，可管理并查询自己的资料。

首版验收场景是跨文件整理行程。Agent 从机票、酒店确认单和行程笔记中汇总航班、住宿和日期。每项结果附文件名及对应的 PDF 页码或 Markdown 章节，资料不足的项目在结果中标出。

## 开发路线

1. **RAG 服务。** 将现有 SQLite 文档和导入任务迁到 PostgreSQL，保留原文件、文档 ID 和任务 ID。接通带文本层的 PDF 和 Markdown，用 Milvus 建立向量索引，完成问答与原文引用。
2. **邀请试用。** 接入 Web 前端和独立的 Agent 服务，完成邀请登录、按用户隔离资料和跨文件行程整理，通过 Docker Compose 部署应用服务和存储依赖。
3. **移动端 App。** Web 版稳定后，考虑将问答和原文查看做成移动端 App，复用后端 API，并评估上架发布。

具体任务和验收标准见[开发计划](docs/development-plan.md)，已完成的工作、验证结果和待解决的问题见[开发日志](docs/development-log.md)。

*Ritrova* 取自意大利语 *ritrovare*，意为「重新找到」。
