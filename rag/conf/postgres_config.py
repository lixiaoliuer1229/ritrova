"""从环境和独立凭据文件读取 PostgreSQL 连接配置。"""

import os
from pathlib import Path
from sqlalchemy import URL


def database_url() -> URL:
    """显式指定主机和凭据路径，避免迁移误连默认数据库。"""
    password = Path(os.environ["RITROVA_PG_PASSWORD_FILE"]).read_text().strip()
    if not password:
        raise ValueError("数据库密码不能为空")
    return URL.create("postgresql+asyncpg", username=os.getenv("RITROVA_PG_USER", "ritrova_app"),
                      password=password, host=os.environ["RITROVA_PG_HOST"],
                      port=int(os.getenv("RITROVA_PG_PORT", "5432")), database="ritrova")
