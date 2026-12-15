"""导入任务写入与历史数据核对。"""

from ..models import ImportJob


async def add(session, *, replay=False, **fields):
    """写入导入任务，重放时校验全部输入字段，冲突交由业务层回滚。"""
    if replay:
        key = tuple(fields[column.name] for column in ImportJob.__table__.primary_key)
        row = await session.get(ImportJob, key)
        if row is not None:
            if any(getattr(row, field) != value for field, value in fields.items()):
                raise ValueError("导入任务历史记录冲突")
            return
    session.add(ImportJob(**fields))
    await session.flush()
