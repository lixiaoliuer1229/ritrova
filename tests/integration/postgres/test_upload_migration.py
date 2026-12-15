"""在独立测试账号下验证 SQLite 重放、上传与发布失败回滚。"""

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import yaml
from fastapi.testclient import TestClient
from sqlalchemy import text

from rag.app import create_app
from rag.conf import load_settings
from rag.storage.postgres.connection import create_engine
from scripts.migration.sqlite_to_postgres import migrate


@unittest.skipUnless(os.getenv("RITROVA_PG_HOST") == "127.0.0.1" and
                     os.getenv("RITROVA_TEST_POSTGRES") == "1", "需要独立本地测试库")
class MigrationTest(unittest.TestCase):
    """每次使用唯一账号，清理范围限制为本次测试数据。"""

    def test_upload_and_replay(self):
        """核对新旧文档、任务 ID、持久化内容和发布失败的事务回滚。"""
        owner = uuid4().hex
        pdf = b"%PDF-1.4\n%%EOF\n"
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, RITROVA_ENV="testing"):
            path = Path(folder) / "test.yaml"
            path.write_text(yaml.safe_dump(dict(environment="testing", web_origins=[],
                            storage=dict(data_dir=folder, max_file_mib=1), users={owner: "test"})))
            settings = load_settings(path)

            def upload(client):
                """以本次测试账号提交 PDF。"""
                return client.post("/documents", headers={"Authorization": "Bearer test"},
                                   files={"file": ("test.pdf", pdf, "application/pdf")})

            async def check(replay=False):
                """按测试账号读取上传结果并在结束后清理临时记录。"""
                engine = create_engine()
                try:
                    if replay:
                        for _ in range(2):
                            self.assertEqual(await migrate(engine, settings), 1)
                        return
                    async with engine.begin() as conn:
                        params = {"owner": owner}
                        rows = (await conn.execute(text("""SELECT d.id,j.id,v.relative_path FROM documents d
                            JOIN document_versions v ON d.id=v.document_id
                            JOIN import_jobs j USING(document_id, version)
                            WHERE owner_id=:owner AND j.status='pending'"""), params)).all()
                        for table in ("import_jobs", "document_versions"):
                            await conn.execute(text(f"DELETE FROM {table} WHERE document_id IN "
                                "(SELECT id FROM documents WHERE owner_id=:owner)"), params)
                        await conn.execute(text("DELETE FROM documents WHERE owner_id=:owner"), params)
                        await conn.execute(text("DELETE FROM users WHERE id=:owner"), params)
                        return rows
                finally:
                    await engine.dispose()

            os.environ["RITROVA_STORAGE"] = "sqlite"
            with TestClient(create_app(path)) as client:
                old = upload(client).json()
            asyncio.run(check(True))
            os.environ["RITROVA_STORAGE"] = "postgres"
            with TestClient(create_app(path)) as client:
                new = upload(client).json()
                with patch.object(Path, "replace", side_effect=OSError("test")), self.assertLogs("rag.documents.upload"):
                    self.assertEqual(upload(client).status_code, 500)
            rows = asyncio.run(check())
            self.assertEqual({(d, j) for d, j, _ in rows},
                             {(r["document_id"], r["job_id"]) for r in (old, new)})
            for _, _, relative in rows:
                self.assertEqual((Path(folder) / relative).read_bytes(), pdf)
