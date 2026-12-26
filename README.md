# 卡片圣经 · BibleCards

<img src="public/icons/icon.svg" width="88" alt="BibleCards logo" />

**版本：1.0.0-alpha（首个正式版本验收中）**

> 一张卡片，一段经文，一刻陪伴。One card. One passage. A moment with Scripture.

一个非商业、隐私优先、为长者与阅读困难者设计的中文圣经听读应用。历史测试原型单 HTML 网页 V6.7 的全部 **66 卷、16,255 张卡片**已经迁入 Next.js 工程；全量研究资料独立存档。

## 当前功能（1.0.0-alpha 首批迁移）

- 完整中文圣经卡片阅读；横向原序、纵向随机；主题选择后纵向随机范围受主题限制（横向原序不变）。
- 正式主题阅读直接使用 `public/data/topic-library.json`：37 个审核主题、620 个独立经文段落、732 条主题关系；显示、分页、朗读及收藏使用精确经文行，不再生成或加载旧候选主题格式。
- 732 篇正式每日晨晚读，5,712 组原著引用：逐经文行精确映射、保留原著顺序及重复、合并节例外明确标注；打开应用后按设置时间提示，进入当天阅读序列后可返回原位置。
- 本机浏览器 TTS 单读/连读、逐节高亮、语音实际启动后计时；支持字号、语速、定位、收藏、最近7天听读记录。
- 完全静态导出；Service Worker 缓存应用静态资源及三份数据，完成首次在线加载后支持离线；无登录、服务端数据库、广告或跟踪。

**注意**：浏览器关闭后无法可靠发送定时提醒；应用仅能在打开时进行晨晚读提示。Android 本地定时提醒将在原生封装阶段实现。正式主题数据已接入阅读器；生产构建和 Chromium 回归已通过。晨昏读经已切换至正式精确引用库；真机语音与来源许可仍是 1.0 发布门槛，详见发布验收文档。

## 安装与开发

```bash
npm ci
npm run dev
```

应用所需 JSON 位于 `public/data/`。若只检出 GitHub 上的源码而缺少数据，运行 `npm run import:data` 前先把旧版 `听读圣经-V6.7-*.html`、`nave-round10.json`、`nave-round11-review.json`、`daily-light-round4.json`、`clarke-round6.json` 等放入 `legacy-sources/`。数据生成脚本支持 `python3 scripts/build_data.py --source ./legacy-sources`，依赖 `beautifulsoup4`。验证：`npm run test:data`。

正式主题库由已合并的审核档案再生，不需运行旧版导入程序：`npm run build:topics`；只验证已提交的产物：`npm run test:topics`。来源、精确边界和阅读器接入约定见 [docs/TOPIC-LIBRARY-V1.md](docs/TOPIC-LIBRARY-V1.md)。晨昏正式库再生：`npm run build:daily`，校验：`npm run test:daily`；见 [docs/DAILY-LIBRARY-V1.md](docs/DAILY-LIBRARY-V1.md)。

```bash
npm run check:release
npm start
```

`npm start` 在 localhost:3000 提供静态预览（不是 `next start`）。正式验收步骤见 [docs/RELEASE-ACCEPTANCE.md](docs/RELEASE-ACCEPTANCE.md)。静态资源生成在 `out/`，可部署到支持静态目录的 Cloudflare 部署配置中。正式 Cloudflare Workers 的部署自动化另行配置，不要将本仓库直接视为已上线。

## 架构

- `app/`：主阅读界面、样式、PWA metadata。
- `public/data/`：运行时使用的完整圣经 / 精选主题 / 732 篇晨晚读，**仅**这些数据进入网站静态下载资源。
- `research/`：三部著作的完整结构化研究库、逐轮纠错审计、主题全量审核档案；**不**包含在站点部署产物中。Nave 19MB 大文件在 GitHub 中以压缩 Base64 分卷保存，运行 `python3 scripts/restore_research.py` 可恢复原始 JSON 并校验 SHA256。上一代完整单 HTML V6.7 也以归档保留，可运行 `python3 scripts/restore_legacy.py` 恢复。
- `scripts/`：可重复执行的来源转换工具。
- `docs/`：产品边界与数据许可说明。
- `tests/`：校验完整性与编号映射。

## 研究数据

- Nave：5,322 主题，全量 XML 转换与多轮编号纠错成果；第十一轮全量审核档案单独保存。
- Clarke：207 结构化节点，1,675 段，逐条经文与 36 则编者注释分开保存。
- Daily Light：366 天 × 早晚两篇 = 732 个按原著顺序编排的读经单元。

## 授权与来源

请先阅读 [docs/DATA-LICENSE.md](docs/DATA-LICENSE.md)。应用代码、中文译本、NEUU 数据集、CCEL 数字转录及未来真人语音**不是同一份许可证**。在最终核准前，不应把全部研究内容直接标记为 MIT 或 AGPL。

## 开发原则

每批完成后使用独立 PR 保存、检查数据、再合并；不调用 GitHub Actions 作为数据正确性的替代品。
