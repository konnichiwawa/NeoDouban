# NeoDouban — PostgreSQL 数据库设计文档（v2.0）

> 课程：当代数据库管理系统 · 大作业二「豆瓣系统开发」  
> 版本：v2.0（数据库增强版） · 2026-12-20  
> 运行环境：Windows / Python 3.10.22 / PostgreSQL 14.24 / Flask + SQLAlchemy + psycopg  
> 验收依据：本地迁移、查询审计、72 项自动测试和隔离性能实验；原始记录见 [results](../results/)。

设计以实际 SQL 与程序实现为准：[schema.sql](../database/schema.sql)、[indexes.sql](../database/indexes.sql)、[views.sql](../database/views.sql)、[upgrade_v2.sql](../database/upgrade_v2.sql)。

## 1. 业务实体与需求分析

系统限定电影品类，不扩展书籍和音乐。作品浏览、关键词检索与标签筛选允许游客访问；账号登录后提供状态标记、评分、短评、片单、点赞、关注及动态。接口承担认证、参数校验、资源权限与展示，PostgreSQL 保存所有业务数据、执行关系查询与统计。

| 业务模块 | 持久化实体 | 建模需求 |
|---|---|---|
| 账号 | users | 唯一登录名、密码哈希、昵称、注册时间；区分匿名导入身份与本地账号 |
| 电影与标签 | movies、tags、movie_tags | 电影可有多个标签、标签可用于多部电影，避免逗号分隔字符串 |
| 个人记录 | ratings、reviews、watch_status | 评分、文字、观影状态独立变化；每名用户对同一电影最多各一条记录 |
| 片单 | collections、collection_items | 用户拥有多个片单，电影可加入多个片单，推荐语属于特定片单与电影 |
| 社区互动 | review_likes、follows | 点赞与关注可取消、不可重复、禁止自关注与自赞 |
| 统计与动态 | 五个普通视图、后端关系查询 | 评分计数、均值、五级分布、点赞与榜单实时统计；动态来自关注关系与评分/短评时间 |
| 来源追溯（自主扩展） | import_batches、movie_source_evidence、review_source_evidence | 记录导入批次、来源地址、档案定位、匹配依据与原始星级快照 |

### 1.1 为什么要这样拆表

如果所有业务混存于电影大表，电影名称会因不同用户评分或短评而复制；电影改名要修改多条记录，删除最后一条评分甚至可能丢失电影信息。将用户、作品、标签独立建模后，关联关系只存键值。

- 电影与标签分开，标签改名只改一行。中间表 movie_tags 通过组合键表达多对多，禁止重复贴标签。
- 评分、短评和观影状态的生命周期不同，因此分为三张表。用户删除评分不必同时删除短评。短评使用独立自增 ID，方便其他用户点赞。
- 片单头信息与片单明细拆开。推荐语依赖“哪张片单中的哪部电影”，不能放入电影实体，否则不同片单的推荐语会相互覆盖。
- 关注关系为有方向的用户自关联：A 关注 B 不代表 B 关注 A；点赞属于用户与短评间的关系。
- 来源证据独立于业务表。原始来源、历史星级和当前站内评分语义不同，不应相互覆盖；单一电影在多个导入批次中可能拥有不同证据。
- 导演暂作为展示字段，不提供独立人物检索，不为未实现的业务预先加表。若将来需要管理多导演、演职员与人物检索，应再拆出 people / movie_credits。

### 1.2 规范化与候选键

以功能依赖说明设计：users.id（或唯一用户名）决定账号属性；movies.id 决定作品基本与来源属性；(user_id, movie_id) 决定评分值、状态值及相应时间；reviews.id 与 (user_id, movie_id) 均为候选键；(collection_id, movie_id) 决定 recommendation；(batch_id, review_id) 决定该批次的评论来源及星级快照。非键属性依赖完整候选键；电影不存标签列表、评分计数字段，片单明细不复制片单标题。该设计以业务边界内避免部分依赖和传递依赖、接近第三范式为目标，并不声称导演文本已经实现独立的人物关系模型。

## 2. 完整 ER 图与表间关系

![NeoDouban v2.0 完整ER图（14张表）](ER_DIAGRAM_V2.png)

