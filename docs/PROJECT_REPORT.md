仓库地址：【待本人上传后填写实际 GitHub URL；提交前必须更新】

# NeoDouban：基于 PostgreSQL 的电影评分与兴趣社区系统
## 当代数据库管理系统 大作业二 项目完成报告（待本机验收）

## 一、项目目标

本项目根据课程大作业用户需求，选择电影作为单一作品类型，构建可本地运行的电影评分与兴趣社区原型。重点不是复刻豆瓣界面，而是将浏览检索、评分短评、片单与社交关系转换为规范的 PostgreSQL 数据模型，并通过约束、事务、视图与测试保证业务逻辑正确。前端采用原创建立的简易网页，后端使用 Python Flask 和 SQLAlchemy，所有业务数据持久化到 PostgreSQL。

## 二、系统设计及核心 API

系统采用浏览器－Flask API－数据库三层结构。游客可浏览电影、关键词与标签筛选、详情、榜单、公开片单；注册用户登录后标记观影状态、发表并修改或删除评分和短评、管理片单、点赞、关注和查看关注动态。接口以 session 确认用户身份，不信任客户端自报的 user_id；写操作校验 CSRF，使用绑定参数和事务。

| 核心模块 | API | 设计 |
|---|---|---|
| 用户 | POST /api/register、/login、/logout | 唯一用户名；密码哈希；会话 |
| 作品 | GET /api/movies、/movies/{id} | 绑定关键词、标签 EXISTS 过滤、详情聚合 |
| 评分与短评 | PUT/DELETE /api/movies/{id}/rating、/review | 一个用户对作品仅一条评分、短评；独立更新 |
| 观影状态 | PUT/DELETE /api/movies/{id}/status | 想看、在看、看过 |
| 统计 | GET /api/ranking | 动态聚合、按平均分排名 |
| 片单 | GET/POST /api/collections；PUT/DELETE /api/collections/{id}/items/{mid} | 片单所有者权限、复合键 |
| 社区 | PUT/DELETE /api/reviews/{id}/like、/users/{id}/follow | 防重复、自赞、自关注 |
| 个人记录 | GET /api/me、/feed | 用户记录与关注动态 UNION ALL |

完整 API 见 docs/API_DOCUMENTATION.md。

## 三、PostgreSQL 设计要点

数据库包含 11 张表：users、movies、tags、movie_tags、ratings、reviews、watch_status、collections、collection_items、review_likes、follows。实体表与关联表分离，避免标签、片单明细和用户关系重复存储；评分、短评、状态分表以允许独立增删改。ER 图与逐字段数据字典详见 docs/DATABASE_DESIGN.md。

采用主键、外键、非空、唯一、范围 CHECK、复合主键以及跨表触发器保证完整性。对评分使用 (user_id,movie_id) 作为复合主键，更新原记录而不是追加重复记录；点赞与关注使用复合键，使 并发 ON CONFLICT DO NOTHING 不产生重复关系。片单明细推荐语依赖片单与电影的组合，而不能存入电影表。views.sql 中两张普通视图对评分和点赞实时聚合：无评分时平均值为 NULL、人数为 0；删除评分后统计自然更新。来源十分制评分单独保存，不冒充站内五星。

索引涵盖电影名称、标签、评分电影 ID、用户近期评分/短评、片单以及关注的反向查找。普通 B-tree 不保证加速任意子串搜索；若数据量增大，可评估 pg_trgm。评分索引对照实验在独立测试 schema 合成 20 万行，仅验证筛选 movie_id 的聚合查询，不混入正式数据。在这次单次测量中，命中 40 行，执行时间由 8.977 ms（Seq Scan）变为 0.093 ms（Bitmap Index Scan + Bitmap Heap Scan）；性能仍受数据分布与缓存影响。

## 四、数据采集与质量

2026-12-18 在 ChatGPT 工作环境正常低频访问豆瓣公开 Top 250 列表，得到 10 部真实电影，清洗后 13 个标签、29 条电影标签关联；导入两次数量一致。来源 URL、采集时间、来源十分制评分均保留在数据文件中。详情页访问返回 302，停止采集；因此实际样本缺简介与真实来源短评，当前站内评分与短评均为 0，不虚构数据或把来源总评当作单人评价。项目提供完整详情爬取、严格清洗、匿名化和正常公开页面 HTML 解析流程。最终需本人补采完整少量样本并重新导入。

来源：https://movie.douban.com/top250；详情条目链接参见 data/raw/douban_listing.json。合成测试记录与真实来源样本严格分离。

## 五、测试结果

在 ChatGPT 工作环境（Linux、Python 3.12.16、PostgreSQL 16.2）运行真实数据库连接、建表、两次导入、自动化测试。50 项 pytest 通过，包含注册登录、错误密码和 CSRF、检索、标签、评分增删改、非法评分、短评权限、星级分布、片单权限、点赞、关注、动态、约束、回滚、级联删除、并发与导入幂等。真实日志见 results/test_results.txt、test_results.xml，具体输入、期望和实际结果见 docs/TEST_REPORT.md。Windows 本机尚待复跑；浏览器启动在工作环境受阻，完整点击式验收未完成。

## 六、AI 使用过程与问题解决

AI 根据原始需求生成启动包、SQL、API、前端、爬虫、测试及文档，并通过真实运行发现 SQL 百分号占位符问题及搜索参数重名问题。前者通过可信 DDL 无参数执行和调整注释修复，后者将 SQL 辅助函数的首个形参改为 statement。索引实验的取模也改用 mod()。PostgreSQL 默认 Unix socket 不可用，改用本地 TCP 测试。原始失败和修改经过记录在 docs/AI_USAGE_LOG.md 和 results/development_issues.txt。

学生本人需实际审核、演示并记录自己修改或设计过的内容，不应把 AI 自动修改表述为个人完成。本人修改与设计： 【待核验后如实填写】。本人 Windows 环境及运行证据： 【待补充】。

## 七、结论与提交前核对

核心数据库设计、业务 API 及自动化验证已实现。仍需补齐真实简介与示例短评、对本地网页进行交互验收、学生本人核查表结构并真实填写 AI 使用总结、上传最终仓库并补充地址。这四项未闭环前不应视作正式结课提交完成。
