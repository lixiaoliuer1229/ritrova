"""不可变原件版本的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class DocumentVersion(Base):
    """不可变原件版本。"""

    __tablename__ = "document_versions"
    document_id = col(sa.ForeignKey("documents.id"), primary_key=True)
    version = col(sa.Integer, primary_key=True)
    filename = col(sa.Text, nullable=False)
    relative_path = col(sa.Text, nullable=False, unique=True)
    size_bytes = col(sa.BigInteger, nullable=False)
    created_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    indexed_at = col(sa.DateTime(timezone=True))
    __table_args__ = (
        sa.CheckConstraint("version > 0 AND size_bytes > 0"),
    )