[可缩放 SVG](ER_DIAGRAM_V2.svg) · [Graphviz 源文件](ER_DIAGRAM_V2.dot)。绿色为 11 张核心表，蓝色为 3 张来源证据表。箭头从 FK 指向其父表 PK；每个子记录必须对应 1 个父记录，一个父记录可以对应 0 至 N 个子记录。所有外键在 SQL 中均采用 ON DELETE CASCADE。复合主键中的 FK 隐式 NOT NULL。以下列出全部 19 条外键及关系，避免仅凭图线猜测关系。

| 子表 | 外键 | 父表（主键 id） | 基数（父到子） |
|---|---|---|---|
| movie_tags | movie_id | movies | 1 : 0..N |
| movie_tags | tag_id | tags | 1 : 0..N |
| ratings | user_id | users | 1 : 0..N |
| ratings | movie_id | movies | 1 : 0..N |
| reviews | user_id | users | 1 : 0..N |
| reviews | movie_id | movies | 1 : 0..N |
| watch_status | user_id | users | 1 : 0..N |
| watch_status | movie_id | movies | 1 : 0..N |
| collections | user_id | users | 1 : 0..N |
| collection_items | collection_id | collections | 1 : 0..N |
| collection_items | movie_id | movies | 1 : 0..N |
| review_likes | user_id | users | 1 : 0..N |
| review_likes | review_id | reviews | 1 : 0..N |
| follows | follower_id | users | 1 : 0..N（关注者） |
| follows | followed_id | users | 1 : 0..N（被关注者） |
| movie_source_evidence | batch_id | import_batches | 1 : 0..N |
| movie_source_evidence | movie_id | movies | 1 : 0..N |
| review_source_evidence | batch_id | import_batches | 1 : 0..N |
| review_source_evidence | review_id | reviews | 1 : 0..N |

多对多由两条一对多组成：movies ↔ tags 经 movie_tags；users ↔ movies 分别经 ratings / reviews / watch_status；collections ↔ movies 经 collection_items；users ↔ reviews 经 review_likes；users ↔ users 经 follows；import_batches ↔ movies / reviews 经两个来源证据表。collections 与 users 是普通一对多关系。

## 3. 完整字段数据字典

以下逐字段对应实际 DDL。PK=主键，FK=外键，UQ=唯一约束；“必填”为数据库不允许 NULL，并不表示客户端必须传入有默认值的字段。所有非空且无默认值的字段须在写入时提供。所有自增 ID 为 BIGINT GENERATED ALWAYS AS IDENTITY。业务层额外约束单独说明，不能把应用层规则误写成数据库 CHECK。

### users

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 用户内部编号 |
| username | VARCHAR(64) | 是 | UNIQUE CHECK (length(btrim(username)) > 0) | 唯一登录名；保留 import_ 前缀用于导入身份 |
| password_hash | TEXT | 是 | — | Werkzeug 哈希；导入身份禁用登录 |
| nickname | VARCHAR(80) | 是 | CHECK (length(btrim(nickname)) > 0) | 显示昵称 |
| is_imported | BOOLEAN | 是 | DEFAULT FALSE | 是否为匿名来源示例身份 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 注册时间 |

### movies

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 电影内部编号 |
| title | TEXT | 是 | CHECK (length(btrim(title)) > 0) | 作品名称 |
| release_year | SMALLINT | 否 | CHECK (release_year BETWEEN 1880 AND 2200) | 上映年代 |
| director | TEXT | 否 | — | 导演展示文本（非独立导演实体） |
| synopsis | TEXT | 否 | — | 根据来源档案整理的剧情概述；基础结构允许 NULL，示例数据完整 |
| source_subject_id | TEXT | 否 | UNIQUE | 豆瓣条目编号，重复导入识别键 |
| source_url | TEXT | 否 | — | 来源条目 URL |
| source_rating | NUMERIC(3,1) | 否 | CHECK (source_rating BETWEEN 0 AND 10) | 来源十分制总评，区别于站内五星 |
| source_fetched_at | TIMESTAMPTZ | 否 | — | UTC 采集时间 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 入库时间 |

### tags

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 标签编号 |
| name | VARCHAR(80) | 是 | UNIQUE CHECK (length(btrim(name)) > 0) | 标准标签名称 |

