# 核心 API 说明

基址 http://127.0.0.1:5000/api 。GET 返回 JSON，写操作 JSON 请求体。先 GET /session 获取 csrf，将其放入 X-CSRF-Token；登录、退出时令牌轮换。浏览器已处理令牌和 session cookie。写请求 401 未登录、403 权限/CSRF、400 输入校验、404 资源不存在、409 数据约束冲突、503 数据库错误。所有写入在 PostgreSQL 事务中完成。

| 方法 | 路径 | 输入 | 输出/权限 |
|---|---|---|---|
| GET | /health | 无 | 数据库名和电影数 |
| GET | /session | 无 | user、csrf |
| POST | /register | username,nickname,password | 新用户（201），口令不返回 |
| POST | /login | username,password | user、csrf |
| POST | /logout | 无 | user=null、csrf；登录 |
| GET | /movies | q,tag,page | 电影分页（30 条），关键词字面匹配、标签过滤 |
| GET | /tags | 无 | 标签列表 |
| GET | /movies/{mid} | 电影 ID | 详情、全部短评、点赞、星级分布、我的记录 |
| GET | /ranking | 无 | 平均分降序、人数降序、ID 稳定排序 |
| PUT/DELETE | /movies/{mid}/rating | stars=1..5 / 无 | 当前电影统计；登录、只能操作本人 |
| PUT/DELETE | /movies/{mid}/review | content / 无 | 保存/删除本人的短评 |
| PUT/DELETE | /movies/{mid}/status | status=want/watching/watched / 无 | 本人状态 |
| PUT/DELETE | /reviews/{rid}/like | 无 | 点赞数；登录、不能自赞、幂等 |
| GET/POST | /collections | title,description（POST） | 片单列表/创建片单（201） |
| GET/DELETE | /collections/{cid} | ID | 片单详情/删除本人片单 |
| PUT/DELETE | /collections/{cid}/items/{mid} | recommendation / 无 | 仅片单创建者，添加/更新/删除电影 |
| GET | /users | 无 | 可关注本地用户与关注状态 |
| PUT/DELETE | /users/{other}/follow | 无 | 关注/取消；不允许自己及匿名导入身份 |
| GET | /me | 无 | 用户、状态、评分、短评、片单、关注、粉丝 |
| GET | /feed | 无 | 关注用户最新评分与短评（UNION ALL，最多100条） |

PUT 总是以当前登录用户为准；重复 PUT 等同更新评分/短评或保持点赞关注一次，并非重复刷分。DELETE 幂等；不存在的电影、片单、短评返回 404。查询采用绑定参数，单条 SQL 或事务中的多条 SQL 保障正确性。
