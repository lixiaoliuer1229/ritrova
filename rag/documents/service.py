"""在同一个调用方事务内登记文档、原件版本和导入任务。"""

from rag.storage.postgres.dao import document_dao, document_version_dao, import_job_dao


async def register(session, *, document_id, job_id, owner_id, filename, relative_path,
                   size_bytes, version=1, status="pending", created=None, queued=None):
    """新上传由数据库生成时间，历史数据按原时间和标识幂等重放。"""
    replay = created is not None
    timestamp = {"created_at": created} if replay else {}
    await document_dao.add(session, replay=replay, id=document_id, owner_id=owner_id, **timestamp)
    await document_version_dao.add(session, replay=replay, document_id=document_id,
                                   version=version, filename=filename, relative_path=relative_path,
                                   size_bytes=size_bytes, **timestamp)
    await import_job_dao.add(session, replay=replay, id=job_id, document_id=document_id,
                             version=version, status=status, **({"created_at": queued} if replay else {}))
