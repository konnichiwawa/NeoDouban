# NeoDouban v2.0 — 基于 PostgreSQL 的电影评分与兴趣社区

《当代数据库管理系统》大作业二：豆瓣系统开发。

本项目以 NeoDouban v0.1 启动包为基础，构建 Flask + PostgreSQL 的本地电影社区。重点是关系建模、数据完整性、实时评分统计、数据来源追溯，以及 SQL 查询优化和事务验证，而不是前端视觉效果。

**验收状态（2026-12-19）：Windows 本机 PostgreSQL 14.24，72 项自动化测试全部通过（65.29 s），增量迁移、只读审计与隔离性能实验均成功。** 仓库内提供完整代码、清洗数据、数据库设计文档、测试用例、AI 使用记录及原始实验日志。

## 1. 项目功能

| 功能 | 实现 |
| --- | --- |
| 作品浏览 | 电影列表、名称关键词搜索、标签筛选、详情、高分榜 |
| 用户账号 | 注册、登录、退出、个人观影记录 |
| 评分与短评 | 1–5 星评分及短评的新增、编辑、删除；想看 / 在看 / 看过 |
| 社区互动 | 创建和管理片单、添加推荐语、短评点赞、关注与粉丝、关注动态 |
| 数据库增强 | 来源证据登记、分类排行、评分来源区分、索引优化、并发控制 |

技术环境：Python 3.10、Flask、SQLAlchemy、psycopg、PostgreSQL（本机 14.24；早期独立测试环境 16.2），HTML/CSS/JavaScript，pytest。所有业务数据存储在 PostgreSQL。

## 2. PostgreSQL 核心设计

- **14 张关系表**：11 张业务表，3 张来源证据表；使用主键、外键及关联表表达一对多、多对多关系。
- **5 个普通视图**：评分统计、点赞统计、评分来源分析、分类排行、导入批次汇总。评分增删改后实时统计，无需维护冗余平均分或计数。
- **15 个显式索引（本机已启用）**：11 个基础 B-tree、3 个增强 B-tree、1 个可选 pg_trgm GIN；主键 / UNIQUE 自动索引另计。
- **数据库约束与事务**：组合主键防止重复评分、点赞和关注；CHECK 限定合法取值；触发器阻止自赞及短评作者/电影重分配；原子 UPSERT、事务回滚与并发测试。
- **来源证据**：批次 SHA-256、来源定位、原历史星级和摘要哈希；增量登记保留业务数据。

详细字段字典、完整 ER 图、约束、索引与设计决策见 [数据库设计文档](docs/DATABASE_DESIGN_V2.md)。

## 3. 快速复现（从 GitHub 仓库开始）

以下为首次在新的本地 PostgreSQL 实例准备本项目的顺序。已有 NeoDouban v1.0 数据库的用户请参考 [增量升级说明](README_V2.md)，**不要重建现有库**。

### 3.1 获取代码及安装环境

在 VSCode PowerShell：

```powershell
git clone https://github.com/konnichiwawa/NeoDouban.git
cd NeoDouban
conda create -n neodouban python=3.10 -y
conda activate neodouban
python -m pip install -r requirements.txt
python -m pip check
```

如果已下载代码，直接在含 `run.py` 的项目根目录操作。如果已存在 conda 环境，跳过创建命令。

### 3.2 创建两个独立空数据库

先启动 PostgreSQL 服务。使用 pgAdmin Query Tool 连接维护库 `postgres`，**分别单独执行**：

```sql
CREATE DATABASE neodouban;
```

```sql
CREATE DATABASE neodouban_test;
```

第一个是正式演示库，第二个是自动化测试与合成性能实验专用库。用户应对其拥有必要的建表、建 schema 和读写权限；已有同名库时先核对用途，不清空其他课程库，不重建已有业务库。测试库的 public schema 必须没有业务表。不要在事务块中执行 CREATE DATABASE。

### 3.3 本地连接配置

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
code .env
```

设置 `DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`DB_NAME=neodouban`。可用以下命令生成随机会话密钥，将结果填写到 `SECRET_KEY`：

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

环境变量优先于 .env；真实 .env 仅留在本机，不提交密码、密钥或连接凭据。SECRET_KEY 留空时，重启服务会使原会话失效。

### 3.4 初始化、导入并升级

确认连接的是新建业务库，再按顺序执行：

```powershell
python scripts/check_db.py
python scripts/init_db.py
python scripts/import_data.py
python scripts/upgrade_database.py
```

初始化创建 11 张核心表、索引和视图；默认导入文件 `data/processed/movies.json` 已包含补充后的 10 部电影与 30 条历史评分/短评；增强脚本新增 3 张证据表、3 个视图以及索引，登记原始来源信息。无需再次联网爬取、安装单独的补充 ZIP 或重建数据库。初始化只能执行一次；导入和增量升级可以重复执行且不会重复追加相同样本。

pg_trgm 是可选增强：本机已启用。如果其他环境缺少此扩展或权限，迁移会明确报告，原有标题搜索仍可使用；使用正常 PostgreSQL 安装渠道配置扩展。

### 3.5 启动并演示

```powershell
python run.py
```

- 访问首页：<http://127.0.0.1:5000>
- 数据库健康检查：<http://127.0.0.1:5000/api/health>

可注册两个测试账号，演示作品检索、评分修改、短评、片单、点赞、互相关注及动态。导入的匿名历史用户禁止登录，不需要知道原用户真实身份。

## 4. 测试与复现实验

完成 §3.2（专用测试库已创建）和 §3.4 后，在另一个 VSCode 终端激活环境并运行：

