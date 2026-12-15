"""按页或章节定位的片段的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class DocumentChunk(Base):
    """按页或章节定位的片段。"""

    __tablename__ = "document_chunks"
    id = col(sa.Text, primary_key=True)
    document_id = col(sa.Text, nullable=False)
    version = col(sa.Integer, nullable=False)
    ordinal = col(sa.Integer, nullable=False)
    body = col(sa.Text, nullable=False)
    page_number = col(sa.Integer)
    section_path = col(sa.Text)
    __table_args__ = (
        sa.ForeignKeyConstraint(["document_id", "version"], ["document_versions.document_id", "document_versions.version"]),
        sa.UniqueConstraint("document_id", "version", "ordinal"),
        sa.CheckConstraint("ordinal >= 0 AND body ~ '[^[:space:]]'"),
        sa.CheckConstraint("num_nonnulls(page_number, section_path) = 1 AND page_number > 0 AND section_path ~ '[^[:space:]]'"),
    )