### movie_tags

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| movie_id | BIGINT | 是 | PK（组合）; REFERENCES movies(id) ON DELETE CASCADE | 被分类电影 |
| tag_id | BIGINT | 是 | PK（组合）; REFERENCES tags(id) ON DELETE CASCADE | 标签编号 |

表级约束：`PRIMARY KEY (movie_id, tag_id)`

### ratings

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| user_id | BIGINT | 是 | PK（组合）; REFERENCES users(id) ON DELETE CASCADE | 评分用户 |
| movie_id | BIGINT | 是 | PK（组合）; REFERENCES movies(id) ON DELETE CASCADE | 被评电影 |
| stars | SMALLINT | 是 | CHECK (stars BETWEEN 1 AND 5) | 整数 1–5 星 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 首次打分时间 |
| updated_at | TIMESTAMPTZ | 是 | DEFAULT now() | 最近修改时间 |

表级约束：`PRIMARY KEY (user_id, movie_id)`

### reviews

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 独立短评编号，用于点赞引用 |
| user_id | BIGINT | 是 | REFERENCES users(id) ON DELETE CASCADE | 作者 |
| movie_id | BIGINT | 是 | REFERENCES movies(id) ON DELETE CASCADE | 短评对应电影 |
| content | TEXT | 是 | CHECK (length(btrim(content)) BETWEEN 1 AND 2000) | 站内短评或标记为历史短评摘意的匿名样本 |
| source_url | TEXT | 否 | — | 导入短评来源链接，本站短评为空 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 首次发表时间 |
| updated_at | TIMESTAMPTZ | 是 | DEFAULT now() | 最近修改时间 |

表级约束：`UNIQUE (user_id, movie_id)`

### watch_status

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| user_id | BIGINT | 是 | PK（组合）; REFERENCES users(id) ON DELETE CASCADE | 记录所属用户 |
| movie_id | BIGINT | 是 | PK（组合）; REFERENCES movies(id) ON DELETE CASCADE | 作品编号 |
| status | VARCHAR(16) | 是 | CHECK (status IN ('want', 'watching', 'watched')) | want 想看／watching 在看／watched 看过 |
| updated_at | TIMESTAMPTZ | 是 | DEFAULT now() | 最近修改时间 |

表级约束：`PRIMARY KEY (user_id, movie_id)`

### collections

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 片单编号 |
| user_id | BIGINT | 是 | REFERENCES users(id) ON DELETE CASCADE | 创建者 |
| title | VARCHAR(120) | 是 | CHECK (length(btrim(title)) > 0) | 片单名称 |
| description | TEXT | 是 | DEFAULT '' | 片单简介 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 创建时间 |

### collection_items

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| collection_id | BIGINT | 是 | PK（组合）; REFERENCES collections(id) ON DELETE CASCADE | 所属片单 |
| movie_id | BIGINT | 是 | PK（组合）; REFERENCES movies(id) ON DELETE CASCADE | 所含电影 |
| recommendation | TEXT | 是 | DEFAULT '' | 这部作品在当前片单的推荐语 |
| added_at | TIMESTAMPTZ | 是 | DEFAULT now() | 首次添加时间 |

表级约束：`PRIMARY KEY (collection_id, movie_id)`

### review_likes

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| user_id | BIGINT | 是 | PK（组合）; REFERENCES users(id) ON DELETE CASCADE | 点赞者 |
| review_id | BIGINT | 是 | PK（组合）; REFERENCES reviews(id) ON DELETE CASCADE | 被点赞短评 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 点赞时间 |

表级约束：`PRIMARY KEY (user_id, review_id)`

### follows

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| follower_id | BIGINT | 是 | PK（组合）; REFERENCES users(id) ON DELETE CASCADE | 关注发起人 |
| followed_id | BIGINT | 是 | PK（组合）; REFERENCES users(id) ON DELETE CASCADE | 被关注用户 |
| created_at | TIMESTAMPTZ | 是 | DEFAULT now() | 关注时间 |

表级约束：`PRIMARY KEY (follower_id, followed_id)`；`CHECK (follower_id <> followed_id)`

