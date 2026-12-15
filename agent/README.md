# Agent 服务（规划中）

当前只预留目录和文件，尚无可启动应用，未加入 Compose。后续由 app.py 注册业务路由，使用 FastAPI 和 Uvicorn。

| 目录 | 职责 |
| --- | --- |
| conf | 按环境加载配置，生产凭据由外部注入 |
| workflows | 编排行程整理和资料总结任务 |
| tools | 对工作流提供搜索、列举文档和读取原文的能力 |
| clients | 封装 RAG API 和模型调用，向 RAG 传递发起用户的身份 |
| prompts | 管理任务提示词模板 |

所有资料访问都通过 RAG API。Agent 不直接访问文档库、向量库或原文件目录。
