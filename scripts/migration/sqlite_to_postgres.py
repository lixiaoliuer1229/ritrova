"""停写后运行。只读 SQLite 和原件，目标库整批提交，冲突时整批回滚。"""

import asyncio
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from rag.conf import load_settings
from rag.documents.service import register
from rag.storage.postgres.connection import create_engine
from rag.storage.postgres.dao.user_dao import ensure_user
from rag.storage.postgres.transaction import transaction


def utc(value):
    """旧库 CURRENT_TIMESTAMP 保存无时区的 UTC 时间。"""
    return datetime.fromisoformat(value).replace(tzinfo=timezone.utc)


async def migrate(engine, settings):
    """验证一文档一任务、原件归属和大小，保留 ID 与相对路径。"""
    root = settings.storage.data_dir.resolve()
    uri = (root / "ritrova.sqlite3").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        if db.execute("SELECT 1 FROM import_jobs j LEFT JOIN documents d ON d.id=j.document_id WHERE d.id IS NULL").fetchone():
            raise ValueError("存在孤立任务")
        rows = db.execute("""SELECT d.*, j.id AS job_id, j.status, j.created_at AS queued
                             FROM documents d LEFT JOIN import_jobs j ON d.id=j.document_id""")
        seen = set()
        async with transaction(engine) as session:
            for owner in settings.users:
                await ensure_user(session, owner)
            for row in rows:
                doc, owner = row["id"], row["owner_id"]
                if owner not in settings.users or not row["job_id"] or doc in seen:
                    raise ValueError("账号或任务对应关系异常")
                seen.add(doc)
                path = root / row["relative_path"]
                if (row["relative_path"] != f"uploads/{owner}/{doc}.pdf" or Path(doc).name != doc
                        or path.resolve() != path or path.stat().st_size != row["size_bytes"]):
                    raise ValueError("原件路径或大小异常")
                await register(session, document_id=doc, owner_id=owner, job_id=row["job_id"],
                               relative_path=row["relative_path"], size_bytes=row["size_bytes"],
                               filename=row["filename"], version=row["version"], status=row["status"],
                               created=utc(row["created_at"]), queued=utc(row["queued"]))
    return len(seen)


async def main():
    """读取指定环境的配置，输出核对数量并释放连接。"""
    engine = create_engine()
    try:
        print("Verified documents:", await migrate(engine, load_settings()))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
