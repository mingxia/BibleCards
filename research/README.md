# Research archive / 研究数据档案

三部历史著作的结构化研究成果保留在这里；它们不是网站导航结构，也不随 Next.js 静态产物公开下载。

- `nave/nave-round10.json`：5,322 条 Nave 原著主题，全量 XML 纠错版。由于文件大，GitHub 克隆后运行 `python3 scripts/restore_research.py` 从 `nave/archive/` 7 个压缩分卷恢复；SHA-256 完整性强校验。
- `nave/nave-round10-audit.json`：异常复核与修正依据；对少数难判文献保留上下文。
- `nave/nave-round11-review.json`：逐主题英文名、ID、初步分类、推荐等级及原因，很多仍待人工复核。
- `clarke/clarke-round6.json`：207 个原著节点、1,675 段、1,685 组引文，编者注释与正文分离。
- `daily-light/daily-light-round4.json`：366 天×晨晚原著共 732 单元、5,712 个经文引文组。
- `*/...audit.json`：每个清洗阶段保留独立的纠错审计。
- `scripts/`：每轮研究中的原始提取、校验、修复工具（可能需要原版来源文件）。
- `sources/`：书目来源说明，不在未经明确授权时重新发布可能受第三方数字化版权限制的扫描 EPUB 或站点 HTML。

参考出处及许可链接见项目根目录 `docs/DATA-LICENSE.md`。

- `legacy/`：旧版 V6.7 单网页原件归档，运行 `python3 scripts/restore_legacy.py` 可恢复并校验；历史 V7.0 的独立源文件尚未获取。