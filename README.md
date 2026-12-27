# Silvia Daily. · V1.1 Editorial Update

[阅读报纸](https://vieviviii.github.io/silvia-daily/) · [采集记录](docs/sources.json) · [白名单](sources.json) · [覆盖与缺口](coverage.json)

每天北京时间 08:00、20:00 触发。GitHub 调度可能延迟，手动运行 Actions → Silvia Daily 也会采集。直接推送只部署现有数据。GitHub Pages 的 Source 为 GitHub Actions，仅发布 docs。请勿提交私人数据或凭据。收藏只存于本机浏览器，外部原文和封面不离线缓存。

## 编辑流程

1. Python 3.11+ 标准库。ingest.py 仅读取白名单的公开 RSS、Atom、页面、索尼公开 JSONP 数据及作品官网 JSON。拒绝未经配置的跨域跳转，不执行远端脚本。YouTube 验证频道 URI。发布日按源日期展示，采集时刻为北京时间。七天为候选窗口，时间不明、未来日期和超期条目跳过。
2. editor.py 只对可识别的事件编稿。首期部分条目由编辑核对订阅内容和官网后编译，reviewed.json 使用原文地址和标题的组合指纹匹配。其他条目使用实体、事件、数字和日期生成中文文案。模型仅为评估对象。匹配不足不发布。漫画稿不使用剧情摘要。原始标题不在页面复用。
3. collect.py 优先官方，其次专业媒体，最后为不确定消息。规则按作品别名、季度、动作、产品号、型号等组合生成事件键。同一事件保留多个链接，官方稿件优先。跨期补充链接时更新旧条目。不能保证识别所有同义事件，重复的宣传片、改期及同名不同版本有误合并风险。
4. 上限 24 条、单栏目最多 5 条，保留 180 期。V1.0 原版保留在往期，不用旧数据库伪造首次采集时间。采集失败不清空报纸。docs/sources.json 记录最近 60 次请求与解析异常。订阅成功仅表示至少有一条可验证日期和链接的记录。来源为官方不等于报道获独立证实。没选出新稿时保留上期。
5. 更改来源时同步修改 sources.json 和 coverage.json。仅在确认主体和域名后添加 official。无稳定接口的社交平台不参与请求，其状态见静态覆盖说明。备用源独立并行采集，不以搜索引擎结果替代。

## 免费方案评估

|方案|适用范围|取舍|
|---|---|---|
|[OPUS-MT en-zh](https://huggingface.co/Helsinki-NLP/opus-mt-en-zh)|英文转中文候选稿|仍需独立处理日、韩语；人名、型号与发售日期需校验。未安装到生产环境。|
|[Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF)|可在 CPU 上通过 llama.cpp 生成摘要候选|需要下载与缓存权重，存在补写日期、误读否定句风险。未实测推理耗时和准确率，不自动发布模型结果。|
|事件规则与人工编译|可直接追溯来源，适合已知格式|现行方案，无模型下载和付费服务。未匹配事件会漏报，短稿可能只比标题多一项事实；首期编译不会自动延伸至新文章。|

## 本地验证

~~~sh
python -m unittest
python collect.py
python -m http.server 8080 --directory docs
~~~

访问 http://localhost:8080/ 。iPhone 和 iPad 可在 Safari 的分享菜单中选择「添加到主屏幕」。Windows 可用 Edge 安装。工作流需 contents:write、pages:write 和 id-token:write。内置临时令牌由 GitHub 提供。
