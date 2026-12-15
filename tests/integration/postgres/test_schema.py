"""用本地测试库的应用账号验证权限、跨文档引用与回滚。"""

import os
import unittest
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from rag.storage.postgres.connection import create_engine
from rag.storage.postgres.models import Document, DocumentVersion, User
from rag.storage.postgres.transaction import transaction


@unittest.skipUnless(os.getenv("RITROVA_PG_HOST") == "127.0.0.1" and
                     os.getenv("RITROVA_TEST_POSTGRES") == "1", "需显式指定本地测试库")
class SchemaTest(unittest.IsolatedAsyncioTestCase):
    """仅写入随机测试记录，外键异常应回滚整个事务。"""

    async def test_version_and_rollback(self):
        """核对账号权限并拒绝激活另一份文档的版本。"""
        engine = create_engine()
        self.addAsyncCleanup(engine.dispose)
        owner, first, second = [uuid4().hex for _ in range(3)]
        with self.assertRaises(IntegrityError) as error:
            async with transaction(engine) as session:
                self.assertEqual(await session.scalar(text("SELECT current_user")), "ritrova_app")
                self.assertFalse(await session.scalar(text(
                    "SELECT has_schema_privilege('public','CREATE') OR "
                    "has_table_privilege('alembic_version','UPDATE')")))
                session.add(User(id=owner))
                await session.flush()
                doc = Document(id=first, owner_id=owner)
                session.add_all([doc, Document(id=second, owner_id=owner)])
                await session.flush()
                session.add(DocumentVersion(document_id=second, version=1, filename="test.pdf",
                                            relative_path=second, size_bytes=10))
                await session.flush()
                doc.current_version = 1
                await session.flush()
        self.assertIn("fk_current_version", str(error.exception))
        async with transaction(engine) as session:
            self.assertIsNone(await session.get(User, owner))
