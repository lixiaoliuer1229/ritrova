"""集中提供 RAG 环境配置，导入模块时不读取密钥或创建目录。"""

from .env_config import load_settings

__all__ = ["load_settings"]