### import_batches

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| id | BIGINT | 是 | GENERATED ALWAYS AS IDENTITY PRIMARY KEY | 批次编号 |
| dataset_sha256 | TEXT | 是 | UNIQUE; CHECK (dataset_sha256 ~ '^[0-9a-f]{64}$') | 补充原始 JSON 字节的指纹 |
| dataset_name | TEXT | 是 | CHECK (length(btrim(dataset_name)) > 0) | 文件名 |
| registered_at | TIMESTAMPTZ | 是 | DEFAULT now() | 证据登记时间（并非原采集时间） |

### movie_source_evidence

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| batch_id | BIGINT | 是 | PK（组合）; REFERENCES import_batches(id) ON DELETE CASCADE | 批次 |
| movie_id | BIGINT | 是 | PK（组合）; REFERENCES movies(id) ON DELETE CASCADE | 对应电影 |
| listing_url | TEXT | 是 | CHECK (length(btrim(listing_url)) > 0) | 直接采集列表来源 |
| listing_fetched_at | TIMESTAMPTZ | 是 | — | 原列表采集时间快照 |
| archive_url | TEXT | 是 | CHECK (length(btrim(archive_url)) > 0) | 剧情归档地址 |
| archive_line | INTEGER | 是 | CHECK (archive_line > 0) | 档案原始行号 |
| archive_movie_id | TEXT | 是 | CHECK (length(btrim(archive_movie_id)) > 0) | 档案电影编号 |
| synopsis_method | TEXT | 是 | CHECK (length(btrim(synopsis_method)) > 0) | 简介整理方式 |

表级约束：`PRIMARY KEY (batch_id, movie_id)`；`UNIQUE (batch_id, archive_url, archive_line)`。

### review_source_evidence

| 字段 | 数据类型 | 必填 | 键/约束/默认值 | 字段含义 |
|---|---|---|---|---|
| batch_id | BIGINT | 是 | PK（组合）; REFERENCES import_batches(id) ON DELETE CASCADE | 批次 |
| review_id | BIGINT | 是 | PK（组合）; REFERENCES reviews(id) ON DELETE CASCADE | 对应匿名短评 |
| archive_url | TEXT | 是 | CHECK (length(btrim(archive_url)) > 0) | 短评归档地址 |
| locator_kind | TEXT | 是 | CHECK (locator_kind IN ('jsonl','csv')) | 源文件格式 |
| source_row | INTEGER | 是 | CHECK (source_row > 0) | 文件内行号 |
| source_comment_id | BIGINT | 否（JSONL 必填） | CHECK (source_comment_id > 0)；JSONL 非空，CSV 必须为 NULL（表级 CHECK） | 原评论 ID（存在才填写） |
| comment_date | DATE | 是 | — | 历史评论日期 |
| original_content_sha256 | TEXT | 是 | CHECK (original_content_sha256 ~ '^[0-9a-f]{64}$') | 原文字节指纹（不存原文及账号） |
| original_stars | SMALLINT | 是 | CHECK (original_stars BETWEEN 1 AND 5) | 历史星级证据快照 |
| match_basis | TEXT | 是 | CHECK (length(btrim(match_basis)) > 0) | 匹配依据与限制 |
| excerpt_method | TEXT | 是 | CHECK (length(btrim(excerpt_method)) > 0) | 摘意方法 |

表级约束：`PRIMARY KEY (batch_id, review_id)`；`UNIQUE (batch_id, archive_url, source_row)`；`CHECK ((locator_kind = 'jsonl' AND source_comment_id IS NOT NULL) OR (locator_kind = 'csv' AND source_comment_id IS NULL))`。


## 4. 完整性约束、权限与事务

