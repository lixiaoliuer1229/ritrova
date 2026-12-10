"""配置并启动 RAG API，管理鉴权和上传路由。"""

import configparser
import os
import re
from hmac import compare_digest
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from starlette.datastructures import UploadFile as FormUploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.body_limit import RequestBodyLimitMiddleware

from rag.documents.upload import UploadedDocument, store_document
from rag.storage.sqlite.database import initialize_database


ROOT = Path(__file__).resolve().parent.parent
BEARER = HTTPBearer(auto_error=False)


# 提供上传限制和仅本地环境可见的演示用户。
class UploadSettings(BaseModel):
    max_file_mib: int
    demo_users: dict[str, str]


def create_app(config_file=None):
    """从指定配置构建应用，并初始化当前环境的数据库。"""
    config_path = Path(config_file or os.environ.get("RITROVA_CONFIG") or ROOT / "config.ini").resolve()
    settings = configparser.ConfigParser(interpolation=None)
    settings.optionxform = str
    with config_path.open(encoding="utf-8") as config:
        settings.read_file(config)

    profile = settings["app"]["profile"]
    if profile not in {"local", "server"}:
        raise ValueError("profile 必须是 local 或 server")
    max_file_mib = settings["app"].getint("max_file_mib")
    if max_file_mib < 1:
        raise ValueError("max_file_mib 必须是正整数")

    users = dict(settings[f"{profile}.users"])
    if not users or any(not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", user) for user in users):
        raise ValueError(f"请在 [{profile}.users] 配置用户，用户 ID 只能使用小写字母、数字、连字符和下划线")
    minimum_length = 32 if profile == "server" else 1
    if len(set(users.values())) != len(users) or any(
        not re.fullmatch(r"[A-Za-z0-9_-]+", token) or len(token) < minimum_length
        for token in users.values()
    ):
        raise ValueError(f"[{profile}.users] 的密钥必须互不相同，长度至少为 {minimum_length} 个字符，可使用字母、数字、连字符和下划线")

    data_dir = (config_path.parent / settings[profile]["data_dir"]).resolve()
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    database = data_dir / "ritrova.sqlite3"
    initialize_database(database)

    max_file_bytes = max_file_mib * 1024 * 1024
    max_size_message = f"文件大小不能超过 {max_file_mib} MB。"
    local_origins = "http://127.0.0.1:3000, http://localhost:3000"
    web_origins = settings[profile].get("web_origins", local_origins if profile == "local" else "")
    app = FastAPI(title="Ritrova RAG API")
    app.add_middleware(RequestBodyLimitMiddleware, max_body_size=max_file_bytes + 64 * 1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in web_origins.split(",") if origin.strip()],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.get("/upload-settings")
    async def upload_settings(response: Response) -> UploadSettings:
        # 演示用户只在本地提供，响应中可能包含本地测试密钥。
        response.headers["Cache-Control"] = "no-store"
        return UploadSettings(max_file_mib=max_file_mib, demo_users=users if profile == "local" else {})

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

    async def authenticated_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
    ) -> str:
        """验证 Bearer 密钥并返回后端认定的文档所有者。"""
        if credentials:
            token = credentials.credentials.encode()
            for user, secret in users.items():
                if compare_digest(secret.encode(), token):
                    return user
        raise HTTPException(401, "请输入有效的上传密钥。", headers={"WWW-Authenticate": "Bearer"})

    @app.post("/documents", status_code=201, responses={
        400: {"description": "缺少文件或上传格式无效"},
        401: {"description": "上传密钥无效"},
        413: {"description": "文件超出大小上限"},
        415: {"description": "文件类型无效"},
    })
    async def upload_document(
        request: Request,
        file: Annotated[UploadFile, File(description="单个 PDF 文件")],
        owner: Annotated[str, Depends(authenticated_user)],
    ) -> UploadedDocument:
        # 确认表单只包含一个文件，再把同步文件和数据库操作交给线程池。
        form = await request.form()
        if not file.filename or sum(isinstance(value, FormUploadFile) for _, value in form.multi_items()) != 1:
            raise HTTPException(400, "请选择一个 PDF 文件。")

        return await run_in_threadpool(
            store_document,
            file,
            owner,
            data_dir=data_dir,
            database=database,
            max_file_bytes=max_file_bytes,
            max_size_message=max_size_message,
        )

    return app
