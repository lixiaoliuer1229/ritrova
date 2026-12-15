"""文档写入与历史数据核对。"""

from ..models import Document


async def add(session, *, replay=False, **fields):
    """写入文档，重放时校验全部输入字段，冲突交由业务层回滚。"""
    if replay:
        key = tuple(fields[column.name] for column in Document.__table__.primary_key)
        row = await session.get(Document, key)
        if row is not None:
            if any(getattr(row, field) != value for field, value in fields.items()):
                raise ValueError("文档历史记录冲突")
            return
    session.add(Document(**fields))
    await session.flush()
