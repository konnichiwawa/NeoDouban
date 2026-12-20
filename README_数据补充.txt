NeoDouban v1.0 数据补充包（不是全量替换项目）

1. 将 ZIP 内所有文件和文件夹解压到原项目的内层 NeoDouban 目录：
   C:\Users\10245\Desktop\NeoDouban_VSCode_v1.0\NeoDouban
   也就是 requirements.txt 和 run.py 所在目录。合并目录即可。
2. VSCode 中停止正在运行的网站（终端 Ctrl+C），确保 conda activate neodouban。
3. 运行：
   python scripts/apply_data_supplement.py
4. 看到 PASS 后运行 python run.py，并刷新原网站。
5. 数据来源与局限见 docs/DATA_SUPPLEMENT.md；AI 日志见 docs/AI_USAGE_SUPPLEMENT.md。

无需重建数据库，不需要重新爬取网站，不会替换 .env 或删除用户记录。
