"""Offline evaluation. Runtime ranker receives question text and documents only."""
import sys,os,json,time,re,csv,hashlib,random,statistics,argparse
from pathlib import Path
from collections import Counter
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
parser=argparse.ArgumentParser()
parser.add_argument('--mode',choices=['old','dev','full'],default='dev')
args=parser.parse_args()
old=args.mode=='old'
sys.path.insert(0,str(ROOT/'previous_v2' if old else ROOT))
import app,knowledge
if old:knowledge.MODELS=ROOT/'models'
lib=knowledge.Library(ROOT/'regulations.db')
assert len(lib.list())==100 and sum(d['size'] for d in lib.list())==962
if old:app.lib=lib
else:app.bank=lib
cases=json.loads((HERE/'cases.json').read_text())
test=set(json.loads((HERE/'heldout.json').read_text()))
assert len(test)==148 and len(cases)==450
def metrics(rows):
 n=len(rows)
 return dict(n=n,top1=sum(r['first'] for r in rows),any=sum(r['any'] for r in rows),complete=sum(r['complete'] for r in rows),
    complete3=sum(r['complete3'] for r in rows),recall=round(sum(r['recall'] for r in rows)/n*100,2),
    precision=round(sum(r['precision'] for r in rows)/n*100,2),empty=sum(not r['found'] for r in rows),
    p95=sorted(r['ms'] for r in rows)[int(.95*(n-1))],avg_docs=round(sum(len(r['found'].split()) for r in rows)/n,2),
    cited_all=sum(set(r['gold'].split())<=set(r.get('cited',r['found']).split()) for r in rows),
    cited_any=sum(bool(set(r['gold'].split())&set(r.get('cited',r['found']).split())) for r in rows))
def row(i,tag,q,expected,docs,ms,body):
 ds=list(dict.fromkeys(docs));gold=set(re.findall(r'A\d{2,3}',expected))
 assert gold
 return dict(id=i,split='验收' if i in test else '开发',tag=tag,question=q,gold=' '.join(sorted(gold)),found=' '.join(ds),
  first=int(bool(ds) and ds[0] in gold),any=int(bool(gold&set(ds))),complete=int(gold<=set(ds)),
  complete3=int(gold<=set(ds[:3])),recall=len(gold&set(ds))/len(gold),precision=len(gold&set(ds))/max(1,len(ds)),ms=ms,evidence=body)
def subsets(rows):
 for name in ['全量','开发','验收']+sorted({x['tag'] for x in rows}):
  sub=[x for x in rows if name=='全量' or name in (x['tag'],x['split'])]
  if sub:yield name,metrics(sub)
rows=[];dense=[]
for i,tag,q,diff,ans,expected in cases:
 if args.mode=='dev' and i in test:continue
 t=time.perf_counter()
 r=app.ask(app.Question(q=q,scope=0,**({} if old else {'space':'bank'})))
 ms=round(1000*(time.perf_counter()-t),2)
 docs=[h['name'].split('_')[0] for h in r['refs']]
 rows.append(row(i,tag,q,expected,docs,ms,r['answer'][:420]))
 rows[-1]['cited']=' '.join(dict.fromkeys(h['name'].split('_')[0] for h in r['refs'] if h.get('cited',True)))
 rows[-1]['mode']=r['mode']
 if not old:
  t=time.perf_counter()
  top=lib.ranked_documents(q,5)
  dense.append(row(i,tag,q,expected,[x['name'].split('_')[0] for x in top],round(1000*(time.perf_counter()-t),2),''))
def save(label,res):
 with (HERE/(label+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=res[0].keys());w.writeheader();w.writerows(res)
 stats=dict(subsets(res))
 (HERE/(label+'.json')).write_text(json.dumps(stats,ensure_ascii=False,indent=2))
 print(label,stats['全量'])
 for k,v in stats.items():
  if k!='全量':print(k,*[v[x] for x in ('n','top1','any','complete','recall')])
save(args.mode,rows)
if dense:save('dense_'+args.mode,dense)
