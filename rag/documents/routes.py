"""注册文档接口并从认证凭据确定所属账号。"""

from hmac import compare_digest
from typing import Annotated
from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.datastructures import UploadFile as FormUploadFile
from rag.documents.upload import UploadedDocument, store_document

BEARER = HTTPBearer(auto_error=False)


def install_routes(app, users, database, data_dir, max_file_bytes, max_size_message):
    """绑定当前应用配置，返回上传端点供表单异常处理识别。"""
    async def authenticated_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(BEARER)],
    ) -> str:
        """验证 Bearer 密钥并返回后端认定的文档所有者。"""
        if credentials:
            token = credentials.credentials.encode()
            for user, secret in users.items():
                if compare_digest(secret.encode(), token):
                    return user
        raise HTTPException(401, "请输入有效的上传密钥。", headers={"WWW-Authenticate": "Bearer"})

    @app.post("/documents", status_code=201, responses={
        400: {"description": "缺少文件或上传格式无效"},
        401: {"description": "上传密钥无效"},
        413: {"description": "文件超出大小上限"},
        415: {"description": "文件类型无效"},
    })
    async def upload_document(
        request: Request,
        file: Annotated[UploadFile, File(description="单个 PDF 文件")],
        owner: Annotated[str, Depends(authenticated_user)],
    ) -> UploadedDocument:
        # 确认表单只包含一个文件，再把同步文件和数据库操作交给线程池。
        form = await request.form()
        if not file.filename or sum(isinstance(value, FormUploadFile) for _, value in form.multi_items()) != 1:
            raise HTTPException(400, "请选择一个 PDF 文件。")

        return await run_in_threadpool(
            store_document,
            file,
            owner,
            data_dir=data_dir,
            database=database,
            max_file_bytes=max_file_bytes,
            max_size_message=max_size_message,
        )

    return upload_document
