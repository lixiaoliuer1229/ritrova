"""同步已配置的账号，不覆盖已有的停用状态。"""

from sqlalchemy.dialects.postgresql import insert
from ..models import User


async def ensure_user(session, owner):
    """仅新增缺失的账号，不存储认证密钥。"""
    await session.execute(insert(User).values(id=owner).on_conflict_do_nothing())


async def active_user(session, owner):
    """锁定账号直至上传事务完成，拒绝缺失或已停用的账号。"""
    user = await session.get(User, owner, with_for_update={"read": True})
    return user is not None and user.is_active