| 规则 | PostgreSQL 设计 | 后端配合与目的 |
|---|---|---|
| 唯一用户名和标签 | UNIQUE(username)、UNIQUE(name)，非空与非空白 CHECK | 拒绝重复用户名；标签标准化去重 |
| 每用户每电影仅一条评分 | ratings 复合 PK(user_id,movie_id) | PUT 用 ON CONFLICT DO UPDATE 更新，而非追加评分 |
| 合法评分 | SMALLINT + NOT NULL + CHECK 1–5 | 严格 JSON 整数验证，不接受布尔、浮点或字符串 |
| 一条短评和观影状态 | reviews UNIQUE(user_id,movie_id)，watch_status 复合 PK | 登录身份来自 session；短评内容限 1–2000 字符，状态属三种枚举值 |
| 点赞、关注、片单明细不重复 | 对应复合 PK | 点赞/关注幂等插入，片单明细重复添加不新增行 |
| 禁止关注自己 | CHECK (follower_id <> followed_id) | API 先校验；数据库仍可阻止直接 SQL 违规 |
| 禁止自赞 | reject_self_like() 函数及 review_likes_other_author BEFORE INSERT/UPDATE 触发器 | 需要读取 reviews.user_id，属于跨表规则，不能简单用同表 CHECK 表达 |
| 短评归属不变（v2） | v2_review_identity_guard BEFORE UPDATE OF user_id,movie_id | 禁止直接改作者/电影绕过自赞规则；短评文字仍可编辑 |
| 所属与存在性 | 19 条 FK + ON DELETE CASCADE | 片单修改/删除需核对拥有者；用户评分短评仅可操作自己名下记录 |
| 来源唯一、合法形态 | 文件哈希 UNIQUE、来源行定位 UNIQUE、历史星级/哈希/定位 CHECK | 迁移先匹配电影、短评与历史星级，再写证据；不虚构缺失评论 ID |

FK 保证引用的对象存在；父记录删除后无孤儿行。例如删除短评会级联删除点赞与对应来源证据，但不会删除评分或电影。证据表不是不可删除的审计账本，原始来源文件仍保留于仓库。密码使用 Werkzeug 哈希，匿名导入用户不能登录；会话用于识别当前用户，写 API 校验 CSRF，查询参数通过 SQLAlchemy 绑定而不是直接拼入 SQL。片单所有者权限和禁止关注导入身份是 API 业务规则，不声称数据库 FK 本身可做身份鉴权。

每个写操作使用事务，成功提交、异常回滚；导入批次在一个事务完成。复合键加原子 UPSERT 或 ON CONFLICT DO NOTHING 让并发写入由 PostgreSQL 的唯一性机制仲裁，避免应用端“先查是否存在、再插入”的竞争窗口。更新时间由写 API 更新，而非数据库自动更新时间触发器。完整性异常由后端处理，拒绝非法请求。

### 4.1 增量迁移如何保证已有数据安全

增强迁移 [upgrade_database.py](../scripts/upgrade_database.py) 仅允许目标库名 neodouban，在同一事务先取得 advisory transaction lock，再对 11 张原始表加 SHARE ROW EXCLUSIVE 锁，阻止迁移期间并发业务写入。执行增量 DDL、回填来源证据，对比迁移前后核心表行数；失败整批回滚。相同文件 SHA-256 只登记同一批次。GIN 扩展安装在 SAVEPOINT 内进行，不可用时保留核心迁移，明确告警。实际本机 GIN 已启用，11 张核心表行数保持一致；行数核验本身不等价于逐字段内容哈希。

## 5. 索引设计及查询路径

主键和唯一约束自动创建索引，不重复创建。下表列出实际 15 个显式索引（11 个基础 B-tree、3 个增强 B-tree 和 1 个可选 GIN；本机已经启用 GIN）。未将普通视图误列为实体表。

| 索引 | 主要用途 |
|---|---|
| idx_movies_title(title) | 标题等值、排序；任意子串 ILIKE 不能假定使用普通 B-tree |
| idx_movie_tags_tag(tag_id,movie_id) | 按标签反向查找电影 |
| idx_ratings_movie(movie_id) | 单部电影聚合评分、FK 反向查询 |
| idx_ratings_user_recent(user_id,updated_at DESC) | 用户评分、近期动态 |
| idx_reviews_movie_recent(movie_id,created_at DESC) | 详情短评与时间排序 |
| idx_reviews_user_recent(user_id,updated_at DESC) | 用户短评与近期动态 |
| idx_watch_status_movie(movie_id) | 状态反向查询/FK 删除 |
| idx_collections_user(user_id) | 个人片单 |
| idx_collection_items_movie(movie_id) | 电影反查片单/FK 删除 |
| idx_review_likes_review(review_id) | 点赞计数 |
| idx_follows_followed(followed_id,follower_id) | 粉丝列表 |
| idx_movie_evidence_movie(movie_id) | 电影反查来源，FK 删除 |
| idx_review_evidence_review(review_id) | 短评反查来源，FK 删除 |
| idx_watch_status_user_recent(user_id,updated_at DESC) | 用户个人状态记录按更新排序 |
| idx_movies_title_trgm USING gin(title gin_trgm_ops) | 关键词任意子串查询（pg_trgm 可用时） |

