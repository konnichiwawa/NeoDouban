# NeoDouban — 测试用例与结果记录（v2.0）

> 课程：当代数据库管理系统 · 大作业二「豆瓣系统开发」  
> 版本：v2.0 · 本机验收 2026-12-19，文档整理 2026-12-20  
> 对应助教 PDF 第六部分「测试要求」与第七部分第 3 项「测试用例」。

## 1. 测试环境与执行方式

| 项目 | 实际环境 / 记录 |
|---|---|
| 系统 / Python | Windows (win32) / 3.10.22，Conda neodouban |
| 数据库 | PostgreSQL 14.24（真实本地 PostgreSQL，非 SQLite 模拟） |
| 测试框架 | pytest 9.2.0，pluggy 1.7.0，Flask test client + SQLAlchemy/psycopg |
| 业务库 / 测试库 | neodouban / neodouban_test（独立空测试数据库） |
| 基础与增强测试脚本 | [test_system.py](../tests/test_system.py) / [test_database_v2.py](../tests/test_database_v2.py) |
| 测试数据 | 每个测试单独创建临时 schema，安装完整基础及增强 DDL；预置两部合成测试电影与剧情/科幻标签；需要来源验证时再导入真实归档数据 |
| 隔离措施 | [conftest.py](../tests/conftest.py) 拒绝非 _test 外部测试库、拒绝含 public 表的测试库；每个测试结束清理其私有 schema |

本机首次运行已通过 50 项基础测试（36.40 秒）；增量增强后，由用户在 VSCode 的 neodouban 项目根目录执行：

```powershell
conda activate neodouban
python scripts/run_v2_acceptance.py
```

此命令按顺序执行正式库安全增量迁移、只读 SQL 审计、独立测试库的全部 pytest 测试及隔离性能实验。首次复现须完成 README 的数据库与配置准备，额外新建空测试库 neodouban_test；已有业务库无需重新初始化。测试不要求手动点击全部按钮；实际接口与 SQL 均被调用验证。首页静态资源属于轻量检查，并非完整浏览器端 E2E 测试。

## 2. 本机测试结果总览

| 范围 | 实际结果 | 原始证据 |
|---|---|---|
| 基础版（增强前） | 50/50 通过，36.40 秒 | [local_test_results.txt](../results/local_test_results.txt) |
| 基础用例在增强 schema 上回归 | 50/50 通过 | [v2_local_test_results.txt](../results/v2_local_test_results.txt) |
| 新增 PostgreSQL 专项用例 | 22/22 通过 | 同上 |
| **增强版总计** | **72 passed in 65.29s（100%）；0 failed、0 error、0 skipped** | [JUnit XML](../results/v2_local_test_results.xml) |
| 本机迁移和只读查询审计 | PASS；14 表、5 视图、GIN 已启用，统计异常数0 | [迁移日志](../results/v2_local_migration.txt) / [查询审计](../results/v2_local_query_audit.json) |

结果来源：实际本机 JUnit XML 中的 72 条 testcase 均无 failure/error/skipped，TXT 输出逐条标记 PASSED。XML 记录总耗时 65.286 秒，终端四舍五入为 65.29 秒。下表的实际输出依据测试代码中已通过的断言重建为可读摘要，未虚构未记录的响应正文、精确并发写入最终值或人工截图。所有预期异常（HTTP 4xx、IntegrityError、ValueError、SQLSTATE 40001）被正确触发也算测试通过。

## 3. 助教要求覆盖矩阵

| 最低测试类别 | 对应用例编号 | 已验证重点 | 状态 |
|---|---|---|---|
| 示例数据导入与查询 | T07、T37–T39、T51–T53 | 导入、清洗、查询、完整字段、证据、幂等 | 通过 |
| 用户注册与登录 | T01–T06、T41–T42、T47 | 注册登录退出、重复用户名、密码哈希、错误口令 | 通过 |
| 作品搜索与按标签筛选 | T08–T13、T40 | 关键词、标签、字面通配符、详情及不存在资源 | 通过 |
| 评分与短评发表、修改、删除 | T14–T19、T23–T26、T43、T48 | CRUD、本人身份、状态及非法输入 | 通过 |
| 数据库约束 | T20、T28–T31、T33–T36、T44–T46、T49、T54–T60、T64–T65、T70 | 重复打分/点赞/关注、禁止自关注/自赞、FK、CHECK、NOT NULL、并发唯一性 | 通过 |
| 评分统计 | T21–T22、T61–T63、T68 | 平均分、评分人数、五级分布、排行榜、来源区分、缓存刷新 | 通过 |
| 社区互动 | T27–T32、T35–T36、T49–T50、T65 | 片单增删、他人查看、点赞/取消、关注/取消及动态过滤 | 通过 |

