# NeoDouban v2.0 — 基于 PostgreSQL 的电影评分与兴趣社区

《当代数据库管理系统》第二个大作业。以原 NeoDouban v0.1 启动包为基础扩展，原创 Flask + PostgreSQL 后端和极简前端。**当前增强版：核心功能、10 部电影、30 条历史短评摘意和历史星级已准备；正式交付仍需本机 v2 验收、个人审核和实际仓库地址。**

已经有 v1.0 的用户，直接参考 [README_V2.md](README_V2.md) 执行一次增量升级；不要重建数据库。

## 1. 项目功能与状态

- 游客：电影列表、名称关键词搜索、标签筛选、详情、实时榜单、公开片单。
- 用户：注册、登录、退出、观影状态、评分/短评增删改、个人记录、片单增删、点赞/取消、关注/取消、关注/粉丝、关注动态。
- PostgreSQL：14 张关系表（11 核心 + 3 来源证据）、5 个普通视图、14 个基础显式索引与可选的 GIN 索引、跨表自赞触发器、复合键与级联删除。所有业务数据均在 PostgreSQL。
- 爬虫、清洗与事务化幂等导入；真实采集源为豆瓣 Top 250，未伪造原始短评或星级。
- 独立 PostgreSQL 16.2 集成测试、数据导入复测和索引实验；见 results/ 和 docs/TEST_REPORT_V2.md。

## 2. Windows + VSCode 本机运行

建议把 ZIP 解压到**新目录**，打开内层含本 README 的 NeoDouban 文件夹。不要覆盖原启动包或其他课程目录。

在 VSCode PowerShell：

```powershell
conda activate neodouban
python --version
python -m pip install -r requirements.txt
python -m pip check
```

如未创建环境，先执行 `conda create -n neodouban python=3.10 -y`。通过 Ctrl+Shift+P → Python: Select Interpreter 选 neodouban。

### 创建空数据库

使用你已有的 PostgreSQL 服务（建议 14+），pgAdmin Query Tool 连接维护库 postgres，执行：

```sql
CREATE DATABASE neodouban;
```

如果同名数据库已经存在且有表，**不要删除或重新初始化**它，按照已有项目增量升级流程操作。不要在任何旧 Lab 数据库运行初始化。

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
code .env
```

填写自己的 DB_USER、DB_PASSWORD、DB_HOST 与 DB_PORT。环境变量优先于 .env。SECRET_KEY 可运行 `python -c "import secrets; print(secrets.token_hex(32))"` 生成后粘贴至 .env；不要提交 .env，也不要截图数据库密码。留空时每次启动生成随机密钥，重新启动后需要重新登录。

```powershell
python scripts/check_db.py
python scripts/init_db.py
python scripts/import_data.py
python scripts/apply_data_supplement.py
python scripts/run_v2_acceptance.py
python run.py
```

打开 http://127.0.0.1:5000 ，健康检查 http://127.0.0.1:5000/api/health 。首次初始化在一个事务执行三个 SQL 文件；重复初始化会拒绝，不会删已有数据。导入可重复执行且不重复增加记录。清洗文件含 10 部完整电影；补充包提供 30 条历史短评摘意及其原始五星。注册两个本地账号，各自打分、短评、关注、点赞与创建片单，即可演示完整功能。

## 3. 数据采集、归档补充与来源

实际直接采集了豆瓣 Top250 列表；详情页的 302 阻止继续采集，因此补充数据来自公开历史归档，非实时爬取。简介为改写概述、短评为匿名摘意、星级为档案原值。可复现来源、清洗、导入及增量登记详见 docs/DATA_SUPPLEMENT.md 与 README_V2.md。保留原采集脚本与结果，禁止绕过访问限制。

## 4. 测试（独立测试库，不改变业务数据）

在 pgAdmin 新建空库：

```sql
CREATE DATABASE neodouban_test;
```

运行 `python scripts/run_v2_acceptance.py` 自动使用 .env 连接原业务库及 neodouban_test，保存测试、只读查询与性能实验输出。测试只创建临时 schema；拒绝包含业务表的测试库。禁止对正式库跑合成实验。

## 5. 文档与最终提交

- database/schema.sql / indexes.sql / views.sql / upgrade_v2.sql：数据库结构。
- docs/DATABASE_DESIGN_V2.md 与 ER_DIAGRAM_V2.png：完整设计、字段字典、约束、索引与统计说明。
- docs/API_DOCUMENTATION.md：核心 API。
- docs/AI_USAGE_LOG.md、AI_USAGE_SUPPLEMENT.md、AI_USAGE_V2.md：实际 AI 使用过程；学生后续真实审阅、修改及结论需本人填写。
- docs/TEST_REPORT_V2.md：测试输入、期望、实际。
- docs/PROJECT_REPORT.md：项目完成报告草稿；仓库 URL、个人修改记录与最终本机验收尚需补齐；处理来源限制与新增实验内容。
- data/raw 与 data/processed：真实公开列表与清洗结果；tests 的合成用例不作为来源数据。
- results：真实自动化日志（Linux 工作环境），不是 Windows 本机结果。

最终：Git 仓库上传完整代码、数据、文档与测试结果；水杉上传完成报告，开头写实际仓库地址。先检查课程平台截止日期及文件格式要求。不要上传数据库密码、本机私密信息、虚拟环境或数据库数据目录。

