"""初始化 SQLite 表，并为文件上传提供事务写入。"""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path


class DatabaseWriteError(RuntimeError):
    """SQLite 无法登记上传文档或提交导入任务。"""


def initialize_database(database: Path) -> None:
    """创建缺失的文档与导入任务表，保留已有记录。"""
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


@contextmanager
def register_pending_import(
    database: Path,
    *,
    document_id: str,
    owner_id: str,
    filename: str,
    relative_path: str,
    size_bytes: int,
    job_id: str,
) -> Iterator[None]:
    """写入文档和待导入任务，等调用方完成原件落盘后再提交事务。"""
    try:
        with closing(sqlite3.connect(database)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                connection.execute(
                    "INSERT INTO documents (id, owner_id, filename, relative_path, size_bytes) VALUES (?, ?, ?, ?, ?)",
                    (document_id, owner_id, filename, relative_path, size_bytes),
                )
                connection.execute(
                    "INSERT INTO import_jobs (id, document_id, status) VALUES (?, ?, 'pending')",
                    (job_id, document_id),
                )
                yield
    except sqlite3.Error as error:
        raise DatabaseWriteError("Could not register the document and import job") from error
