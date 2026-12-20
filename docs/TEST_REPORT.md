# 测试报告（真实执行）

环境：Linux、Python 3.12.16、PostgreSQL 16.2（实际数据库 TCP），pytest 9.2。2026-12-18。各用例在独立测试 schema 内执行，自动构造的用户和电影并不是真实来源数据。

共 50 个用例；50 个通过。实际日志 test_results.txt / XML。

| 序号 | 测试用例 | 步骤和输入 | 预期输出 | 实际结果 |
|---:|---|---|---|---|
| 1 | `test_auth_lifecycle` | 注册 alice，登录，然后退出 | session 有用户 ID，退出后 user=null | PASS（断言匹配） |
| 2 | `test_duplicate_user` | 再次注册 alice | HTTP 409 | PASS（断言匹配） |
| 3 | `test_wrong_password` | 退出后用错误口令登录 | HTTP 401 | PASS（断言匹配） |
| 4 | `test_password_hash` | 注册 alice，SQL 查 password_hash | 数据库值不等于明文口令 | PASS（断言匹配） |
| 5 | `test_csrf` | 未带 CSRF token POST 注册 | HTTP 403 | PASS（断言匹配） |
| 6 | `test_guest` | 游客 GET 电影并 PUT 评分 | 列表 200，评分 401 | PASS（断言匹配） |
| 7 | `test_health` | GET /health；测试库含 2 部电影 | movies=2 | PASS（断言匹配） |
| 8 | `test_search` | 搜索关键词 甲 | 只返回 ID 1 | PASS（断言匹配） |
| 9 | `test_filter` | 选择标签 ID 2 | 只返回电影 ID 2 | PASS（断言匹配） |
| 10 | `test_search_literal` | 搜索百分号 | 按字面匹配，空结果 | PASS（断言匹配） |
| 11 | `test_search_injection` | 输入 SQL 注入形式字符串 | 仅当文字检索，空结果 | PASS（断言匹配） |
| 12 | `test_detail` | GET 电影 1 | 标签剧情、零评分人数、均值 NULL | PASS（断言匹配） |
| 13 | `test_missing` | GET 电影 99 | HTTP 404 | PASS（断言匹配） |
| 14 | `test_rating_lifecycle` | 提交5星、更新2星、删除 | 人数 1→1→0，均值2 | PASS（断言匹配） |
| 15 | `test_invalid_stars[0]` | PUT rating，stars=0 | HTTP 400 | PASS（断言匹配） |
| 16 | `test_invalid_stars[6]` | PUT rating，stars=6 | HTTP 400 | PASS（断言匹配） |
| 17 | `test_invalid_stars[1.2]` | PUT rating，stars=1.2 | HTTP 400 | PASS（断言匹配） |
| 18 | `test_invalid_stars[True]` | PUT rating，stars=True | HTTP 400 | PASS（断言匹配） |
| 19 | `test_invalid_stars[5]` | PUT rating，stars=5 | HTTP 400 | PASS（断言匹配） |
| 20 | `test_rating_constraints` | 数据库直接重复评分及6星 | 两个 IntegrityError | PASS（断言匹配） |
| 21 | `test_stats` | 三人5/4/3，改第二人5，删第三人 | 4.00/3人→4.33/3人→5.00/2人，分布正确 | PASS（断言匹配） |
| 22 | `test_ranking` | 电影1=3星，电影2=5星 | 排名 ID [2,1] | PASS（断言匹配） |
| 23 | `test_review_lifecycle` | 短评 初始→更新→删除 | 更新内容正确、删除后空 | PASS（断言匹配） |
| 24 | `test_review_owned` | bob 删除 alice 的电影短评 | alice 短评保持 A | PASS（断言匹配） |
| 25 | `test_status` | 想看→看过→清除 | watched，后无记录 | PASS（断言匹配） |
| 26 | `test_bad_status` | 状态 bad | HTTP 400 | PASS（断言匹配） |
| 27 | `test_collection` | 创建片单、添加2部、他人访问、移除、删除 | 他人可见两部→一部，删后404 | PASS（断言匹配） |
| 28 | `test_collection_permission` | bob 修改与删除 alice 片单 | 两次403 | PASS（断言匹配） |
| 29 | `test_collection_dedup` | 同一片单同一电影添加 A 再 B | 明细仅1行 | PASS（断言匹配） |
| 30 | `test_like` | bob 点赞两次；直接重复插入；取消；alice 自赞 | 点赞1→1→0，重复与自赞拒绝 | PASS（断言匹配） |
| 31 | `test_follow` | 关注两次、直接重复、自关注、取消 | 仅一条关系，粉丝/关注正确，自关注拒绝，取消后空 | PASS（断言匹配） |
| 32 | `test_feed` | alice关注bob，bob和charlie发布动态 | 仅bob的评分与短评共2条 | PASS（断言匹配） |
| 33 | `test_transaction_rollback` | 同事务两次插入同名标签 | 异常回滚，不残留 | PASS（断言匹配） |
| 34 | `test_fk` | 为不存在电影99插入标签 | IntegrityError | PASS（断言匹配） |
| 35 | `test_cascade` | bob点赞alice短评，alice删除短评 | 点赞记录级联删除 | PASS（断言匹配） |
| 36 | `test_concurrent_like` | 两线程并发 INSERT ON CONFLICT 同一点赞 | 计数=1 | PASS（断言匹配） |
| 37 | `test_import_idempotent` | 导入真实清洗列表两次 | 两次计数一致，电影数为样本+2 | PASS（断言匹配） |
| 38 | `test_clean_partial` | 合成缺失简介/短评且重复标签 | 严格模式失败；部分模式去重 | PASS（断言匹配） |
| 39 | `test_import_sample_review` | 独立测试样例一条4星短评，导入两次 | 一条评分一条短评，计数一致 | PASS（断言匹配） |
| 40 | `test_ui` | GET / 与 /static/app.js | 主页含 NeoDouban，JS 200 | PASS（断言匹配） |
| 41 | `test_short_password` | 注册口令123 | HTTP 400 | PASS（断言匹配） |
| 42 | `test_reserved_name` | 注册 import_x | HTTP 400 | PASS（断言匹配） |
| 43 | `test_blank_review` | 短评仅空格 | HTTP 400 | PASS（断言匹配） |
| 44 | `test_review_uniqueness` | 直接插入同用户同电影第二条短评 | IntegrityError | PASS（断言匹配） |
| 45 | `test_status_constraint` | 直接插入 invalid 状态 | IntegrityError | PASS（断言匹配） |
| 46 | `test_tag_uniqueness` | 直接插入重复剧情标签 | IntegrityError | PASS（断言匹配） |
| 47 | `test_imported_no_login` | 匿名导入身份尝试登录 | HTTP 401 | PASS（断言匹配） |
| 48 | `test_rating_identity` | alice 评分时额外传 user_id=bob | 数据库实际 user_id=alice | PASS（断言匹配） |
| 49 | `test_collection_constraint` | 直接插入重复片单电影关系 | IntegrityError | PASS（断言匹配） |
| 50 | `test_feed_unfollow` | alice关注bob，bob评分，alice取消 | 原有一条动态，取消后空 | PASS（断言匹配） |

## 数据导入真实核对
正式演示空库导入 10 部电影、13 个标签、29 条关联，来源短评与站内评分均为 0；重复导入后的数量保持一致。见 postgresql_run.txt。这里的 0 是详情采集缺失的真实状态，不可称为需求全部满足。

## 索引性能实验
独立 schema 合成 200,000 条记录，筛选 movie_id=1234，命中 40 行。执行计划：无索引 Seq Scan，建立 B-tree 后 Bitmap Index Scan + Bitmap Heap Scan。实际单次执行时间以 index_benchmark.txt 为准（此次 8.977 ms → 0.093 ms）；缓存、硬件、数据分布均会影响时间，不作为真实电影样本或生产性能结论。

## 未完成验收
浏览器启动失败于本环境 chromium 二进制缺失；API 与静态资源得到真实测试，JS 语法检查通过，实际浏览器可操作性还需用户 Windows 本机验证。来源简介、源短评采集未完成。
