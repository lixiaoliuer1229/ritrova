"""原件版本写入与历史数据核对。"""

from ..models import DocumentVersion


async def add(session, *, replay=False, **fields):
    """写入原件版本，重放时校验全部输入字段，冲突交由业务层回滚。"""
    if replay:
        key = tuple(fields[column.name] for column in DocumentVersion.__table__.primary_key)
        row = await session.get(DocumentVersion, key)
        if row is not None:
            if any(getattr(row, field) != value for field, value in fields.items()):
                raise ValueError("原件版本历史记录冲突")
            return
    session.add(DocumentVersion(**fields))
    await session.flush()
