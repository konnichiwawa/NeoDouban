# 实际运行证据

2026-12-18 ChatGPT 工作环境，Linux Python 3.12.16，PostgreSQL 16.2（pgserver 打包原生可执行文件，TCP 本地启动），并非用户 Windows。postgresql_run.txt 是连接、建表和两次导入的输出；test_results.txt/XML 是真实自动化测试；index_benchmark.txt 是独立测试库 20 万合成行的查询计划。抓取日志包含实际详情访问失败及列表成功。所有输出须与项目报告中的结论相符。

linux_reproduction.txt：最后通过 scripts/verify_linux.py 在第二个全新临时 PostgreSQL 实例重跑初始化、两次导入、50 项测试及索引对照；不同轮次的时延会变化，报告引用 index_benchmark.txt 对应那一轮。