```powershell
conda activate neodouban
python scripts/run_v2_acceptance.py
```

脚本依次检查测试库、执行安全增量迁移、只读 SQL 查询审计、pytest 与隔离性能实验。自动化测试创建临时 schema 并清理，拒绝在正式业务库中执行合成测试。运行会更新本地的 `results/v2_local_*`；既有仓库日志保留了原验收结果，耗时会随硬件、数据量、缓存及 PostgreSQL 配置变化。

### 本机实测结果

| 验收指标 | Windows / PostgreSQL 14.24 |
| --- | --- |
| 增强前自动化基础测试 | 50 / 50，通过 |
| 增强版自动化回归与专项测试 | **72 / 72，通过（65.29 s）** |
| 业务库对象 | 14 张表、5 个普通视图、GIN 已启用 |
| 来源证据 | 1 批、10 条电影证据、30 条短评证据 |
| 评分统计一致性 | 0 部电影存在统计异常 |
| 增量迁移 | 原 11 张业务表行数保持不变 |

独立合成样本上的评分聚合查询（每项预热后 7 次测量，Execution Time 中位数）：

| 合成评分行数 | 无索引 | B-tree | 相对速度 |
| ---: | ---: | ---: | ---: |
| 20,000 | 2.379 ms | 0.056 ms | 42.5× |
| 200,000 | 36.893 ms | 0.135 ms | 273.3× |

本机性能实验还覆盖 3 万 / 10 万条合成片名的 B-tree、GIN 子串查询对比，以及普通视图与物化视图的性能及一致性取舍；测试还验证 READ COMMITTED、REPEATABLE READ、SERIALIZABLE 冲突、并发唯一性与回滚。上述数据量是隔离实验生成的合成数据，**不是豆瓣实际采集规模**，不保证所有查询均能达到这些加速倍率。

原始证据：

- [本机测试日志 TXT](results/v2_local_test_results.txt) · [JUnit XML](results/v2_local_test_results.xml)
- [本机迁移日志](results/v2_local_migration.txt) · [本机查询审计](results/v2_local_query_audit.json)
- [本机性能实验 JSON](results/v2_local_benchmark.json)（包含逐次耗时及执行计划）
- [测试用例与结果文档](docs/TEST_REPORT_V2.md)

不带 `local` 的部分旧日志属于早期独立 Linux PostgreSQL 16.2 测试，应与本机结果区分。

## 5. 数据来源及范围

- 基础条目由豆瓣公开 Top 250 列表直接采集：10 部电影、13 个标签及 29 条电影标签关系。
- 详情页的 HTTP 302 访问限制导致直接采集未完成。简介依据公开历史档案改写，30 条短评为明确标注的匿名历史摘意，五星取对应档案原值，并非本次实时爬取的短评原文。
- 27 条 JSONL 记录具备原评论 ID，3 条《霸王别姬》CSV 记录仅按同名文件和电影信息核验，缺失的原评论 ID 保留为 NULL；不声称所有记录均为 ID 精确匹配。
- 豆瓣来源十分制总体评分与站内五星评分分开存储；站内统计不代表豆瓣总体人群。验收时本机业务库额外含 1 条本地评分，总计 31 条评分、30 条短评；新库直接导入的历史样本为 30 条评分、30 条短评。
- 原始文件、清洗文件、来源定位和哈希随仓库提供。采集限制及处理过程详见 [数据来源说明](docs/DATA_SUPPLEMENT.md)。是否符合助教对直接采集部分短评的具体口径，须如实说明。

## 6. 代码结构

```text
NeoDouban/
├── app/          Flask 后端、极简前端
├── data/         原始公开数据、清洗样本及来源文件
├── database/     schema.sql、indexes.sql、views.sql、upgrade_v2.sql
├── docs/         数据库设计、ER 图、API、测试用例和 AI 使用过程
├── scripts/      采集、清洗、导入、迁移、审计及性能实验
├── tests/        50 项基础测试 + 22 项数据库专项测试
├── results/      本机及早期独立环境的真实实验结果
├── .env.example  配置示例（无真实密码）
├── requirements.txt
└── run.py
```

## 7. 提交文档导航

| 内容 | 文件 |
| --- | --- |
| 数据库设计（最新版） | [DATABASE_DESIGN_V2.md](docs/DATABASE_DESIGN_V2.md) |
| 完整 ER 图 | [PNG](docs/ER_DIAGRAM_V2.png) · [SVG](docs/ER_DIAGRAM_V2.svg) |
| PostgreSQL 建表与增强 | [schema.sql](database/schema.sql) · [upgrade_v2.sql](database/upgrade_v2.sql) |
| API 说明 | [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) |
| 测试用例（最新版） | [TEST_REPORT_V2.md](docs/TEST_REPORT_V2.md) |
| AI 使用过程 | [基础开发](docs/AI_USAGE_LOG.md) · [数据补充](docs/AI_USAGE_SUPPLEMENT.md) · [数据库增强](docs/AI_USAGE_V2.md) |
| 数据来源 | [DATA_SUPPLEMENT.md](docs/DATA_SUPPLEMENT.md) |
| 旧版本增量升级 | [README_V2.md](README_V2.md) |

本仓库的旧版设计、测试、实验和项目报告草稿用于保留开发过程；阅读和验收以 v2.0 最新设计/测试文档与本机 `v2_local_*` 日志为准。正式项目完成报告另行提交至水杉，报告开头注明仓库地址，并如实记录 AI 使用、实际本人操作与设计审核。

仓库地址：<https://github.com/konnichiwawa/NeoDouban>
