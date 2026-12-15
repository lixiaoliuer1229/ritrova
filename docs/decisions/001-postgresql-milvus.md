# PostgreSQL 与 Milvus

文档归属和版本需要事务一致性。PostgreSQL 保存原文和权限，Milvus 保存可重建的候选索引。返回前复核权限和版本，删除时先撤销可见性。迁移前上传原型仍用 SQLite。
