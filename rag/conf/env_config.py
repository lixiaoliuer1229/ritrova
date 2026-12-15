"""根据 RITROVA_ENV 选择 YAML，隔离生产凭据和本地演示账号。"""

import os
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from .storage_config import StorageConfig

CONF = Path(__file__).resolve().parent
ROOT = CONF.parents[1]
Environment = Literal["development", "testing", "production"]
UserID = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
Token = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]+$")]


class Settings(BaseModel):
    """配置只接受已知字段，校验异常与对象摘要不显示密钥。"""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    environment: Environment
    storage: StorageConfig
    web_origins: list[str]
    users: dict[UserID, Token] = Field(min_length=1, repr=False)


def read_yaml(path: Path) -> dict:
    """读取映射文件，解析失败时只报告路径，避免输出凭据。"""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise ValueError(f"YAML 格式错误：{path}") from None
    if not isinstance(data, dict):
        raise ValueError(f"配置必须是键值映射：{path}")
    return data


def load_settings(config_file: Path | None = None) -> Settings:
    """按环境加载配置，测试可传入同环境文件。生产密钥只能来自独立文件。"""
    if "RITROVA_CONFIG" in os.environ:
        raise ValueError("旧版 RITROVA_CONFIG 已停用，请迁移至 RITROVA_ENV 和 YAML")
    env = TypeAdapter(Environment).validate_python(os.getenv("RITROVA_ENV", "development"))
    path = Path(config_file) if config_file else CONF / env / f"system-{env}.yaml"
    data = read_yaml(path)
    if data.get("environment") != env:
        raise ValueError("配置环境与 RITROVA_ENV 不一致")
    if env == "production":
        if "users" in data:
            raise ValueError("生产账号必须通过独立文件提供")
        data["users"] = read_yaml(Path(os.getenv("RITROVA_USERS_FILE", "/run/secrets/ritrova-users.yaml")))
    settings = Settings.model_validate(data)
    tokens = set(settings.users.values())
    if len(tokens) != len(settings.users) or (env == "production" and min(map(len, tokens)) < 32):
        raise ValueError("用户密钥必须唯一，生产密钥至少 32 个字符")
    settings.storage.data_dir = (ROOT / settings.storage.data_dir).resolve()
    return settings
