"""单版本可重试的导入任务的 PostgreSQL 映射。"""

import sqlalchemy as sa
from sqlalchemy.orm import mapped_column as col
from .base import Base


class ImportJob(Base):
    """单版本可重试的导入任务。"""

    __tablename__ = "import_jobs"
    id = col(sa.Text, primary_key=True)
    document_id = col(sa.Text, nullable=False)
    version = col(sa.Integer, nullable=False)
    status = col(sa.Text, nullable=False)
    attempts = col(sa.Integer, nullable=False, server_default="0")
    error_message = col(sa.Text)
    created_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    updated_at = col(sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    lease_until = col(sa.DateTime(timezone=True))
    __table_args__ = (
        sa.ForeignKeyConstraint(["document_id", "version"], ["document_versions.document_id", "document_versions.version"]),
        sa.UniqueConstraint("document_id", "version"),
        sa.CheckConstraint("attempts >= 0 AND status IN ('pending','running','succeeded','failed')"),
        sa.Index("ix_pending_jobs", created_at, id, postgresql_where=status == "pending"),
        sa.Index("ix_running_jobs", lease_until, postgresql_where=status == "running"),
    )
