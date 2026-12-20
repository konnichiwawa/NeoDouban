# NeoDouban v2.0 — 已有 v1.0 项目的增量升级说明

本文件仅供**已经安装 v1.0 并希望保留原业务数据库**的使用者参考。本 GitHub 仓库已整合 v1.0、数据补充和 v2.0 增强文件；全新安装请直接阅读 [主 README](README.md)，无需额外下载旧补丁。

## 1. 升级现有项目

1. 停止正在运行的 Flask（终端 Ctrl+C），保留 PostgreSQL 服务。
2. 确认项目文件为完整 v2.0 版本，并保留本机 .env；不得重建已有 neodouban 数据库。
3. 如果尚未导入历史归档补充数据，且原业务库已包含 10 部电影，在项目目录激活环境后运行 `python scripts/apply_data_supplement.py`。此前已补充完成的用户可跳过该步骤。
4. 使用 pgAdmin 连接维护库 postgres，如果没有专用测试库则单独执行 `CREATE DATABASE neodouban_test;`。测试库 public schema 不应含有业务表，不清空既有数据。
5. 在 VSCode PowerShell 执行：

```powershell
conda activate neodouban
python scripts/check_db.py
python scripts/run_v2_acceptance.py
```

该脚本安全检查库名、执行事务化增量迁移、只读审计、72 项测试及合成性能实验；不会将合成数据写入演示库或清空现有用户记录。pg_trgm 可用时建立 GIN 索引，缺少扩展或权限时报告跳过，原有搜索仍可使用。

只需进行数据库增量迁移而不做测试时，可执行 `python scripts/upgrade_database.py`（需要完成示例数据导入）。已有业务库不执行 `scripts/init_db.py`。

升级完毕后运行：

```powershell
python run.py
```

## 2. 增强实现与验收

| 增强内容 | 代码 / 文档 |
| --- | --- |
| 3 张来源证据表、3 个新增普通视图、3 个 B-tree 与可选 GIN | [增量 SQL](database/upgrade_v2.sql) · [迁移脚本](scripts/upgrade_database.py) |
| CTE、窗口排名、来源区分、一致性核验 | [只读查询脚本](scripts/query_database_v2.py) |
| B-tree / GIN / 普通与物化视图性能实验 | [性能实验脚本](scripts/benchmark_database_v2.py) |
| 22 项增强测试及 50 项原基础测试回归 | [数据库专项测试](tests/test_database_v2.py) · [基础测试](tests/test_system.py) |

本机已于 2026-12-19 完成 Windows PostgreSQL 14.24 全套验收：72/72 通过（65.29 秒），14 张表、5 个视图、GIN 已启用，1 批/10 条电影证据/30 条短评证据。历史独立 Linux PostgreSQL 16.2 结果保留作开发记录，不能和本机日志混淆。

- [最新数据库设计与本机性能分析](docs/DATABASE_DESIGN_V2.md)
- [最新测试用例文档](docs/TEST_REPORT_V2.md)
- [本机迁移日志](results/v2_local_migration.txt)
- [本机测试结果](results/v2_local_test_results.txt)
- [本机查询审计](results/v2_local_query_audit.json)
- [本机性能实验](results/v2_local_benchmark.json)
- [数据来源及限制](docs/DATA_SUPPLEMENT.md)
- [数据库增强阶段 AI 使用过程](docs/AI_USAGE_V2.md)

旧版补充说明和报告草稿保留为历史开发材料。正式提交以主 README 导航的最新文档及水杉最终项目报告为准。
