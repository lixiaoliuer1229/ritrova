"""配置并启动 RAG API，管理鉴权和上传路由。"""

import os
import sys
from pathlib import Path

# PyCharm 直接运行文件时，先用项目环境启动 Uvicorn，再由它按包名导入应用。
# Docker 和模块导入不经过此分支。
if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    python = root / ".venv" / "bin" / "python"
    interpreter = str(python) if python.is_file() else sys.executable
    os.execv(interpreter, [
        interpreter, "-m", "uvicorn", "rag.app:create_app", "--factory",
        "--app-dir", str(root), "--host", "127.0.0.1", "--port", "8000",
    ])

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from sqlalchemy import text
from rag.documents.routes import install_routes
from rag.storage.postgres.connection import create_engine
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.body_limit import RequestBodyLimitMiddleware

from rag.conf import load_settings
from rag.storage.sqlite.database import initialize_database




# 提供上传限制和仅本地环境可见的演示用户。
class UploadSettings(BaseModel):
    max_file_mib: int
    demo_users: dict[str, str]


def create_app(config_file=None):
    """从指定配置构建应用，并初始化当前环境的数据库。"""
    settings = load_settings(config_file)
    max_file_mib = settings.storage.max_file_mib
    users = settings.users
    data_dir = settings.storage.data_dir
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    backend = os.getenv("RITROVA_STORAGE", "sqlite")
    if backend not in {"sqlite", "postgres"}:
        raise ValueError("未知存储类型")
    engine = create_engine() if backend == "postgres" else None
    database = engine if engine is not None else data_dir / "ritrova.sqlite3"
    if engine is None:
        initialize_database(database)

    @asynccontextmanager
    async def lifespan(app):
        """启动时验证 PostgreSQL 表可读，连接失败禁止回退 SQLite。"""
        try:
            if engine is not None:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT id FROM import_jobs LIMIT 0"))
            yield
        finally:
            if engine is not None:
                await engine.dispose()

    max_file_bytes = max_file_mib * 1024 * 1024
    max_size_message = f"文件大小不能超过 {max_file_mib} MB。"
    app = FastAPI(title="Ritrova RAG API", lifespan=lifespan)
    app.add_middleware(RequestBodyLimitMiddleware, max_body_size=max_file_bytes + 64 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.web_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/upload-settings")
    async def upload_settings(response: Response) -> UploadSettings:
        # 演示用户只在本地提供，响应中可能包含本地测试密钥。
        response.headers["Cache-Control"] = "no-store"
        return UploadSettings(max_file_mib=max_file_mib, demo_users=users if settings.environment == "development" else {})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException):
        """按前端约定返回错误消息并传递原有响应头。"""
        message = max_size_message if error.status_code == 413 else error.detail
        return JSONResponse({"error": message}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        """为上传表单保留专用提示，其余请求使用默认校验响应。"""
        if request.scope.get("endpoint") is upload_document:
            return JSONResponse({"error": "请选择一个 PDF 文件。"}, status_code=400)
        return await request_validation_exception_handler(request, error)

    upload_document = install_routes(app, users, database, data_dir, max_file_bytes, max_size_message)
    return app
