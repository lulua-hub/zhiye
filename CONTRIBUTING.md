# 参与知页

按 [安装指南](README.md#快速运行) 建立示例库。修复检索问题时请给出问题文本、日期、预期与实际来源编号，以及能复现的模拟文档。避免在排序代码中硬编码题号或答案。

- 提交前运行 python -m unittest discover -v。检索变更请另附[评测对照](EVALUATION.md)，说明哪些类别退化。
- 界面测试要求本机 8766 服务已打开，在仓库外安装 Playwright 与 Chromium，让 Node 可以解析 playwright 模块。运行 node bench/ui.cjs 会用隔离的浏览器上下文刷新 docs/images 下的演示截图。可通过 BROWSER_BIN 指定可执行文件。
- 不提交个人资料、数据库、模型权重、环境文件或含姓名的截图。公开数据的许可说明须随修改保留。安全问题请先私下向维护者反馈。
