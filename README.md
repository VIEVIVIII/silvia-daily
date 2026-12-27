# Silvia Daily.

The world, without the noise.

北京时间 08:00、20:00 发布。GitHub Actions 使用 UTC 00:00、12:00，调度可能延迟。手动重跑可在 Actions → Silvia Daily → Run workflow 触发。同一期只补缺。推送代码只部署现有数据。

## 本地运行

使用 Python 3.11 或更新版本，无需安装依赖。

~~~sh
python -m unittest
python collect.py
python -m http.server 8080 --directory docs
~~~

访问 http://localhost:8080/ 。首次联网打开后缓存应用和报纸。离线不含外部原文。iPhone 或 iPad 用 Safari 分享菜单中的「添加到主屏幕」。Windows 用 Edge 安装此站点。

## 发布与维护

Pages 的 Source 使用 GitHub Actions。工作流仅发布 docs，自动提交只包含 docs/news.json。所需权限为 contents:write、pages:write、id-token:write，使用 GitHub 临时令牌。不要在仓库中保存凭据或私人信息。

collect.py 的 feeds 和 queries 可调整来源。世界栏目汇集中文媒体和联合国新闻，其他栏目包含关键词匹配和 Google 新闻中转链接。来源不代表背书。摘要取自中文 RSS 首句或人工编译，缺少可靠文本时只显示原题。漫画禁用自动摘要，标题过滤无法保证完全无剧透。栏目和标题筛选可能漏报或误报。

每期最多 24 条，保留最近 180 期。采集窗口七天，按规范化网址、标题及部分剧场版事件去重，保留约 15 天指纹。部分源失败仍发布可用结果，全部失败保留旧报并发布状态，工作流标记为失败。若工作流未运行，网页超过 13 小时会提示延迟。收藏保存在浏览器本地，清理网站数据会丢失。
