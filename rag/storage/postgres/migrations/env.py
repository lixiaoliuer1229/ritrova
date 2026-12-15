"""通过异步连接迁移，或离线输出可审查的 PostgreSQL SQL。"""

import asyncio
from alembic import context
from rag.storage.postgres.connection import create_engine
from rag.storage.postgres.models import Base


def migrate(connection=None):
    """以注册的 ORM 元数据为基准，在一个迁移事务内执行。"""
    context.configure(connection=connection, dialect_name="postgresql",
                      target_metadata=Base.metadata, literal_binds=connection is None)
    with context.begin_transaction():
        context.run_migrations()


async def online():
    """仅在线模式读取数据库凭据，退出时关闭专用连接池。"""
    engine = create_engine()
    try:
        async with engine.connect() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    migrate()
else:
    asyncio.run(online())
