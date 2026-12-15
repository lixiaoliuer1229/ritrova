"""校验文件存储位置和单文件上传限制。"""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class StorageConfig(BaseModel):
    """相对存储路径由加载器按项目根目录解析。"""

    model_config = ConfigDict(extra="forbid")
    data_dir: Path
    max_file_mib: int = Field(strict=True, gt=0)
