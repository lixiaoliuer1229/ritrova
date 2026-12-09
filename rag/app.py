import configparser
import logging
import os
import re
import sqlite3
from contextlib import closing
from hmac import compare_digest
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
from uuid import uuid4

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


ROOT = Path(__file__).resolve().parent.parent
LOGGER = logging.getLogger(__name__)
BEARER = HTTPBearer(auto_error=False)


class UploadSettings(BaseModel):
    max_file_mib: int
    demo_users: dict[str, str]


class UploadedDocument(BaseModel):
    document_id: str
    job_id: str
    status: Literal["pending"]
    filename: str
    user_id: str


def create_app(config_file=None):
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
    with closing(sqlite3.connect(database)) as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                relative_path TEXT NOT NULL UNIQUE,
                size_bytes INTEGER NOT NULL,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS import_jobs (
                id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL REFERENCES documents(id),
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
        """)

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
        response.headers["Cache-Control"] = "no-store"
        return UploadSettings(max_file_mib=max_file_mib, demo_users=users if profile == "local" else {})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException):
        message = max_size_message if error.status_code == 413 else error.detail
        return JSONResponse({"error": message}, status_code=error.status_code, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        if request.scope.get("endpoint") is upload_document:
            return JSONResponse({"error": "请选择一个 PDF 文件。"}, status_code=400)
        return await request_validation_exception_handler(request, error)

    async def authenticated_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
    ) -> str:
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
        form = await request.form()
        if not file.filename or sum(isinstance(value, FormUploadFile) for _, value in form.multi_items()) != 1:
            raise HTTPException(400, "请选择一个 PDF 文件。")

        return await run_in_threadpool(store_document, file, owner)

    def store_document(upload: UploadFile, owner: str) -> UploadedDocument:
        filename = upload.filename.replace("\\", "/").rsplit("/", 1)[-1]
        size = upload.file.seek(0, os.SEEK_END)
        upload.file.seek(0)
        if size == 0:
            raise HTTPException(400, "文件是空的，请重新选择。")
        if size > max_file_bytes:
            raise HTTPException(413, max_size_message)
        if not filename.lower().endswith(".pdf") or upload.file.read(5) != b"%PDF-":
            raise HTTPException(415, "请选择有效的 PDF 文件。")
        upload.file.seek(0)

        document_id, job_id = uuid4().hex, uuid4().hex
        relative_path = Path("uploads", owner, f"{document_id}.pdf")
        destination = data_dir / relative_path
        staging_path = None
        published = False
        try:
            destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=destination.parent, delete=False) as staging:
                staging_path = Path(staging.name)
                copyfileobj(upload.file, staging)
            with closing(sqlite3.connect(database)) as connection:
                connection.execute("PRAGMA foreign_keys = ON")
                with connection:
                    connection.execute(
                        "INSERT INTO documents (id, owner_id, filename, relative_path, size_bytes) VALUES (?, ?, ?, ?, ?)",
                        (document_id, owner, filename, relative_path.as_posix(), size),
                    )
                    connection.execute(
                        "INSERT INTO import_jobs (id, document_id, status) VALUES (?, ?, 'pending')",
                        (job_id, document_id),
                    )
                    staging_path.replace(destination)
                    published = True
        except (OSError, sqlite3.Error) as error:
            if published:
                destination.unlink(missing_ok=True)
            LOGGER.exception("Could not store document %s", document_id)
            raise HTTPException(500, "文件保存失败，请稍后重试。") from error
        finally:
            if staging_path is not None:
                staging_path.unlink(missing_ok=True)

        return UploadedDocument(document_id=document_id, job_id=job_id, status="pending",
                                filename=filename, user_id=owner)

    return app
