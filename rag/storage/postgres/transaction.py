"""业务层控制事务，DAO 只使用传入的会话。"""

from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import AsyncSession


@asynccontextmanager
async def transaction(engine):
    """成功提交，异常回滚，退出后释放会话和连接。"""
    async with AsyncSession(engine, expire_on_commit=False) as session:
        async with session.begin():
            yield session
