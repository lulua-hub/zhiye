# 知页的检索路径

~~~mermaid
flowchart TD
  PDFs["公开模拟制度"] --> Prep["prepare.py · 校验、提取、分块"]
  Prep --> Bank[("regulations.db")]
  Files["个人 PDF / MD / TXT"] --> Parse["app.py · 校验与解析"]
  Parse --> Index["knowledge.py · 编码和增量更新"]
  Index --> User[("knowledge.db")]
  UI["workspace.js · 提问、范围、日期"] --> Route{"app.py · 选择资料库"}
  Route -->|制度| Rank["retrieval.py · 召回与适用性排序"]
  Bank --> Rank
  Route -->|个人| Evidence["evidence.py · 片段、概览与跨文档整理"]
  User --> Evidence
  Rank --> Quote["条款、页码、排除原因"]
  Evidence --> Quote
  Evidence -. 可选 .-> Qwen["本地 Qwen"] --> Quote
  Quote --> Reader["引用定位与原文核对"]
~~~

## 一条查询如何得到答案

1. 浏览器向 POST /ask 提交查询、库、文档范围和日期。原文检索按文本匹配，问答进入相应资料库。两库有各自的 SQLite 文件。
2. [knowledge.py](../knowledge.py) 逐页切分，每段最多 330 字符、步长 280。BGE ONNX 生成 512 维归一化向量，sqlite-vec 执行余弦检索。独立编号表避免相似编号混在一起。
3. [retrieval.py](../retrieval.py) 使用词项、向量相似性、地区、标题及有效期信号排序，区分规程、补充文件、草案和历史版本。候选文件最多 5 份，最终引用只保留进入答案的依据。检索阶段不读取题库参考答案。
4. [workspace.js](../workspace.js) 根据返回的文档编号和页码读取原文。能精确匹配引用文本时才高亮。跨版本展示优先保留原文适用条件。个人资料的抽取逻辑见 [evidence.py](../evidence.py)。

## 变更与一致性

文件正文经规范化后计算摘要。更新先预览变更，确认时核对版本与文件摘要，复用不变片段向量，并在同一事务中更新片段、编号和向量。过期确认会被拒绝。可用 [上传测试](../test_upload.py) 和 [增量更新测试](../test_revision.py) 复现。

## 设计取舍

单机部署减少外部依赖，CPU 编码和内存中的检索结构限制了大规模并发。制度库用中文条款特征及版本规则，迁移到其他行业时需要重新验证。评测脚本只校验来源编号，详见[评测报告](../EVALUATION.md)。