测试编号按原 50 个基础用例在前、增强 22 个在后排列，便于对比版本；本地 pytest 实际输出先执行增强测试，因此终端顺序不同。参数化输入各对应一个独立 testcase。

## 4. 基础功能与约束：50 个回归测试

通用前置条件：每项从独立测试 schema 开始，电影1为“测试电影甲”（剧情），电影2为“测试电影乙”（科幻）；alice / bob / charlie 是合成测试账号。除特别注明的游客/失败案例，需登录的测试由辅助函数先注册登录并自动附带 CSRF。接口路径省略 /api 前缀时均指 API 路由。输入中的 uid、rid、cid 为运行时返回 ID。

| 编号 / 测试函数 | 测试步骤 | 输入 / 前置条件 | 预期输出（断言目标） | 实际输出与结果（本机） |
|---|---|---|---|---|
| T01 · `test_auth_lifecycle` | 注册；登录；查询 session；退出并再次查询 | alice / nickname=alice / testPass123 | 注册 201，登录 200；session user.id 为注册 ID；退出后 user=null | **PASS**：注册 201，登录 200；session user.id 为注册 ID；退出后 user=null（0.807 s） |
| T02 · `test_duplicate_user` | 注册 alice 后再次发起注册 | username=alice, nickname=x, password=testPass123 | HTTP 409 | **PASS**：HTTP 409（0.970 s） |
| T03 · `test_wrong_password` | 注册登录后退出；错误密码登录 | username=alice, password=wrong | HTTP 401 | **PASS**：HTTP 401（0.919 s） |
| T04 · `test_password_hash` | 注册并直接查询 users.password_hash | alice，明文口令 testPass123 | 数据库字段不等于明文 testPass123 | **PASS**：数据库字段不等于明文 testPass123（0.817 s） |
| T05 · `test_csrf` | 未携带 CSRF 请求注册 | POST /api/register；username=a；无 token | HTTP 403 | **PASS**：HTTP 403（0.725 s） |
| T06 · `test_guest` | 游客访问电影列表，再尝试评分 | GET /api/movies；PUT /api/movies/1/rating，stars=5 | 列表 HTTP 200；写操作 HTTP 401 | **PASS**：列表 HTTP 200；写操作 HTTP 401（0.665 s） |
| T07 · `test_health` | 请求健康检查接口 | GET /api/health；固定两部测试电影 | movies=2 | **PASS**：movies=2（0.656 s） |
| T08 · `test_search` | 按电影名称关键词请求列表 | GET /api/movies?q=甲 | 返回电影 ID 列表 [1] | **PASS**：返回电影 ID 列表 [1]（0.622 s） |
| T09 · `test_filter` | 按分类查询列表 | GET /api/movies?tag=2（科幻） | 返回电影 ID 列表 [2] | **PASS**：返回电影 ID 列表 [2]（0.508 s） |
| T10 · `test_search_literal` | 按百分号字面值搜索 | GET /api/movies?q=%25 | 空数组 [] | **PASS**：空数组 []（0.701 s） |
| T11 · `test_search_injection` | 将 SQL 特殊形式字符串作为 q 检索 | q="' OR 1=1 --" | 空数组 []，不扩大查询结果 | **PASS**：空数组 []，不扩大查询结果（0.509 s） |
| T12 · `test_detail` | 游客访问电影详情 | GET /api/movies/1 | 首标签剧情；rating_count=0；average_rating=null | **PASS**：首标签剧情；rating_count=0；average_rating=null（0.763 s） |
| T13 · `test_missing` | 访问不存在的电影 | GET /api/movies/99 | HTTP 404 | **PASS**：HTTP 404（0.751 s） |
| T14 · `test_rating_lifecycle` | 同一用户评分；再次评分；SQL 数行；删除 | 电影 1，stars=5→2；DELETE rating | 添加后人数=1；修改后均值=2；表行数=1；删除后人数=0 | **PASS**：添加后人数=1；修改后均值=2；表行数=1；删除后人数=0（0.812 s） |
| T15 · `test_invalid_stars[0]` | 登录并提交不合法评分 | stars=0（整数） | HTTP 400 | **PASS**：HTTP 400（0.899 s） |
| T16 · `test_invalid_stars[6]` | 登录并提交不合法评分 | stars=6（整数） | HTTP 400 | **PASS**：HTTP 400（0.797 s） |
| T17 · `test_invalid_stars[1.2]` | 登录并提交非整数评分 | stars=1.2（浮点） | HTTP 400 | **PASS**：HTTP 400（0.791 s） |
| T18 · `test_invalid_stars[True]` | 登录并提交布尔值评分 | stars=true（JSON 布尔） | HTTP 400 | **PASS**：HTTP 400（0.772 s） |
| T19 · `test_invalid_stars[5]` | 登录并提交字符串评分 | stars="5"（JSON 字符串） | HTTP 400 | **PASS**：HTTP 400（0.869 s） |
| T20 · `test_rating_constraints` | 已有5星，直接 SQL 插入重复键和超范围记录 | 同一 uid、电影1、3星；同一 uid、电影2、6星 | 两次均触发 IntegrityError | **PASS**：两次均触发 IntegrityError（0.870 s） |
| T21 · `test_stats` | 三人评分；修改第二人；删除第三人 | 5/4/3 星；4→5；删除3 | 均值4.00、3人、3星1人；4.33且5星2人/4星0人；5.00、2人 | **PASS**：均值4.00、3人、3星1人；4.33且5星2人/4星0人；5.00、2人（1.971 s） |
| T22 · `test_ranking` | 两部电影评分后获取榜单 | 电影1=3，电影2=5；GET /api/ranking | 返回 ID 顺序 [2,1] | **PASS**：返回 ID 顺序 [2,1]（1.092 s） |
| T23 · `test_review_lifecycle` | 发表、覆盖短评、读取详情、删除并查询 | 电影1；content=初始→更新；DELETE review | 更新后内容为“更新”；删除后 reviews=[] | **PASS**：更新后内容为“更新”；删除后 reviews=[]（1.015 s） |
| T24 · `test_review_owned` | alice 写短评；bob 发起删除；再查详情 | 电影1，alice 内容 A；bob DELETE review | alice 的 A 仍存在 | **PASS**：alice 的 A 仍存在（1.393 s） |
| T25 · `test_status` | 设置状态、修改、查看个人记录、删除 | 电影1；want→watched；DELETE status | 个人 statuses 首条为 watched；删除后列表为空 | **PASS**：个人 statuses 首条为 watched；删除后列表为空（1.027 s） |
| T26 · `test_bad_status` | 登录并提交非法观影状态 | status=bad | HTTP 400 | **PASS**：HTTP 400（1.041 s） |
| T27 · `test_collection` | 创建片单→添加两部电影→他人查询→移除一部→删除片单 | title=精选，description=简介；电影1 推荐，电影2 另一个 | 创建 201；他人可查2部；移除后1部；删除后404 | **PASS**：创建 201；他人可查2部；移除后1部；删除后404（1.510 s） |
| T28 · `test_collection_permission` | bob 尝试向 alice 片单添加电影和删除片单 | alice 片单 A；movie_id=1，recommendation=越权 | 两项操作均 403 | **PASS**：两项操作均 403（1.566 s） |
| T29 · `test_collection_dedup` | 向同一片单重复添加同一部电影；SQL 数行 | 电影1；推荐语 A→B | collection_items 行数=1 | **PASS**：collection_items 行数=1（0.995 s） |
| T30 · `test_like` | bob 点赞两次；直接 SQL 重复插入；取消；alice 自赞并直接插入 | alice 短评“好”；bob 与 alice 的 ID、review ID | 点赞数1→1；重复 SQL IntegrityError；取消后0；自赞 API 400、SQL IntegrityError | **PASS**：点赞数1→1；重复 SQL IntegrityError；取消后0；自赞 API 400、SQL IntegrityError（1.510 s） |
| T31 · `test_follow` | alice 关注 bob 两次；查看双方统计；SQL 重复/自关注；API 自关注；取消 | A→B、A→A；关注/粉丝、DELETE follow | 关注和粉丝各1；重复/自关注 SQL IntegrityError；自关注 API 400；取消后关注为空 | **PASS**：关注和粉丝各1；重复/自关注 SQL IntegrityError；自关注 API 400；取消后关注为空（1.429 s） |
| T32 · `test_feed` | 关注 bob；bob 发布评分与短评；charlie 发短评；查询动态 | bob 4星、短评B；charlie短评C | 仅 bob 两条动态；kind 为 rating 和 review，user_id 均为 bob | **PASS**：仅 bob 两条动态；kind 为 rating 和 review，user_id 均为 bob（1.872 s） |
| T33 · `test_transaction_rollback` | 一个事务中连续插入两个重复标签，捕获异常并查询 | name=rollback 两次 | IntegrityError；回滚后该标签数=0 | **PASS**：IntegrityError；回滚后该标签数=0（0.523 s） |
| T34 · `test_fk` | 直接插入不存在电影对应的标签关联 | movie_id=99, tag_id=1 | IntegrityError | **PASS**：IntegrityError（0.661 s） |
| T35 · `test_cascade` | alice 发短评，bob 点赞，alice 删除，再数点赞行 | 电影1、短评A、相应 review_id | review_likes 行数=0 | **PASS**：review_likes 行数=0（1.450 s） |
| T36 · `test_concurrent_like` | 两个线程各开事务同时 INSERT ON CONFLICT DO NOTHING | 同一 bob user_id、同一 alice review_id | 点赞关系行数=1 | **PASS**：点赞关系行数=1（1.856 s） |
| T37 · `test_import_idempotent` | 读取清洗数据，导入两次并比较计数 | data/processed/movies.json（10部；预置2部测试电影） | 两次计数字典相等，电影总数=样本数+2（本次12） | **PASS**：两次计数字典相等，电影总数=样本数+2（本次12）（0.713 s） |
| T38 · `test_clean_partial` | 严格模式清洗缺字段记录；部分模式清洗重复记录 | 合成电影123，简介为空、reviews=[]、重复剧情标签；重复输入两次 | 严格模式 ValueError；部分模式首条 tags=['剧情'] | **PASS**：严格模式 ValueError；部分模式首条 tags=['剧情']（0.001 s） |
| T39 · `test_import_sample_review` | 清洗并导入合成电影及示例短评；再导入 | 合成编号123、简介测试简介、短评测试短评、4星 | reviews=1、ratings=1；重复导入计数相同 | **PASS**：reviews=1、ratings=1；重复导入计数相同（0.699 s） |
| T40 · `test_ui` | 请求首页和 JS 静态资源 | GET /；GET /static/app.js | 首页正文含 NeoDouban；JS HTTP 200 | **PASS**：首页正文含 NeoDouban；JS HTTP 200（0.861 s） |
| T41 · `test_short_password` | 提交过短密码注册 | username=x, nickname=x, password=123 | HTTP 400 | **PASS**：HTTP 400（0.788 s） |
| T42 · `test_reserved_name` | 提交导入身份保留前缀注册 | username=import_x, nickname=x, password=12345678 | HTTP 400 | **PASS**：HTTP 400（0.724 s） |
| T43 · `test_blank_review` | 登录并提交纯空白短评 | content=三个空格 | HTTP 400 | **PASS**：HTTP 400（1.042 s） |
| T44 · `test_review_uniqueness` | 已有用户短评后直接插入第二条同电影短评 | alice、电影1、内容 A，再插 B | IntegrityError | **PASS**：IntegrityError（1.018 s） |
| T45 · `test_status_constraint` | 直接插非法观影状态 | alice、电影1、status=invalid | IntegrityError | **PASS**：IntegrityError（0.965 s） |
| T46 · `test_tag_uniqueness` | 直接插预置同名标签 | name=剧情 | IntegrityError | **PASS**：IntegrityError（0.688 s） |
| T47 · `test_imported_no_login` | SQL 建立禁用匿名身份，尝试登录 | import_test，password_hash=!disabled，is_imported=true；password=anything | HTTP 401 | **PASS**：HTTP 401（0.652 s） |
| T48 · `test_rating_identity` | alice 提交评分但伪造 body 用户 ID；SQL 查实际作者 | stars=5, user_id=bob 的 ID | 评分表 user_id 实为 alice 的 ID | **PASS**：评分表 user_id 实为 alice 的 ID（1.346 s） |
| T49 · `test_collection_constraint` | 创建并添加电影后，直接重复插入关联 | 片单 A、电影1，同一 collection_id/movie_id | IntegrityError | **PASS**：IntegrityError（0.891 s） |
| T50 · `test_feed_unfollow` | alice 关注 bob，bob 评分，查看动态；取消后再查询 | bob 对电影1打5星；DELETE follow | 取消前1条动态，取消后空 | **PASS**：取消前1条动态，取消后空（1.439 s） |

