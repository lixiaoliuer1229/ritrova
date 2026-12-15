"""所有业务表共享的 ORM 元数据。"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """供 Alembic 比对数据库与模型定义。"""
