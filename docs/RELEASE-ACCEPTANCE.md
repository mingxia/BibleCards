# 1.0.0 首发验收

## 第二轮：构建

- 当前环境 Node 22.16.0 / npm 10.9.2；GitHub API 可读写，但本地 DNS 无法解析 github.com，npm 缓存为空。正式依赖安装、类型检查及生产构建尚未通过验证。
- 静态导出不能用 next start，改用本地静态预览脚本。
- 尚无 package-lock.json；在联网环境运行 npm install 后提交真实锁文件，随后使用 npm ci。

## 联网环境验收命令

```sh
npm install
npm run check:release
npm start
```

检查 localhost:3000，首次在线加载、刷新、静态资源与离线访问。构建日志及锁文件保存后才标记构建通过。不将语法检查当作生产构建。

## 后续轮次待验证

- V6.7 原型逐项对照；V7.0 原件待恢复。
- 长文本滚动与纵向随机手势冲突、键盘 Escape、经节范围定位。
- 语音中断、连续播放、页面隐藏后的计时。
- 手机与桌面、PWA 安装、离线缓存完整性。
- 主题终审及 Clarke 整合最后进行。