## 5. 数据库增强专项：22 个新测试

包含三个证据实体与新视图、原始数据核对、修订触发器、并发写入、MVCC 事务快照、物化视图实验等。以实际 PostgreSQL 约束与数据查询为判定依据。

| 编号 / 测试函数 | 测试步骤 | 输入 / 前置条件 | 预期输出（断言目标） | 实际输出与结果（本机） |
|---|---|---|---|---|
| T51 · `test_v2_schema_objects` | 在测试 schema 完成迁移并查询 information_schema | schema.sql、indexes.sql、views.sql、upgrade_v2.sql | 14 张 BASE TABLE、5 个普通 VIEW | **PASS**：14 张 BASE TABLE、5 个普通 VIEW（1.138 s） |
| T52 · `test_v2_archive_all_fields` | 严格清洗归档补充数据；导入并登记证据；SQL 校验字段、标签和对应星级 | 10部电影、30条历史星级与匿名短评摘意 | 10部有来源ID、名称、年代、导演、简介与来源评分；10部均有关联标签；30条评分匹配证据原值 | **PASS**：10部有来源ID、名称、年代、导演、简介与来源评分；10部均有关联标签；30条评分匹配证据原值（0.748 s） |
| T53 · `test_v2_import_idempotence` | 重复执行来源登记；查批次汇总与数量 | 同一原始归档 JSON 两次追加登记 | 两次批次ID相同；汇总10/30；批次数=1 | **PASS**：两次批次ID相同；汇总10/30；批次数=1（0.746 s） |
| T54 · `test_v2_source_fk` | 直接将短评证据外键改为不存在的 ID | UPDATE review_source_evidence SET review_id=-1 | IntegrityError | **PASS**：IntegrityError（0.762 s） |
| T55 · `test_v2_source_hash` | 直接篡改原文摘要格式 | original_content_sha256='bad' | IntegrityError | **PASS**：IntegrityError（0.734 s） |
| T56 · `test_v2_source_stars` | 直接篡改证据的历史星级 | original_stars=6 | IntegrityError | **PASS**：IntegrityError（0.797 s） |
| T57 · `test_v2_source_locator` | 使 CSV 证据拥有不应存在的评论 ID | locator_kind='csv', source_comment_id=999 | IntegrityError | **PASS**：IntegrityError（0.691 s） |
| T58 · `test_v2_source_locator_uniqueness` | 将多条证据改为相同源文件和行号 | archive_url='https://example.invalid', source_row=1 | IntegrityError | **PASS**：IntegrityError（0.702 s） |
| T59 · `test_v2_source_cascade` | 取编号最小的证据关联短评；删除该短评；查询证据数 | DELETE FROM reviews WHERE id=对应 review_id | 短评证据数由30降为29 | **PASS**：短评证据数由30降为29（0.670 s） |
| T60 · `test_v2_review_owner_guard` | A 发短评、B 点赞；直接改作者为B、改电影2；再改内容 | user_id=B；movie_id=2；content='edited' | 前两次 IntegrityError；改内容后读到 edited | **PASS**：前两次 IntegrityError；改内容后读到 edited（0.652 s） |
| T61 · `test_v2_full_star_distribution` | 查空电影；五人分别打1–5星；修改1为5；删除全部 | 电影1；五人星级 [1,2,3,4,5]；1→5；DELETE ratings | 初始 NULL/0人/各星0；新增均值3/5人/各星1；修改3.8/5人/[0,1,1,1,2]；删除恢复初始值 | **PASS**：初始 NULL/0人/各星0；新增均值3/5人/各星1；修改3.8/5人/[0,1,1,1,2]；删除恢复初始值（0.587 s） |
| T62 · `test_v2_rating_origin` | 导入历史样本；为指定电影新增本地5星；查来源视图 | source_subject_id='1292052'；本地5星 | 历史人数3、均值4；本地人数1、均值5 | **PASS**：历史人数3、均值4；本地人数1、均值5（0.664 s） |
| T63 · `test_v2_genre_ranking` | 两部电影关联同标签并同打5星；修改电影2，查询名次 | tag_id=1；两部皆5，电影2改3 | 初始 [1,1]；修改后 [1,2] | **PASS**：初始 [1,1]；修改后 [1,2]（0.755 s） |
| T64 · `test_v2_concurrent_rating` | 四线程各自事务 UPSERT；直接 SQL 数行并查视图 | 同一用户同电影1，stars=1/2/4/5 | 评分行数=1；最终 stars 属于 {1,2,4,5}；视图 rating_count=1 | **PASS**：评分行数=1；最终 stars 属于 {1,2,4,5}；视图 rating_count=1（0.918 s） |
| T65 · `test_v2_concurrent_follow` | 四线程同时插同一关注关系，各自事务 | 相同 follower_id、followed_id，ON CONFLICT DO NOTHING | follows 行数=1 | **PASS**：follows 行数=1（0.944 s） |
| T66 · `test_v2_transaction_snapshots[READ COMMITTED-5]` | 事务A初读2；事务B更新5并提交；A再次读取；事务外查询 | 隔离级别 READ COMMITTED；stars=2→5 | A 第二次读5，事务外读5 | **PASS**：A 第二次读5，事务外读5（0.862 s） |
| T67 · `test_v2_transaction_snapshots[REPEATABLE READ-2]` | 事务A初读2；事务B更新5并提交；A再次读取；事务外查询 | 隔离级别 REPEATABLE READ；stars=2→5 | A 第二次读2，事务外读5 | **PASS**：A 第二次读2，事务外读5（0.888 s） |
| T68 · `test_v2_materialized_refresh` | 写2星并建测试物化视图；更新为5；读实时与缓存；刷新再读 | movie_rating_stats、mv_test、stars=2→5 | 普通视图5；刷新前缓存2；刷新后缓存5 | **PASS**：普通视图5；刷新前缓存2；刷新后缓存5（0.668 s） |
| T69 · `test_v2_ddl_reapply` | 在已登记证据的测试 schema 重新执行增量 DDL | upgrade_v2.sql（apply_schema） | 短评证据数仍为30 | **PASS**：短评证据数仍为30（0.811 s） |
| T70 · `test_v2_nonnull_and_range` | 直接 SQL 插入空评分与0星评分 | stars=NULL；stars=0 | 两次 IntegrityError | **PASS**：两次 IntegrityError（0.773 s） |
| T71 · `test_v2_serializable_predicate_conflict` | 两 SERIALIZABLE 事务先查同电影评分数0，分别写入并提交 | 教学用容量1规则；不同账号对电影1写4/5星 | 恰好一个事务错误 SQLSTATE 40001；最终评分数=1 | **PASS**：恰好一个事务错误 SQLSTATE 40001；最终评分数=1（0.836 s） |
| T72 · `test_v2_evidence_backfill_atomic` | 复制原归档，将最后一条摘意改坏；在新事务注册；异常后查三表 | 末条 excerpt 追加 ' invalid test'，invalid.json | ValueError；回滚后批次1、电影证据10、短评证据30 | **PASS**：ValueError；回滚后批次1、电影证据10、短评证据30（0.705 s） |

