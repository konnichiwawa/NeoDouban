# 数据说明（2026-12-18）

- raw/douban_listing.json：真实公开 Top250 列表页，十部作品的标题、年份、导演、分类、来源总评与 URL、采集时间。
- processed/movies.json：规范化、去重后的十部电影，明确 missing 字段。详情页 302，简介、来源短评均尚未获取；缺失不伪造。
- 站内评分和来源评分独立。匿名导入身份仅用于确有来源短评或星级的数据，拒绝登录；采集时不保留来源用户名称、主页等身份信息。
- 测试中的虚构记录仅存在临时 schema，绝不混入真实样本。
- 原始详情采集日志见 results/crawl_log.txt；真实列表采集日志见 results/listing_crawl_log.txt。
- 正常补采见 README；若严格爬取成功，将覆盖 processed/movies.json 后重新导入；严禁将开发模式缺失数据当作最终完整数据。
