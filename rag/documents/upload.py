import logging
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from pydantic import BaseModel


LOGGER = logging.getLogger(__name__)


class UploadedDocument(BaseModel):
    document_id: str
    job_id: str
    status: Literal["pending"]
    filename: str
    user_id: str


def store_document(
    upload: UploadFile,
    owner: str,
    *,
    data_dir: Path,
    database: Path,
    max_file_bytes: int,
    max_size_message: str,
) -> UploadedDocument:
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
