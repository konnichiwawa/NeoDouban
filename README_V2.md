# NeoDouban v2.0 — PostgreSQL 数据库增强包

**本包是增量补丁，不是新的完整项目。** 先前 v1.0 及数据补充包已安装、本机 10 部电影/30 条历史短评已导入时适用。

## 一、本机升级（仅需一个命令）

1. 停止运行中的 Flask（终端 Ctrl+C），保留 PostgreSQL 服务运行。
2. 解压 ZIP **到已有内层 NeoDouban 项目根目录**（含 requirements.txt、run.py、.env）。合并目录；仅 tests/conftest.py 是既有同名文件，需要覆盖，使 50 项原有测试也在 v2.0 schema 上执行；README.md 更新版本说明。不要重建库、不要覆盖 .env 或重新导入数据。
3. 已有专用空库 neodouban_test（用户原已创建）。如果没有，使用 pgAdmin 或 psql 连接 postgres 创建空库，禁止清空已有数据。
4. VSCode PowerShell：

```powershell
conda activate neodouban
python scripts/run_v2_acceptance.py
```

脚本依次检查专用测试数据库、事务化增量升级、只读 SQL 查询核验、全部 pytest、独立性能实验，保存本机文件 results/v2_local_*。不会将合成数据写入正式库。pg_trgm 不可用或权限不足时明确报告 GIN 跳过，普通搜索继续使用；如需要 GIN，请检查 PostgreSQL 安装中的 contrib/扩展权限，切勿下载随意来源的 DLL。

完成后：

```powershell
python run.py
```

网站原 API 功能及业务数据不变。新增设计主要通过 PostgreSQL 数据库、只读查询和测试展示，不要求前端复杂化。

## 二、从最终仓库全新复现（其他同学/助教）

在全新的空数据库 neodouban 和 neodouban_test 上，配置 .env（见 .env.example，不提交真实密码），先安装 requirements.txt，再依次执行：

```powershell
python scripts/check_db.py
python scripts/init_db.py
python scripts/import_data.py
python scripts/apply_data_supplement.py
python scripts/run_v2_acceptance.py
python run.py
```

如果正式库已存在，**不得执行 init_db.py 重建**。原始清洗后的 movies.json 应为补充后的 10 部完整电影。导入脚本可重复；补充脚本和升级脚本也可重复执行。直接访问豆瓣详情页曾遭 302；简介和短评是历史档案整理结果，不冒充本次爬取。见 docs/DATA_SUPPLEMENT.md 和数据证据 JSON。

## 三、文件说明

- database/upgrade_v2.sql：3 张源证据表、3 个新增视图、3 个普通索引及 review 归属约束触发器。
- scripts/upgrade_database.py：原数据核验、事务迁移、可选 GIN 索引、去重回填；没有 DROP TABLE。
- scripts/query_database_v2.py：CTE、窗口排名、多表连接、评分来源/一致性验证。
- scripts/benchmark_database_v2.py：20k/200k 评分与 30k/100k 片名合成样本；7 次测量中位数，EXPLAIN ANALYZE BUFFERS，普通视图/物化视图对比（仅实验）。
- tests/test_database_v2.py 与 tests/conftest.py：新增 22 个测试项、原有 50 项在迁移后的结构执行。
- docs/DATABASE_DESIGN_V2.md + ER_DIAGRAM_V2.png/svg/dot：最新版完整 14 张表的数据字典和关系图，替代旧版数据库设计说明。
- docs/TEST_REPORT_V2.md：最新版测试用例输入、期望、实际结果。
- docs/DATABASE_EXPERIMENTS_V2.md：真实独立环境实验结果和解释。
- docs/AI_USAGE_V2.md：v2.0 实际 AI 使用过程及问题修复。
- results/v2_*：AI 独立环境实验和实际测试，v2_local_* 是你执行后生成的 Windows 本机结果，不要混淆。

最终报告需更新数据库设计与测试章节。原项目完成报告为待验收稿，不能直接当最终报告提交；必须填真实仓库链接、本人审核与修改说明，保留数据来源限制。
