# Zhiye 知页

本地中文文档检索工具。支持 PDF、Markdown 和 TXT，可在查询结果中直接查看引用的原文和页码。

![导入成都分行 PDF，查询单笔限额，切换到示例库对照上海规定和成都历史版本](docs/images/demo.gif)

[跨文档查询截图](docs/images/search.png) · [版本对比截图](docs/images/version.png) · [操作演示原图](docs/images/demo.gif)

## 快速开始

使用 Python 3.12 和支持加载扩展的 SQLite。首次运行 `prepare.py` 会下载约 24 MB 的中文向量模型，并为仓库自带的 100 份模拟制度建立索引。默认无需 API 密钥。

```bash
git clone https://github.com/lulua-hub/zhiye.git
cd zhiye
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python app.py --no-browser
```

服务启动后，在同一台电脑的浏览器输入 `http://127.0.0.1:8766/`。

Windows PowerShell 下将创建和激活虚拟环境的命令替换为 `py -3.12 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`。模型下载、离线安装及 SQLite 配置见[运行指南](docs/guide.md)。

## 文档导入

点击「导入资料」添加文字版 PDF、Markdown 或 TXT。扫描件需先做 OCR。导入后，查询范围会切换到「我的资料库」，个人文档和示例制度分库存储。

更新已有文档时，在「文档库」选择原文件并上传新版。用 [v1](fixtures/操作指南_v1.txt) 和 [v2](fixtures/操作指南_v2.txt) 测试时，预览应显示复用 2 个片段、新增 1 个、删除 1 个。确认更新后，按编号查 `HELP-902` 可找到新的 48 小时有效期。

## 查询示例

以下查询使用「制度示例库」中的[模拟文件](data/documents/)，查询范围选「全部文档」。

| 查询 | 对照文件 |
| --- | --- |
| 成都和上海工程款专户的支付限额分别是多少？ | 成都 A02、上海 A03 |
| 成都工程款专户新旧版本的额度有何区别？ | 现行版 A02、旧版 A05 |

## 检索流程

[索引模块](knowledge.py)按页分段，用 BGE 生成向量并存入 SQLite。示例库的[检索模块](retrieval.py)结合词项匹配、向量相似度、地区和有效期排序。个人资料库使用独立的[片段检索与引用逻辑](evidence.py)。详见[架构图](docs/architecture.md)。

## 评测

在 Bank RAG Benchmark 的 450 道公开题上，两种方法均最多返回 5 份候选文档。

| 指标 | 纯向量检索 | 混合检索 |
| --- | ---: | ---: |
| 首条命中指定来源 | 328/450（72.89%） | 420/450（93.33%） |
| 前五份候选覆盖全部指定来源 | 208/450（46.22%） | 351/450（78.00%） |

以上指标只比较文件编号。[评测脚本与复现步骤](EVALUATION.md) · [逐题结果](evaluation/full.csv)

## 已知问题

跨文件查询有时会漏引。混合检索找全来源的 351 道题中，最终引用齐全的只有 215 道。例如 `SIM-001` 同时检索到了全国规程和成都细则，答案只引用了成都细则。

## License

代码采用 [MIT](LICENSE)。模拟制度和评测题的来源及许可见 [NOTICE](NOTICE.md)。
