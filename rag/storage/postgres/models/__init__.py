"""导入所有映射以注册完整的业务表元数据。"""

from .base import Base
from .user import User
from .document import Document
from .document_version import DocumentVersion
from .document_chunk import DocumentChunk
from .document_permission import DocumentPermission
from .import_job import ImportJob
