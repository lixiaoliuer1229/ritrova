"""账号，凭据独立保存的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class User(Base):
    """账号，凭据独立保存。"""

    __tablename__ = "users"
    id = col(sa.String(64), primary_key=True)
    is_active = col(sa.Boolean, nullable=False, server_default=sa.true())
    created_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