普通 B-tree 适合等值、范围、排序与复合键左侧前缀，反向索引解决按标签、电影、被关注用户等方向查找的问题。例：ratings 的主键 (user_id,movie_id) 首先按用户组织，电影聚合不适合仅依赖它，所以额外创建 idx_ratings_movie(movie_id)。follows 的主键先 follower_id，反向索引以 followed_id 开头，可查粉丝。标题普通 B-tree 不能直接解决首字符为通配符的任意子串查询；v2 利用 pg_trgm 的 GIN 倒排式检索提高长关键词查询选择性，同时保留原 ILIKE/ESCAPE 行为。

索引并非越多越好：它需要空间、增加写放大和维护成本；数据量小或命中比例高时优化器选择顺序扫描是正常行为。第 8 节给出本机真实 EXPLAIN 对比。

## 6. 评分统计、榜单与冗余一致性

### 6.1 实时普通视图

正式数据库不在 movies 存 average_rating、rating_count，不在 reviews 存 like_count。以下为实际核心 SQL（节选自 views.sql）：

```sql
CREATE VIEW movie_rating_stats AS
SELECT m.id AS movie_id,
       round(avg(r.stars), 2) AS average_rating,
       count(r.stars) AS rating_count,
       count(*) FILTER (WHERE r.stars = 1) AS stars_1,
       count(*) FILTER (WHERE r.stars = 2) AS stars_2,
       count(*) FILTER (WHERE r.stars = 3) AS stars_3,
       count(*) FILTER (WHERE r.stars = 4) AS stars_4,
       count(*) FILTER (WHERE r.stars = 5) AS stars_5
FROM movies m LEFT JOIN ratings r ON r.movie_id = m.id
GROUP BY m.id;
```

平均分为该作品所有站内评分之和除以评分数量，四舍五入至两位小数。通过 (user_id,movie_id) 主键保证每个评分用户只计一次。LEFT JOIN 让无评分电影仍可显示；COUNT(r.stars) 不会把左连接产生的空行误计为 1 人，AVG 无有效行返回 NULL，五个 FILTER 计数均为 0。增删改只写 ratings；提交后下一条默认 READ COMMITTED 查询读取最新已提交记录并实时计算，不存在另写汇总计数后忘记同步的问题。

举例：新增三人的 5、4、3 星，平均 4.00、3 人；将 4→5，平均 4.33、仍 3 人；删除原 3 星，平均 5.00、2 人。五级分布同理。对应 test_stats 与 test_v2_full_star_distribution 在本机通过。

### 6.2 五个普通视图的职责

| 视图 | 定义要点 | 作用 |
|---|---|---|
| movie_rating_stats | LEFT JOIN、AVG、COUNT、FILTER | 所有电影实时均值、人数及五级分布；供详情及高分榜 |
| review_like_stats | LEFT JOIN review_likes + COUNT(user_id) | 实时点赞数，包括零赞短评 |
| movie_rating_origin_stats | JOIN users、FILTER(is_imported) | 独立展示导入历史与本地账号的站内评分贡献 |
| genre_rating_rank | 多表 JOIN、DENSE_RANK() OVER (PARTITION BY tag_id ORDER BY average_rating DESC) | 按标签排名；同分同名次；排除零评分 |
| import_batch_summary | 关联子查询 COUNT | 实时统计证据批次记录数，不持久化重复计数 |

高分榜以实时平均分排序、排除无评分作品。关注动态查询直接关联 follows、ratings、reviews 和对应用户与电影，按最近更新时间排序；不另存一张易失步的消息表。

### 6.3 有意保留的来源快照

movies.source_rating 是豆瓣公开列表十分制来源分数，与站内五星均值不同；不把来源总分生造为某个用户评分。review_source_evidence.original_stars、来源时间和哈希是历史证据快照，不属于冗余的当前聚合字段。采用匿名导入身份关联真实历史五星记录，本地注册用户与其区分。实际审计中《星际穿越》来源评分 9.4/10，三条历史评分均值 4.00/5 加一条本地 5 星，总站内均值为 (3×4+5)/4=4.25，4 人；这两套评分不能混用。

