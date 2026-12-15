"""验证 PDF 并协调原件落盘、文档登记和导入任务创建。"""

import logging
from functools import partial

from anyio import from_thread
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine
from rag.documents.service import register
from rag.storage.postgres.transaction import transaction
from rag.storage.postgres.dao.user_dao import active_user
import os
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from pydantic import BaseModel

from rag.storage.sqlite.database import DatabaseWriteError, register_pending_import


LOGGER = logging.getLogger(__name__)


# 描述上传成功后返回的文档和待导入任务。
class UploadedDocument(BaseModel):
    document_id: str
    job_id: str
    status: Literal["pending"]
    filename: str
    user_id: str


async def publish_postgres(engine, staging, destination, fields):
    """在 API 事件循环内写库，提交不确定时保留已发布原件供核对。"""
    async with transaction(engine) as session:
        if not await active_user(session, fields["owner_id"]):
            raise HTTPException(403, "账号不可用。")
        await register(session, **fields)
        staging.replace(destination)


def store_document(
    upload: UploadFile,
    owner: str,
    *,
    data_dir: Path,
    database: Path | AsyncEngine,
    max_file_bytes: int,
    max_size_message: str,
) -> UploadedDocument:
    """保存已认证用户的 PDF，并在原件就绪后提交数据库记录。"""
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
        fields = dict(
            document_id=document_id,
            owner_id=owner,
            filename=filename,
            relative_path=relative_path.as_posix(),
            size_bytes=size,
            job_id=job_id,
        )
        if isinstance(database, AsyncEngine):
            # 文件复制在线程池中完成，异步连接必须在创建它的事件循环中使用。
            from_thread.run(partial(publish_postgres, database, staging_path, destination, fields))
        else:
            with register_pending_import(database, **fields):
                staging_path.replace(destination)
                published = True
    except (OSError, DatabaseWriteError, SQLAlchemyError, TimeoutError) as error:
        if published:
            destination.unlink(missing_ok=True)
        LOGGER.exception("Could not store document %s", document_id)
        raise HTTPException(500, "文件保存失败，请稍后重试。") from error
    finally:
        if staging_path is not None:
            staging_path.unlink(missing_ok=True)

    return UploadedDocument(document_id=document_id, job_id=job_id, status="pending",
                            filename=filename, user_id=owner)
