# 来源与许可

| 内容 | 来源 | 本仓库中的处理 |
| --- | --- | --- |
| data/documents 下的 100 份模拟 PDF | [Bank RAG Benchmark](https://github.com/sjtu-suzhou-ai-zhiwei-tech/bank-rag-benchmark)，sjtu-suzhou-ai-zhiwei-tech | 保持原文，按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 署名分发，校验值见 evaluation/corpus.json |
| 题目、标准答案与制度片段 | 同一基准及许可 | 将工作簿转成 cases.json，拆分题号，评测 CSV、截图与说明中有原文节选和改编。原始说明见 [UPSTREAM](data/UPSTREAM.md) |
| 中文嵌入 | [Xenova/bge-small-zh-v1.5](https://huggingface.co/Xenova/bge-small-zh-v1.5) | 首次准备下载分词器与量化 ONNX，权重不随代码发布 |
| 可选本地整理 | [Qwen2.5-0.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) | 由使用者自行获取，遵守模型许可 |

新增项目代码按 [MIT](LICENSE) 提供。第三方软件、数据及模型保留各自许可。示例文件全部属于模拟资料，不可作为真实银行业务依据。原始项目曾包含 MiniSearch 演示，发布版未分发其源码。
