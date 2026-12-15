# PostgreSQL 结构迁移

初始版本 0001 已验证。仓库根目录执行 `.venv/bin/alembic upgrade head`。显式设置 RITROVA_PG_HOST、RITROVA_PG_USER、RITROVA_PG_PASSWORD_FILE，端口 RITROVA_PG_PORT 默认 5432。迁移需使用有 DDL 权限的账号。

仅空库可使用 `alembic upgrade head --sql` 导出初始 SQL。首次建表后由管理员执行 deploy/postgres/grants.sql 并通过 psql 的 `\password ritrova_app` 单独设置密码。已有库只执行增量迁移。回退 0001 会删除业务表，仅在可丢弃测试库验证。

测试使用本机 127.0.0.1 的独立测试库及应用账号。设置上述连接变量和 RITROVA_TEST_POSTGRES=1 后运行 `.venv/bin/python -m unittest discover -s tests`。

提交前检查生成的 SQL、约束和索引，在空库及带旧数据的测试库验证升级。存在删除或覆盖数据的操作时，先验证备份与恢复。部署时由独立迁移步骤执行，API 和 Worker 启动时不自动改表。

SQLite 历史记录搬迁由 `scripts/migration/` 中的独立工具负责，重复执行不得产生重复记录。
