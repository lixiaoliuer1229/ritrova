"""文档归属和已激活版本的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class Document(Base):
    """文档归属和已激活版本。"""

    __tablename__ = "documents"
    id = col(sa.Text, primary_key=True)
    owner_id = col(sa.ForeignKey("users.id"), nullable=False)
    current_version = col(sa.Integer)
    created_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    deleted_at = col(sa.DateTime(timezone=True))
    __table_args__ = (
        sa.ForeignKeyConstraint(["id", "current_version"], ["document_versions.document_id", "document_versions.version"], name="fk_current_version", use_alter=True),
        sa.Index("ix_active_documents", owner_id, created_at.desc(), id, postgresql_where=deleted_at.is_(None)),
    )
