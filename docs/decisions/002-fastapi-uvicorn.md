# FastAPI 与 Uvicorn

RAG 已使用 Uvicorn 运行 FastAPI，后续 Agent 沿用。首版不额外引入 Gunicorn，避免重复管理进程。按并发和内存压测结果决定进程数。
