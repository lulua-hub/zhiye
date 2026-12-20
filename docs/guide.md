# 安装、导入与排错

先按 [README](../README.md) 安装 Python 依赖。项目使用同一个本地服务提供前端和 API，不需要 Node 或独立向量服务。

## 第一次建库

运行 python prepare.py 会验证模型、逐份核验 PDF 的 SHA-256、解析并在临时目录中构建索引。成功后写入 regulations.db，已有该文件时会跳过。中途失败可重试。重新建库前请停服并把旧 regulations.db 移到备份目录，保留个人资料库 knowledge.db。

默认模型源为 [Xenova/bge-small-zh-v1.5](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/main)。默认源不可达时，可自行指定可信的镜像，或在其他电脑获取以下文件后复制过来。脚本会用 [prepare.py](../prepare.py) 中的固定摘要校验文件。

| 上游路径 | 项目内路径 |
| --- | --- |
| tokenizer.json | models/tokenizer.json |
| onnx/model_quantized.onnx | models/model_quantized.onnx |

~~~bash
HF_ENDPOINT=https://hf-mirror.com python prepare.py
~~~

Windows PowerShell 可以先执行以下两行。

~~~powershell
$env:HF_ENDPOINT = "https://hf-mirror.com"
python prepare.py
~~~

如果提示 SQLite 无法加载扩展，检查所用 Python 的 sqlite3 是否支持 enable_load_extension。可换用支持此功能的 Python 3.12 发行版并重建虚拟环境。应用只接受 127.0.0.1:8766 的本机请求。

## 可选生成

制度库使用条款抽取。普通个人资料可先看原文证据。若要使用「本地模型整理」，自行下载兼容的 [Qwen2.5-0.5B-Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF)，将模型放到 models/qwen.gguf 并在同一环境安装 llama-cpp-python。开发环境使用 0.3.38，编译依赖取决于机器。默认测试不要求这个模型。模型输出应逐条核对，数值检查无法覆盖所有语义错误。

## 数据与边界

- 单文件最多 10 MB、200 页、10 万字符。扫描 PDF 需先 OCR。预览显示提取正文，复杂表格和双栏可能乱序。
- 日期留空时尝试识别问题中的唯一完整日期。涉及多时点时请分次指定日期。未标注状态的个人文件不能推定为有效制度。
- 右上角图表按钮打开开发者视图，查看最近检索的片段、耗时与评测快照。检索记录最多 80 条，收藏及提问写入浏览器本地存储。删除个人文档后请另行清除检索记录。
- 数据库和浏览器存储均未加密。请在个人设备本地使用，勿将服务暴露至公网。上传内容只在本机解析，模型准备阶段会访问外部模型站点。

## GitHub Actions

仓库提供[自动测试配置示例](check.yml.example)。如需在自己的仓库启用，请将该文件复制为 `.github/workflows/check.yml` 并提交。
