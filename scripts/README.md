# 脚本说明

- check_db.py / init_db.py：连接、空库事务建表
- crawl_douban.py：robots 检查、低频访问真实公开详情、失败时停止
- crawl_listing.py：公开列表部分采集，不伪造短评
- parse_saved_pages.py：正常公开可访问页面另存 HTML 后解析
- clean_data.py：标准化、过滤、校验、去重、缺失清单
- import_data.py：PostgreSQL 事务及幂等导入
- benchmark_indexes.py：独立测试库合成数据索引对照实验
- verify_linux.py：可选，临时原生 PostgreSQL TCP 实例完整复现（Linux，需 pgserver）。
- browser_smoke.py：可选浏览器交互脚本，需单独安装 Playwright 与 Chromium；仅在一次性演示库中显式设置 ALLOW_BROWSER_DEMO=1 后运行。当前工作环境浏览器二进制缺失，需要本机复验。
