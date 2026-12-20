"""Prepare the checked local demo. Only model files are fetched."""
import hashlib, json, os, tempfile, urllib.request
from pathlib import Path
from pypdf import PdfReader
from knowledge import Library, ROOT

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def model_files():
    files = {
        "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
        "onnx/model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    }
    folder = ROOT / "models"
    folder.mkdir(exist_ok=True)
    for key, checksum in files.items():
        target = folder / Path(key).name
        if target.exists():
            if digest(target) != checksum:
                raise ValueError(f"文件校验失败，请先移走 {target.name} 后重试")
            continue
        print("Downloading", key, flush=True)
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            part = Path(temp)/"file"
            url = os.environ.get("HF_ENDPOINT","https://huggingface.co").rstrip("/") + "/Xenova/bge-small-zh-v1.5/resolve/main/" + key
            with urllib.request.urlopen(url, timeout=120) as response:
                part.write_bytes(response.read())
            if digest(part) != checksum:
                raise ValueError(f"下载校验失败 {key}")
            part.replace(target)

def build():
    model_files()
    dest = ROOT / "regulations.db"
    if dest.exists():
        print("示例库已存在，保留现有文件。")
        return
    items=json.loads((ROOT/"evaluation/corpus.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        path = Path(tmp)/"build.db"
        library=Library(path, seed_examples=False)
        try:
            for i,item in enumerate(items,1):
                pdf=ROOT/"data/documents"/item["file"]
                if digest(pdf)!=item["sha256"]:raise ValueError(pdf.name)
                pages=[page.extract_text() or "" for page in PdfReader(pdf).pages]
                if library.add(pdf.name,pages)!=item["chunks"]:raise ValueError(pdf.name)
                if i%10==0:print(i,"/",len(items),flush=True)
            if len(library.list())!=100:raise ValueError("文档数量异常")
        finally:
            library.db.close()
        path.replace(dest)

if __name__=="__main__":build()