## 6. 本机真实数据导入、增量迁移与只读审计

这些证据来自正式业务库，而非单元测试中构造的合成电影。用户分别运行初始化、原始数据导入、补充包导入以及最终验收命令，结果如下：

| 检查 | 步骤与输入 | 预期输出 | 实际结果 |
|---|---|---|---|
| 数据库连接 | python scripts/check_db.py；本地 neodouban | PostgreSQL 连接成功 | PASS；14.24 |
| 初始化 | python scripts/init_db.py；空数据库 | 11 张核心表、索引与视图 | PASS；用户终端确认 |
| 初始样本 | python scripts/import_data.py；清洗列表 | 10 电影、13 标签、29 电影标签关系 | PASS；导入时评分、短评均0 |
| 历史补充 | python scripts/apply_data_supplement.py；10 电影与30匿名历史摘意、原始五星 | 补齐样本并保留已有本地记录 | PASS；10电影、13标签、29关联、31评分、30短评 |
| 增量迁移 | run_v2_acceptance.py 调用 upgrade_database.py；业务库与归档 JSON | 原11表行数不变；新增3证据表；1批次、10/30证据 | PASS；记录31用户；电影10、评分31、短评30；5普通视图、GIN enabled |
| SQL 审计 | run_v2_acceptance.py 调用 query_database_v2.py；业务库 | 表与视图对象、来源统计与评分一致性检查 | PASS；14表、5视图、标题GIN=1、异常电影数0；CSV3条无ID，JSONL27条均有ID |
| 最终测试 | run_v2_acceptance.py 调用 pytest；独立测试库 | 基础50+增强22全部通过 | PASS；72/72，65.29秒 |
| 性能实验 | run_v2_acceptance.py 调用 benchmark_database_v2.py；独立合成样本 | 查询正确、计划与7次耗时可记录；实时/缓存变化正确 | PASS；评分2万行2.379→0.056 ms、20万行36.893→0.135 ms；见设计文档 §8 |

