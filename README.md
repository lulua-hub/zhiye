# 知页 · Zhiye

**查制度、比版本、回到原文。** 在一台电脑上检索中文 PDF、Markdown 和纯文本，按适用日期核对制度，点击结果定位到页和原句。

[快速运行](#快速运行) · [技术架构](docs/architecture.md) · [450 题评测](EVALUATION.md) · [来源与许可](NOTICE.md) · [参与开发](CONTRIBUTING.md)

![成都、上海工程款专户限额并排显示，右侧高亮成都文件第 2 页](docs/images/search.png)

## 三个问题看懂知页

| 输入 | 值得检查的细节 |
| --- | --- |
| 成都和上海工程款专户的支付限额分别是多少？ | 点击上海行，右侧应切换到 A03 第 2 页，单笔 250 万元、日累计 800 万元 |
| 成都工程款专户新旧版本的额度有何区别？ | 对比 A02 与 A05，单笔差 100 万元，日累计差 400 万元。旧版标出已失效 |
| 2025 年 1 月 15 日成都工程款专户要交什么材料？ | 按当时有效的版本查看材料清单，逐项回查 A05 |

以上是 [Bank RAG Benchmark](https://github.com/sjtu-suzhou-ai-zhiwei-tech/bank-rag-benchmark) 的模拟制度，仅供软件演示与检索评测。版本对比表仅对能明确提取的限额条款生成。

## 快速运行

建议 Python 3.12，需支持 SQLite 动态扩展。下载仓库后在项目根目录执行。首次运行会下载约 24 MB 的中文嵌入模型并建立示例索引，无需 API 密钥。

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python app.py --no-browser
~~~

Windows PowerShell 可将前两行换成以下命令，其余步骤相同。

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

打开 [http://127.0.0.1:8766/](http://127.0.0.1:8766/)，按 Ctrl+C 停止。如果已有旧版占用此端口，请先关闭旧版。模型无法下载、离线准备和可选 Qwen 配置见[运行指南](docs/guide.md)。

## 带自己的资料来试

1. 点击「导入资料」，选择文字版 PDF、TXT、MD，或粘贴笔记。可先用 [操作指南 v1](fixtures/操作指南_v1.txt)。
2. 在「我的资料库」内选择文件，输入问题或使用「高级检索 → 查找原文」。点击引用核对原句。
3. 在「文档库」用 [v2](fixtures/操作指南_v2.txt) 更新同一文档，确认新增、复用及删除的片段数，再检查旧编号能否继续命中。

个人资料写入本机 SQLite，查询记录保存在当前浏览器。不要在共享电脑导入敏感文件。个人资料如果没有明确版本和日期，系统可能无法判定适用范围。

| 新旧版本对照 | 检索评测 |
| --- | --- |
| [![版本差异](docs/images/version.png)](docs/images/version.png) | [![开发者视图](docs/images/evaluation.png)](docs/images/evaluation.png) |

[手机宽度预览](docs/images/mobile.png) · [检索排序](retrieval.py) · [索引更新](knowledge.py)

## 实测结果

重建 **100 份 PDF、265 页、962 个片段** 后执行 450 道公开题。以下指标比较来源文档编号。

| 指标 | 纯向量 | 知页 |
| --- | ---: | ---: |
| 首条来自指定来源 | 328/450 | **420/450（93.33%）** |
| 前五份候选覆盖全部指定来源 | 208/450 | **351/450（78.00%）** |
| 最终引用覆盖全部指定来源 | 未生成答案 | 215/450（47.78%） |

候选找全后，仍有 136 题在最终引用中漏掉至少一份指定来源。首条命中率不能代表回答正确率。查看[评测方法、失败案例与复测命令](EVALUATION.md)。

[MIT 代码许可](LICENSE) · [基准数据 CC BY 4.0 署名](NOTICE.md)
