"""本地知识库。原文、片段与向量按同一事务写入。"""
import sqlite3, sqlite_vec, json, re, hashlib, threading
from pathlib import Path
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ROOT=Path(__file__).resolve().parent
MODELS=ROOT/'models'
def codes(text):
    return set(re.findall(r'(?<![A-Za-z0-9-])[A-Z]{2,10}-[0-9]{3,10}(?![A-Za-z0-9-])',text.upper()))

class RevisionConflict(ValueError):
    pass

def split_pages(pages):
    pages=[re.sub(r'\s+',' ',t).strip() for t in pages]
    if sum(map(len,pages))>100000:raise ValueError('最多 10 万字符，请拆分资料。')
    if not any(pages):raise ValueError('没有读到文字。扫描件请先做文字识别。')
    chunks=[]
    for page,t in enumerate(pages,1):
        for start in range(0,len(t),280):
            chunks.append((page,t[start:start+330]))
            if len(chunks)>500:raise ValueError('资料过长，请分批导入。')
            if start+330>=len(t):break
    return hashlib.sha256('\n'.join(pages).encode()).hexdigest(),chunks

class Library:
    def __init__(self,path=ROOT/'knowledge.db', *, seed_examples=True):
        self.lock=threading.RLock()
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.db.enable_load_extension(True)
        sqlite_vec.load(self.db)
        self.db.enable_load_extension(False)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS docs(id INTEGER PRIMARY KEY,name TEXT,digest TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS chunks(id INTEGER PRIMARY KEY,doc INTEGER,page INTEGER,seq INTEGER,body TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS vectors USING vec0(embedding float[512] distance_metric=cosine);
        CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS code_index(code TEXT, chunk INTEGER, PRIMARY KEY(code,chunk));
        CREATE INDEX IF NOT EXISTS code_chunk ON code_index(chunk);
        """)
        self.tok=Tokenizer.from_file(str(MODELS/'tokenizer.json'))
        self.tok.enable_truncation(max_length=512)
        o=ort.SessionOptions();o.intra_op_num_threads=2
        self.model=ort.InferenceSession(str(MODELS/'model_quantized.onnx'),sess_options=o,providers=['CPUExecutionProvider'])
        if not self.db.execute("SELECT 1 FROM meta WHERE key='initialized'").fetchone():
            if seed_examples: self.seed()
            with self.db:self.db.execute("INSERT INTO meta VALUES ('initialized')")
        with self.db:
            if not self.db.execute("SELECT 1 FROM meta WHERE key='codes_v2'").fetchone():
                self.db.execute("DELETE FROM code_index")
                for key,title,body in self.db.execute("SELECT c.id,d.name,c.body FROM chunks c JOIN docs d ON d.id=c.doc"):
                    self.index_codes(key,title,body)
                self.db.execute("INSERT INTO meta VALUES ('codes_v2')")

    def index_codes(self,key,title,body):
        self.db.executemany('INSERT INTO code_index VALUES (?,?)',
                            [(code,key) for code in (codes(body) or codes(title))])

    def by_code(self,code,q,scope):
        with self.lock:
            rows=self.db.execute("""SELECT d.name,c.page,c.seq,c.body,
                vec_distance_cosine(v.embedding,?) AS distance FROM code_index i
                JOIN chunks c ON c.id=i.chunk JOIN docs d ON c.doc=d.id
                JOIN vectors v ON v.rowid=c.id
                WHERE i.code=? AND (?=0 OR c.doc=?) ORDER BY distance,c.id LIMIT 2""",
                (self.vector(q),code,scope,scope)).fetchall()
            return [dict(name=n,page=p,seq=s,body=t,score=round(1-dist,4),code=code)
                    for n,p,s,t,dist in rows]

    def seed(self):
        for title,body in json.loads((ROOT/'examples.json').read_text()):
            self.add('示例 · '+title,[title+'\n'+body],skip=True)

    def vector(self,text):
        enc=self.tok.encode(text)
        inputs={'input_ids':enc.ids,'attention_mask':enc.attention_mask,'token_type_ids':enc.type_ids}
        out=self.model.run(None,{i.name:np.asarray([inputs[i.name]],dtype=np.int64) for i in self.model.get_inputs()})[0]
        a=out[0,0] if out.ndim==3 else out[0]
        assert a.shape==(512,)
        return (a/np.linalg.norm(a)).astype('float32').tobytes()

    def add(self,name,pages,skip=False):
        digest,chunks=split_pages(pages)
        with self.lock,self.db:
            if self.db.execute('SELECT id FROM docs WHERE digest=?',(digest,)).fetchone():
                if skip:return
                raise ValueError('相同内容已经入库，无需重复添加。')
            doc=self.db.execute('INSERT INTO docs(name,digest) VALUES (?,?)',(name,digest)).lastrowid
            for seq,(page,body) in enumerate(chunks,1):
                self.insert_chunk(doc,name,seq,page,body)
            return len(chunks)

    def insert_chunk(self,doc,name,seq,page,body):
        key=self.db.execute('INSERT INTO chunks(doc,page,seq,body) VALUES (?,?,?,?)',(doc,page,seq,body)).lastrowid
        self.index_codes(key,name,body)
        self.db.execute('INSERT INTO vectors(rowid,embedding) VALUES (?,?)',(key,self.vector(name[:65]+' '+body)))

    def drop_chunk(self,key):
        self.db.execute('DELETE FROM code_index WHERE chunk=?',(key,))
        self.db.execute('DELETE FROM vectors WHERE rowid=?',(key,))
        self.db.execute('DELETE FROM chunks WHERE id=?',(key,))

    def revise(self,doc,pages,version,confirm=None):
        """Preview first. Commit only the previewed text against the same source."""
        digest,chunks=split_pages(pages)
        with self.lock,self.db:
            if confirm is not None:
                self.db.execute('BEGIN IMMEDIATE')
                if confirm!=digest:raise RevisionConflict('新文件已变化，请重新预览。')
            current=self.db.execute('SELECT name,digest FROM docs WHERE id=?',(doc,)).fetchone()
            if not current or current[1]!=version:
                raise RevisionConflict('原资料已变更，请刷新页面后重新预览。')
            name=current[0]
            if self.db.execute('SELECT 1 FROM docs WHERE digest=? AND id<>?',(digest,doc)).fetchone():
                raise ValueError('新内容与另一份资料相同，未更新。')
            # Title stays fixed, so equal text means identical embedding input.
            pool={}
            for key,body in self.db.execute('SELECT id,body FROM chunks WHERE doc=? ORDER BY seq DESC',(doc,)):
                pool.setdefault(body,[]).append(key)
            carry=[]; fresh=[]
            for seq,(page,body) in enumerate(chunks,1):
                if pool.get(body):
                    carry.append((page,seq,pool[body].pop()))
                else:
                    fresh.append((seq,page,body))
            obsolete=[key for keys in pool.values() for key in keys]
            result=dict(reused=len(carry),encoded=len(fresh),removed=len(obsolete),
                        digest=digest,unchanged=digest==version)
            if confirm is not None and digest!=version:
                self.db.executemany('UPDATE chunks SET page=?,seq=? WHERE id=?',carry)
                for args in fresh:self.insert_chunk(doc,name,*args)
                for key in obsolete:self.drop_chunk(key)
                self.db.execute('UPDATE docs SET digest=? WHERE id=?',(digest,doc))
            return result

    def list(self):
        with self.lock:
            return [dict(id=i,name=n,size=s,version=v) for i,n,s,v in self.db.execute('SELECT d.id,d.name,count(*),d.digest FROM docs d JOIN chunks c ON d.id=c.doc GROUP BY d.id ORDER BY d.id DESC')]

    def remove(self,doc):
        with self.lock,self.db:
            for k, in self.db.execute('SELECT id FROM chunks WHERE doc=?',(doc,)).fetchall():
                self.drop_chunk(k)
            self.db.execute('DELETE FROM docs WHERE id=?',(doc,))

    def find(self,q,scope=0):
        with self.lock:
            v=self.vector(q)
            if scope:
                data=self.db.execute("""SELECT v.rowid,vec_distance_cosine(v.embedding,?) AS dist FROM vectors v
                JOIN chunks c ON v.rowid=c.id WHERE c.doc=? ORDER BY dist LIMIT 6""",(v,scope)).fetchall()
            else:
                data=self.db.execute('SELECT rowid,distance FROM vectors WHERE embedding MATCH ? AND k=6 ORDER BY distance',(v,)).fetchall()
            result=[]
            for k,d in data:
                n,p,i,t,doc=self.db.execute('SELECT d.name,c.page,c.seq,c.body,c.doc FROM chunks c JOIN docs d ON d.id=c.doc WHERE c.id=?',(k,)).fetchone()
                result.append(dict(name=n,page=p,seq=i,body=t,score=round(1-d,4),source_id=doc))
            return result[:3]


    def ranked_documents(self, text, limit=5, allowed=None):
        """One dense hit per document. Reuse the stored normalized embeddings."""
        with self.lock:
            v=self.vector(text)
            rows=self.db.execute("""SELECT d.id,d.name,c.page,c.seq,c.body,
                vec_distance_cosine(v.embedding,?) AS dist
                FROM vectors v JOIN chunks c ON c.id=v.rowid JOIN docs d ON d.id=c.doc
                ORDER BY dist,c.id""",(v,)).fetchall()
        hits={}
        for doc,name,page,seq,body,dist in rows:
            if allowed is not None and doc not in allowed:continue
            if doc in hits:continue
            hits[doc]=dict(source_id=doc,name=name,page=page,seq=seq,body=body,score=1-dist)
            if len(hits)>=limit:break
        return list(hits.values())