正式库的 31 条评分由 30 条历史评分与 1 条本地评分构成，短评为 30 条。验收时片单、点赞、关注、观影状态等正式关系表为 0 行，但对应自动测试已用独立测试数据运行通过。不得将自动测试的模拟账号或数据计入业务库来源规模。

## 7. 结论、范围及证据链接

- 72 项通过，包含要求的全部七类核心自动测试，新增事务隔离和约束专项。失败预期经过断言验证，并非忽略错误。
- 证据是本机运行记录及真实 SQL/接口断言，未逐项进行手动浏览器操作；用户此前成功浏览电影列表、详情、搜索、登录，未将未经演示验证的 UI 行为标为手工测试通过。
- 直接采集豆瓣详情时遇到 HTTP 302，后续用公开历史归档补充简介、匿名短评摘意及原始星级。测试验证的是实际已导入数据及数据库一致性，不能据此声称 30 条短评来自本次实时爬取。该采集限制须报告。
- 索引性能结果来自隔离合成样本，非真实 20 万条豆瓣评分，不代表所有工作负载的速度。详见 [数据库设计文档 §8](DATABASE_DESIGN_V2.md#8-自主扩展与数据库实测分析)。
- 部分测试验证的是最小明确断言而非穷举，例如 test_ui 不等同于每个页面交互的 E2E 验证，test_password_hash 检查存储值不等于明文。本项目为本地课程原型，不据此宣称生产级安全性。

原始本机结果文件：
- [v2_local_test_results.txt](../results/v2_local_test_results.txt)
- [v2_local_test_results.xml](../results/v2_local_test_results.xml)
- [v2_local_migration.txt](../results/v2_local_migration.txt)
- [v2_local_query_audit.json](../results/v2_local_query_audit.json)
- [v2_local_benchmark.json](../results/v2_local_benchmark.json)

其他不带 local 的 v2 日志为 AI 独立 Linux 环境运行结果（72项亦通过）；与本机 Windows 14.24 结果分开保留，不混写耗时及业务库数据量。