## 7. 示例数据及来源证据（本机实际验收）

采集脚本从豆瓣公开 Top250 列表取得十部电影、年代、导演、标签及来源总体评分；详情页返回 HTTP 302 后停止，未绕过访问限制。简介和部分短评通过公开历史数据归档整理：10 条改写简介，30 条匿名历史短评摘意及对应原始五星记录，非本次直接现场爬取的短评原文。27 条 JSONL 可按条目编号、评论编号定位；《霸王别姬》3 条 CSV 仅有同名文件定位与交叉核查，缺少原评论 ID，因此证据中为 NULL。详见 [数据来源补充说明](DATA_SUPPLEMENT.md)。这一限制须在最终报告如实披露。

| 实体 | 本机实际数据量 |
|---|---:|
| users | 31（30 个匿名导入身份、1 个本地账号） |
| movies / tags / movie_tags | 10 / 13 / 29 |
| ratings / reviews | 31 / 30 |
| watch_status / collections / collection_items / review_likes / follows | 均 0 |
| import_batches / movie_source_evidence / review_source_evidence | 1 / 10 / 30 |

以上为本次验收时业务库状态，不表示空关系表缺少实现：交互功能在独立测试库自动构造并验证，不污染正式库。原始日志 [v2_local_migration.txt](../results/v2_local_migration.txt) 和 [v2_local_query_audit.json](../results/v2_local_query_audit.json)；审计确认 14 张表、5 个视图、标题 GIN 索引存在、评分统计一致性异常电影数为 0。

## 8. 自主扩展与数据库实测分析

扩展方向与数据库核心能力直接相关，而非增加界面功能：① 数据来源规范化及可追溯性；② B-tree / GIN 查询路径和执行计划；③ 窗口函数、条件聚合；④ 事务并发、隔离级别和物化视图一致性。

### 8.1 实验方法

本机 Windows PostgreSQL 14.24，LC_CTYPE / LC_COLLATE 均为 Chinese (Simplified)_China.936。由 [benchmark_database_v2.py](../scripts/benchmark_database_v2.py) 在独立 neodouban_test 数据库的临时 schema 合成评分与片名数据，单次预热后使用 EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) 测 7 次，统计 Execution Time 中位数（不含客户端网络/渲染耗时），建索引后 ANALYZE，不强制关闭 Seq Scan；查询命中数保持一致。数据量不是实际豆瓣数据规模，实验结束清理临时 schema。[本机原始性能记录](../results/v2_local_benchmark.json) 含逐次耗时与执行计划。

### 8.2 电影评分聚合：无索引与 B-tree

查询：SELECT avg(stars),count(*) FROM synthetic_ratings WHERE movie_id=1234。

| 合成评分行数 | 命中行数 | 无索引中位数(ms) | B-tree 中位数(ms) | 相对速度 |
|---:|---:|---:|---:|---:|
| 20,000 | 4 | 2.379 | 0.056 | 42.5× |
| 200,000 | 40 | 36.893 | 0.135 | 273.3× |

执行计划由 Seq Scan 改为 Bitmap Index Scan + Bitmap Heap Scan，减少无关行扫描。这里命中率仅 1/5000；在小表或高命中率下不应外推上述倍率。

### 8.3 标题子串检索：B-tree 与 GIN 的差异

查询：SELECT count(*) FROM synthetic_titles WHERE title ILIKE :pattern；GIN 阶段与 B-tree 共存。时间均为中位数，ms。

| 合成片名数 | 搜索模式 | 命中 | 无索引 | B-tree | GIN | GIN 阶段计划 |
|---:|---|---:|---:|---:|---:|---|
| 30,000 | `%interstellar%` | 30 | 92.803 | 91.661 | 0.115 | Bitmap Index Scan + Bitmap Heap Scan |
| 30,000 | `%星际穿越%` | 30 | 96.704 | 97.830 | 0.091 | Bitmap Index Scan + Bitmap Heap Scan |
| 30,000 | `%星际%` | 6,000 | 84.570 | 86.662 | 89.628 | Seq Scan |
| 100,000 | `%interstellar%` | 100 | 327.147 | 329.769 | 0.861 | Bitmap Index Scan + Bitmap Heap Scan |
| 100,000 | `%星际穿越%` | 100 | 332.540 | 325.127 | 0.363 | Bitmap Index Scan + Bitmap Heap Scan |
| 100,000 | `%星际%` | 20,000 | 298.964 | 304.376 | 280.794 | Seq Scan |

