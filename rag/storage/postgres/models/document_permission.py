"""显式授予的只读权限的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class DocumentPermission(Base):
    """显式授予的只读权限。"""

    __tablename__ = "document_permissions"
    document_id = col(sa.ForeignKey("documents.id"), primary_key=True)
    user_id = col(sa.ForeignKey("users.id"), primary_key=True)
    access_level = col(sa.Text, nullable=False)
    created_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    __table_args__ = (
        sa.CheckConstraint("access_level = 'read'"),
        sa.Index("ix_user_documents", user_id, document_id),
    )
