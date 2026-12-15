"""创建进程内复用的异步引擎，由调用方在退出时释放。"""

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from rag.conf.postgres_config import database_url


def create_engine() -> AsyncEngine:
    """每个进程最多使用三个连接，避免耗尽小型实例的连接预算。"""
    return create_async_engine(database_url(), pool_size=2, max_overflow=1,
                               pool_pre_ping=True, hide_parameters=True)
