# 上传接口

本地基址为 `http://127.0.0.1:8000`，Compose 通过同源 `/api` 转发。交互式契约见后端 `/docs`。

| 方法与路径 | 请求 | 成功响应 |
| --- | --- | --- |
| GET /upload-settings | 无需认证 | 200，返回 max_file_mib 和 demo_users，仅开发环境提供演示账号 |
| POST /documents | Authorization: Bearer 密钥，multipart/form-data 中一个 file 字段 | 201，返回 document_id、job_id、filename、user_id、status |

上传成功仅表示原件已保存、任务已登记。文件缺失或重复返回 400，未认证返回 401，文件过大返回 413，非 PDF 返回 415。测试见 [上传集成测试](../../tests/integration/documents/test_upload.py)。
