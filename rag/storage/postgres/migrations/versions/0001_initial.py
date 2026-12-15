"""数据库迁移：initial。"""

from alembic import op
import sqlalchemy as sa

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    """应用本版本结构变更。"""
    op.create_table('users',
    sa.Column('id', sa.String(length=64), nullable=False),
    sa.Column('is_active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('documents',
    sa.Column('id', sa.Text(), nullable=False),
    sa.Column('owner_id', sa.String(length=64), nullable=False),
    sa.Column('current_version', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_active_documents', 'documents', ['owner_id', sa.literal_column('created_at DESC'), 'id'], unique=False, postgresql_where=sa.text('deleted_at IS NULL'))
    op.create_table('document_permissions',
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('user_id', sa.String(length=64), nullable=False),
    sa.Column('access_level', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("access_level = 'read'"),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('document_id', 'user_id')
    )
    op.create_index('ix_user_documents', 'document_permissions', ['user_id', 'document_id'], unique=False)
    op.create_table('document_versions',
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('filename', sa.Text(), nullable=False),
    sa.Column('relative_path', sa.Text(), nullable=False),
    sa.Column('size_bytes', sa.BigInteger(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('indexed_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('version > 0 AND size_bytes > 0'),
    sa.ForeignKeyConstraint(['document_id'], ['documents.id'], ),
    sa.PrimaryKeyConstraint('document_id', 'version'),
    sa.UniqueConstraint('relative_path')
    )
    # 双向引用需在版本表存在后创建。
    op.create_foreign_key("fk_current_version", "documents", "document_versions",
                          ["id", "current_version"], ["document_id", "version"])
    op.create_table('document_chunks',
    sa.Column('id', sa.Text(), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('ordinal', sa.Integer(), nullable=False),
    sa.Column('body', sa.Text(), nullable=False),
    sa.Column('page_number', sa.Integer(), nullable=True),
    sa.Column('section_path', sa.Text(), nullable=True),
    sa.CheckConstraint("num_nonnulls(page_number, section_path) = 1 AND page_number > 0 AND section_path ~ '[^[:space:]]'"),
    sa.CheckConstraint("ordinal >= 0 AND body ~ '[^[:space:]]'"),
    sa.ForeignKeyConstraint(['document_id', 'version'], ['document_versions.document_id', 'document_versions.version'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('document_id', 'version', 'ordinal')
    )
    op.create_table('import_jobs',
    sa.Column('id', sa.Text(), nullable=False),
    sa.Column('document_id', sa.Text(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('status', sa.Text(), nullable=False),
    sa.Column('attempts', sa.Integer(), server_default='0', nullable=False),
    sa.Column('error_message', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('lease_until', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("attempts >= 0 AND status IN ('pending','running','succeeded','failed')"),
    sa.ForeignKeyConstraint(['document_id', 'version'], ['document_versions.document_id', 'document_versions.version'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('document_id', 'version')
    )
    op.create_index('ix_pending_jobs', 'import_jobs', ['created_at', 'id'], unique=False, postgresql_where=sa.text("status = 'pending'"))
    op.create_index('ix_running_jobs', 'import_jobs', ['lease_until'], unique=False, postgresql_where=sa.text("status = 'running'"))


def downgrade():
    """回退本版本，执行前必须确认备份。"""
    op.drop_index('ix_running_jobs', table_name='import_jobs', postgresql_where=sa.text("status = 'running'"))
    op.drop_index('ix_pending_jobs', table_name='import_jobs', postgresql_where=sa.text("status = 'pending'"))
    op.drop_table('import_jobs')
    op.drop_table('document_chunks')
    op.drop_constraint("fk_current_version", "documents", type_="foreignkey")
    op.drop_table('document_versions')
    op.drop_index('ix_user_documents', table_name='document_permissions')
    op.drop_table('document_permissions')
    op.drop_index('ix_active_documents', table_name='documents', postgresql_where=sa.text('deleted_at IS NULL'))
    op.drop_table('documents')
    op.drop_table('users')
