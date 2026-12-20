"""Ensure all 100 local PDFs correspond to the exact documents in the index."""
from pathlib import Path
import sys,hashlib,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from knowledge import Library,ROOT,split_pages
from app import BANK_DIR
from pypdf import PdfReader
lib=Library(ROOT/'regulations.db')
targets={d['name']:d for d in lib.list()}
paths=sorted(BANK_DIR.glob('*.pdf'))
assert len(targets)==len(paths)==100
records=[]
for f in paths:
    pdf=PdfReader(f)
    digest,parts=split_pages([p.extract_text() or '' for p in pdf.pages])
    doc=targets[f.name]
    assert digest==doc['version'] and len(parts)==doc['size'],f.name
    rows=lib.db.execute('SELECT page,body FROM chunks WHERE doc=? ORDER BY seq',(doc['id'],)).fetchall()
    assert rows==parts,f.name
    records.append(dict(file=f.name,pages=len(pdf.pages),chunks=len(parts),sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
print('校验通过',len(records),'份文件',sum(x['pages'] for x in records),'页',sum(x['chunks'] for x in records),'段')
(ROOT/'evaluation'/'corpus.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
