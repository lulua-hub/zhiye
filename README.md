# 知页

知页用来在本机搜中文文档。可以限定日期和文件，点引用就能翻到 PDF 对应的那一页。支持文字版 PDF、Markdown 和 TXT，扫描件得先做 OCR。

仓库里带了 100 份[模拟银行制度](NOTICE.md)。其中有好几份都在讲工程款专户，标题很像，成都和上海的限额却不同。即便选对了城市，还得看办业务那天用的是哪一版。

![按城市对照专户限额，右侧显示引用的 PDF 原文](docs/images/search.png)

## 在本机运行

用 Python 3.12。第一次运行 `prepare.py` 会下载约 24 MB 的中文向量模型，再给示例 PDF 建索引。默认不需要大语言模型或 API Key。

```bash
git clone https://github.com/lulua-hub/zhiye.git
cd zhiye
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python prepare.py
python app.py --no-browser
```

Windows 下把创建和激活环境的两行换成 `py -3.12 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`。如果下载超时或 SQLite 加载扩展失败，见[安装说明](docs/guide.md)。

打开 <http://127.0.0.1:8766/>，在示例库里问「成都工程款专户新旧版本的额度有何区别？」。点开 [A02 和 A05 的对照](docs/images/version.png)，可以分别核对单笔限额和每日限额。

## 文件改了，旧条款还搜得到吗？

[fixtures](fixtures/) 里有两份只改了一行的操作指南。用它们可以检查更新时有没有把旧内容留在索引里。

```diff
- 变更条目 HELP-901：演示工作区的临时链接有效期为 24 小时。
+ 变更条目 HELP-902：演示工作区的临时链接有效期为 48 小时。
```

先导入 [v1](fixtures/操作指南_v1.txt)，在「文档库」找到这份文件，用 [v2](fixtures/操作指南_v2.txt) 更新它。注意别把 v2 单独导入，那样两份文件都会保留。

这次更新会复用两个片段，删掉一个，再给新片段算一次向量。确认后在这份文件里按编号查，`HELP-901` 应该查不到，`HELP-902` 应该返回 48 小时。[上传测试](test_upload.py) 还检查了重复提交同一次更新会不会覆盖新版本。

## 一道还会答漏的题

> 成都本地工程也属于全国工程，开专户时到底用全国那套还是成都那套？

这是[评测记录](evaluation/full.csv)里的 `SIM-001`。前两份检索结果恰好就是成都细则 A02 和全国规程 A01。到了最后选条款时，只引了 A02。读者能看到成都怎么规定，却没法从引用里核对全国规程。

450 道题里，[检索](retrieval.py)在前五份候选里找全来源的有 351 道，最终引用齐全的只有 215 道。也就是说，有 136 道题需要回头检查，文件已经找到了，为什么没引上？

[完整评测与复现命令](EVALUATION.md) · [示例库和个人资料库的区别](docs/architecture.md) · [MIT](LICENSE)
