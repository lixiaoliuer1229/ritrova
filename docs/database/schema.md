# PostgreSQL 首版业务表设计

Alembic 初始版本 0001 已建表。上传服务按 RITROVA_STORAGE 选择存储。以下字段默认非空，时间均为 timestamptz，创建时间默认 now()。保留旧文档、任务 ID 的原始文本，避免转换 UUID 时改变 API 返回格式或文件路径。

## 1. users · 账号

- id varchar(64) 主键，沿用配置中的账号名。is_active boolean 默认 true，created_at 记录创建时间。
- 停用账号立即拒绝访问。上传密钥留在独立凭据文件，不写入此表。

## 2. documents · 文档归属与可见性

- id text 主键，owner_id 引用 users.id，current_version integer 可空，created_at，deleted_at 可空。
- (id, current_version) 引用 document_versions(document_id, version)，防止指向其他文档。建表时最后添加该外键。
- 未激活首版时 current_version 为空，所有者仍可查看导入进度。删除时先写 deleted_at，后台清理索引。
- 对未删除记录建立 (owner_id, created_at DESC, id) 部分索引。

## 3. document_versions · 不可变原件

- (document_id text, version integer) 联合主键，document_id 引用 documents.id，version 从 1 开始。
- filename text，relative_path text 唯一，size_bytes bigint 大于零，created_at，indexed_at 可空。路径相对于数据目录，拒绝绝对路径和父目录跳转。
- 替换时新增版本，原件不覆盖。索引完成后锁定文档行，在同一事务写入 indexed_at 并切换指针。已删除文档或比当前版本更旧的任务不得切换指针。

## 4. document_chunks · 引用证据

- id text 主键，(document_id, version) 联合外键引用 document_versions，ordinal integer 从 0 开始，body text 非空且非空白。
- page_number integer 可空，按 PDF 物理页从 1 开始。section_path text 可空，Markdown 无标题时用根路径 /。两种定位方式恰有一种有效。
- (document_id, version, ordinal) 唯一。Milvus 使用片段 ID 关联，返回前按有效版本和授权回查正文。

## 5. import_jobs · 导入与重试

- id text 主键，(document_id, version) 联合外键引用 document_versions，首版每个版本只建一个任务，重复执行复用原记录。
- status text 限定 pending、running、succeeded、failed。attempts integer 默认 0 且非负，error_message text 可空，created_at，updated_at，lease_until timestamptz 可空。
- 对 pending 建 (created_at, id) 部分索引，对 running 建 lease_until 部分索引。领取任务时锁行并递增 attempts，完成时核对领取次数和有效租期，防止过期进程覆盖重试结果。

## 6. document_permissions · 访问授权

- (document_id, user_id) 联合主键，分别引用 documents.id 和 users.id。access_level text 首版只允许 read，created_at。
- 另建 (user_id, document_id) 索引。所有者权限由 owner_id 决定，默认不创建分享记录。撤销授权删除对应记录。检索、问答引用和原件读取共用权限判断。

## SQLite 搬迁与验收

1. 暂停写入并备份 SQLite 和原件。核对账号配置、孤立任务、原件路径、大小及版本；发现冲突停止迁移，禁止自动赋予未知用户访问权。
2. 先写 users，再写 documents。原 documents 的 filename、relative_path、size_bytes、version 和 created_at 写入 document_versions，时间按 SQLite UTC 解读。原任务保留 id、document_id、status、created_at，使用关联文档的 version。未索引时不激活版本。
3. 同一文档及其版本和任务在同一事务写入。重跑逐项核对，内容一致则跳过，冲突则报告。核对行数、ID、账号归属及原件校验值，再测试新上传和跨账号拒绝访问。
4. 在开放写入前完成切换验证。失败时恢复旧配置与快照；若新库已产生写入，先冻结写入并对账，不能直接回切。
