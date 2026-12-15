-- 首次初始化时由管理员执行。业务账号只读写六张业务表，不管理结构和迁移记录。
BEGIN;
CREATE ROLE ritrova_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 10;
GRANT CONNECT ON DATABASE ritrova TO ritrova_app;
GRANT USAGE ON SCHEMA public TO ritrova_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON users, documents, document_versions,
    document_chunks, import_jobs, document_permissions TO ritrova_app;
COMMIT;
