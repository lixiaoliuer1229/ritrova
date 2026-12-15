# 构建提供资料上传和检索 API 的 RAG 服务镜像。
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py ./rag/
COPY documents/ ./rag/documents/
COPY storage/ ./rag/storage/

COPY conf/ ./rag/conf/
# 容器必须显式指定环境，空值会触发启动校验。
ENV RITROVA_ENV=""
EXPOSE 8000
CMD ["uvicorn", "rag.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
