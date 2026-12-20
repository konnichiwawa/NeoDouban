# NeoDouban 数据库设计文档 v1.0（须学生本人审核）

依据课程《大作业二：豆瓣系统开发》第一至四、七部分。系统只支持电影；所有业务数据位于 PostgreSQL，Python Flask 仅负责校验、认证、权限和展示。

## 1. 实体、业务规则与拆表依据

- users、movies、tags 是独立实体；movie_tags 将电影－标签的多对多关系拆为两条一对多关系。标签改名仅修改一行，不修改电影。
- ratings、reviews、watch_status 分开：评分可以独立删除而短评仍存在；状态可以改变而评分不变。每用户每电影最多一项评分、状态和短评。reviews 有独立主键供点赞引用。
- collections 是用户拥有的片单；collection_items 的推荐语依赖片单与电影组合，不能放进 movies，否则不同片单的推荐语会相互覆盖。
- review_likes 表示用户与短评的多对多关系；follows 是 users 的有向自关联关系。关注不必互相关注。
- 导演仅显示文本，不提供导演实体检索；如果扩展人物关系或按单个导演检索，应拆为 people、movie_directors。本项目未声称导演文本已达到可独立检索的原子人物模型。
- 功能依赖：users.id → 登录名、昵称等；movies.id → 作品基本信息及来源信息；(user_id,movie_id) → stars/status 等；(collection_id,movie_id) → recommendation；点赞和关注仅依赖关系键。核心表的非键字段依赖完整候选键，未冗余存储标签列表或计数；在上述业务边界内避免部分及传递依赖。

## 2. ER 图

![完整 ER 图](ER_DIAGRAM.png)

图中每条 FK 从关系表指向父表，父实体 1、子实体 0..N。follows 的两条关系分别对应 follower_id、followed_id；FK 和复合 PK 明确写在各表内。原始 Graphviz 文件 ER_DIAGRAM.dot 可重新生成。

## 3. 完整字段数据字典

PK=主键，FK=外键，UQ=唯一，NN=必填。所有 FK 均 ON DELETE CASCADE；所有 ID 自增采用 BIGINT GENERATED ALWAYS AS IDENTITY。下表由实际 schema.sql 生成，并补充字段意义。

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
| synopsis | TEXT | 否 | — | 来源简介摘录；缺失保留空值 |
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
| content | TEXT | 是 | CHECK (length(btrim(content)) BETWEEN 1 AND 2000) | 站内短评或匿名公开示例摘录 |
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

## 4. 数据完整性、约束与业务权限

| 规则 | 数据库机制 | API 防护 |
|---|---|---|
| 登录名唯一 | UNIQUE(users.username) | 限长度、保留 import_ 前缀 |
| 每用户每电影仅一条评分 | ratings 复合 PK | PUT 使用 ON CONFLICT 更新原行 |
| 合法评分 | SMALLINT + CHECK 1–5 | 严格 JSON int，拒绝布尔及浮点 |
| 每用户每电影一条短评 | UNIQUE(user_id,movie_id) | 只从 session 取 user_id |
| 点赞不可重复 | review_likes 复合 PK | PUT ON CONFLICT DO NOTHING |
| 不能给自己的短评点赞 | reject_self_like 触发器 | 校验作者与当前用户 |
| 关注不可重复、不能关注自己 | follows 复合 PK + CHECK | 幂等 PUT；拒绝自己、导入身份 |
| 片单归属 | collections.user_id FK | 插入、移除、删除前校验 owner |
| 外键完整性 | FK + 级联删除 | 资源不存在返回 404 |

账号密码使用哈希，登录后 session cookie 携带用户标识；写 API 校验 CSRF token；所有外部参数绑定到 SQLAlchemy text 参数，不拼入 SQL。标记、评分、短评不接受客户端传来的目标用户 ID。用户与短评作者关系在业务层不可改；若未来开放管理员直接修改作者，需重新验证已有自点赞约束。

## 5. 索引与查询路径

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
| PK/UQ 自动索引 | 唯一性与左前缀访问，不重复创建 |

对于小样本，顺序扫描往往比索引更便宜；索引还增加写入和存储开销。单独合成 20 万评分行进行 EXPLAIN 实验，见 results/index_benchmark.txt；结果仅证明该测试查询的变化，不推断实际生产性能。

## 6. 实时统计与事务

movie_rating_stats：movies LEFT JOIN ratings，以电影 ID 分组。AVG(stars) 保留两位，COUNT(stars) 忽略 NULL，COUNT(*) FILTER 分别统计 1–5 星。无评价时人数 0，平均分 NULL 而非 0；榜单排除零评分电影。对评分 INSERT/UPDATE/DELETE 后重新查询同一普通视图，无计数字段需要额外维护。review_like_stats 同理。豆瓣十分制总体评分仅保存为 source_rating，绝不作为某个用户的五星成绩。

每个写 API 使用 engine.begin()，正常结束提交；异常回滚；导入脚本整个批次同事务。数据库唯一约束在并发下拦截重复关系，幂等 INSERT ON CONFLICT 防止重复点赞与关注。与应用层先查后写相比，组合键避免竞争窗口。测试覆盖回滚、级联删除、两个并发点赞请求与统计增删改。

## 7. 数据来源与交付边界

真实列表爬取到 10 部电影、13 个标签、29 个电影标签关系。详情请求 302，未获取简介和来源短评（均显式缺失），来源评分并不等于本地评分。严格清洗模式拒绝缺字段；当前仅使用 --allow-partial 导入列表数据，并单独保留人工/本地补采流程。测试数据只用于独立测试 schema，不伪装成来源数据。

## 8. 本人审核 checklist

- [ ] 我理解复合 PK 与普通 UNIQUE 的作用及每个表的候选键。
- [ ] 我能解释评分与短评分表、动态视图为何避免冗余。
- [ ] 我确认级联删除和跨表自赞触发器符合需求。
- [ ] 我能解释 B-tree 的查询边界和 EXPLAIN 的结果。
- [ ] 我已补齐真实来源简介与短评、在本机复现并记录修改。