100,000 条片名下，四字中文关键词从 332.540 ms 降至 0.363 ms；但两字关键词命中 20,000 条，优化器仍选 Seq Scan；30,000 行两字查询甚至从 84.570 ms 上升至 89.628 ms。原因在于前导通配符、两字模式难提取完整内部三字符片段，加上高命中比例，索引过滤优势不足。独立 Linux C locale 早期实验的中文检索没有触发 GIN，进一步说明字符分类、locale、选择率及代价估计影响实际计划，不能保证所有模糊搜索都加速。

### 8.4 普通视图和物化视图：速度与一致性取舍

在 200,000 条合成评分上做全量按电影聚合，本机实测：

| 指标 | 本机实测 |
|---|---:|
| 普通视图中位数 | 140.618 ms |
| 物化视图中位数 | 0.594 ms |
| REFRESH MATERIALIZED VIEW 刷新耗时（单次） | 134.302 ms |

将一条聚合结果由 5 改为 1，普通视图下一次查询即读到 1；物化视图在刷新前仍读到 5，刷新后才读到 1。不能用单纯性能倍率掩盖数据陈旧风险。本作业明确要求评分增删改后统计实时变化，所以正式系统选普通视图，物化视图仅用于隔离实验。未来若数据量极大，可针对允许延迟的榜单采用定期刷新，不用于必须实时的详情分数。

### 8.5 并发与 MVCC

| 验证 | 本地测试通过的断言 |
|---|---|
| 四线程对同一用户同一电影评分 UPSERT | 最终仅一行，星级为输入 1/2/4/5 之一 |
| 两线程同时赞同一条短评、四线程同时关注 | 各关系表最终仅一行 |
| READ COMMITTED / REPEATABLE READ | 初读 2，另一事务提交 5，再读分别为 5 / 2 |
| SERIALIZABLE 教学容量规则 | 两事务都读取空容量后分别写入，一个事务因 SQLSTATE 40001 失败，最终 1 行 |
| 回滚与级联 | 重复标签导致整个事务回滚；删短评级联删点赞及证据；错误来源回填不留半批次 |

本项目实际业务默认 READ COMMITTED，利用数据库约束和原子 UPSERT 守住重复写不变量；针对将来涉及多行的复杂业务约束，可能需要锁或更严格的隔离级别。SERIALIZABLE 冲突需要重试整个事务；教学容量规则仅存在于测试，不是正式评分业务的限制。

## 9. 课程要求逐项核验与局限

| 助教要求 | 本文对应位置 | 验证依据 |
|---|---|---|
| 业务实体与需求分析 | §1 | 实体和业务规则映射 |
| 完整 ER 关系图 | §2 | 14 实体、19 外键 |
| 字段名、数据类型、主/外键、是否必填、约束及字段含义 | §3 | 对照 schema.sql 与 upgrade_v2.sql 字段字典 |
| 为什么拆表与一对多、多对多设计 | §1–2 | 规范化、组合键与关系矩阵 |
| 约束及索引分别解决什么问题 | §4–5、§8 | 约束矩阵、查询路径、执行计划及测试 |
| 平均分与评分人数如何统计/同步 | §6 | 实时视图及 5 星分布，增删改自动测试 |
| 与 PostgreSQL 设计相关的扩展 | §7–8 | 来源追溯、查询优化、MVCC、并发验证 |

测试详情见 [TEST_REPORT_V2.md](TEST_REPORT_V2.md)，本机 72/72 通过。数据库设计文档按实际已有代码和日志整理，未修改数据库或新增业务功能；来源详情采集受 302 限制，历史归档补充需如实说明。导演字段、可选 GIN、来源证据随业务删除、合成性能样本与实际用户规模均是明确设计边界。提交前须由学生本人核对、理解并确认这些取舍，尤其复合键、普通视图一致性、索引查询模式与事务隔离机制，不能把 AI 协助写出的设计冒称为本人独立完成。
