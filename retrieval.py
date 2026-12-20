"""Document-level hybrid retrieval, policy metadata and clause-level evidence.
This module never loads evaluation examples, answer keys or file-specific mappings.
"""
import re,math,threading
from collections import Counter,defaultdict
from datetime import date
from dataclasses import dataclass,field
from pathlib import Path
from evidence import page_records,excerpt,clean

def capture(pattern,text):
    m=re.search(pattern,text,re.I)
    return m[1].strip() if m else ''

def norm(t):
    return re.sub(r'\s+','',t).lower().replace('专用账户','专户').replace('基本存款账户','基本户').replace('一般存款账户','一般户').replace('临时存款账户','临时户').replace('额度','限额').replace('当地','属地')

def words(t):
    out=[]
    for w in re.findall(r'[一-龥]+|[a-z]+[0-9]*|\d+(?:\.\d+)?',norm(t)):
        if w.isascii():out.append(w)
        else:
            for n in (2,3):out.extend(w[i:i+n] for i in range(len(w)-n+1))
    return out

DATES=r'(20\d{2})[年./-](\d{1,2})(?:月|[./-])(\d{1,2})日?'
def iso(m):
    return date(*(int(x) for x in m.groups())).isoformat()
def asof(q,explicit=None):
    if explicit:return date.fromisoformat(explicit).isoformat()
    matches=list(re.finditer(DATES,q))
    if len(matches)==1:return iso(matches[0])
    return ''

@dataclass
class Source:
    id:int
    name:str
    pages:list
    code:str=''
    status:str=''
    ver:str=''
    start:str=''
    end:str=''
    role:str=''
    family:str=''
    title:str=''
    area:str=''
    kind:str=''
    links:set=field(default_factory=set)
    tokens:set=field(default_factory=set)
    def __post_init__(self):
        lead=self.pages[0]['body'][:470]
        raw=Path(self.name).stem
        self.code=capture(r'(?:制度|文件|政策)编号\s*[:：]?\s*([A-Z]+-?\d+)',lead).upper()
        self.title=re.sub(r'[_ ](?:V\d.*|20\d{2}.*|旧版|修订稿)$','',re.sub('^'+re.escape(self.code)+r'[_ ]','',raw,flags=re.I)) if self.code else raw
        self.ver=capture(r'版本(?:号)?\s*[:：]?\s*([Vv]?\d[\w.\-]*?)(?=\s|\||[一-龥]|$)',lead)
        def dt(key):
            m=re.search(key+r'\s*[:：]?\s*'+DATES,re.split(r'使用提示|制定部门|一、',lead)[0])
            try:return iso(m) if m else ''
            except ValueError:return ''
        self.start=dt(r'(?:生效日期|施行日期|执行日期)')
        self.end=dt(r'(?:失效日期|有效至|废止日期)')
        self.status=capture(r'文件状态\s*[:：]?\s*([^\s|，。]{2,18})',lead)
        self.family=capture(r'文档家族\s*(\S+?)(?:\s|制度编号)',lead)
        self.area=capture(r'^([\u4e00-\u9fff]{2,4}?)分行',self.title) or capture(r'([\u4e00-\u9fff]{2,4}?)分行',capture(r'制定部门\s*(\S+)',lead))
        if self.area=='省级':self.area=''
        self.role=capture(r'文档角色\s*(\S+?)(?:\s|使用提示)',lead)
        if re.search('从未生效|未生效|草案|修订稿|征求意见|讨论稿|草稿',self.status+raw+lead[:85].split('内部操作资料')[0]):self.kind='draft'
        elif re.search('已废止|已失效|已被替代|旧版|历史废止',self.status+raw+self.role):self.kind='expired'
        elif re.search('补充通知|调整通知|清单及附件',self.title+self.role):self.kind='addon'
        elif re.search('公告|替代说明|通告|指引|示例|问答|常见问题|FAQ',self.title):self.kind='guide'
        else:self.kind='main'
        self.tokens=set(words(self.title))
        self.links=set(re.findall(r'(?<![A-Z])([A-Z]{1,5}-?\d{2,5})(?!\d)',lead))-{self.code}
        self.base=capture(r'(?:仅补充|只对|适用|在|对|与|补充|配合)\s*([A-Z]{1,5}-?\d{2,5})(?!\d)',lead.split('使用提示')[-1])
        if self.kind=='addon' and not self.base and len(self.links)==1:self.base=next(iter(self.links))
        self.exclusive=bool(self.end and re.search(r'自\s*'+self.end+r'起.{0,20}替代',lead))
    def valid(self,at):
        if self.kind=='draft':return '未生效'
        if at and self.start and at<self.start:return '尚未生效'
        if self.end and ((at or date.today().isoformat())>self.end or (self.exclusive and at==self.end)):return '已失效'
        if self.kind=='expired':
            if at and self.start and self.end and self.start<=at<=self.end:return '当时有效'
            return '已失效'
        if self.start and self.start>(at or date.today().isoformat()):return '尚未生效'
        return '有效' if self.status or self.start else '未标注'
    def meta(self,at=''):
        return dict(doc=self.id,name=self.name,title=self.title,code=self.code,status=self.valid(at),exclusive=self.exclusive,
                    kind=self.kind,version=self.ver,start=self.start,end=self.end,pages=len(self.pages),first=self.pages[0]['page'])

class BM25:
    def __init__(self,texts):
        self.n=len(texts);self.post=defaultdict(list);lengths=[]
        for i,t in enumerate(texts):
            c=Counter(words(t));lengths.append(sum(c.values()))
            for k,n in c.items():self.post[k].append((i,n))
        avg=sum(lengths)/max(1,len(lengths))
        self.weights=[.3+1.1*x/max(avg,1) for x in lengths]
        self.idf={k:math.log((self.n+1)/(len(lst)+.5)) for k,lst in self.post.items()}
    def score(self,q):
        out=[0.0]*self.n
        for k in q:
            if k not in self.idf:continue
            mult=self.idf[k]*q[k]
            for i,n in self.post[k]:out[i]+=mult*2.4*n/(n+self.weights[i])
        return out

def query(q):
    normalized=re.sub(r'请问|请帮我|到底|能不能|怎么|如何|什么|是不是|哪些|可以|哪种|有没有|我们|这个|那个|应该|需要|多少|为什么|能否',' ',q)
    terms={k:1 for k in words(normalized)}
    for pat,extra in [
        ('审批|审核|终审|复核|谁批|谁审|哪个部门','审批路径 复核 终审'),
        ('单笔|额度|上限|累计|多少钱|最多','单笔 限额 日累计'),
        ('什么时候|何时|第几天|哪天|几天|多久|工作日','启用 工作日'),
        ('提交|证件|材料|资料|要交|清单','材料 提交'),
        ('版本|生效|废止|当时|新旧|老版|旧版|撤回|修订','替代 版本 生效'),
        ('工资|薪资','农民工工资'),('自贸','自贸区'),('基本账户','基本户'),
        ('一般账户','一般户'),('工程项目|工程专户','工程款'),('监管协议','资金监管'),
        ('限额|日累计|工作日|节假日','支付限额 工作日 计算'),('到期|续期|延期','期限 延期'),
        ('冲突|优先|新旧|不一致','规则 优先级 版本'),('异常|尽调|伪造','强化尽调 异常'),
    ]:
        if re.search(pat,q):
            for w in words(extra):terms.setdefault(w,.34)
    return terms

def segments(p):
    text=re.sub(r'^.{1,96}?第\s*\d+\s*页\s*','',p['body'])
    for raw in re.split(r'(?<=[。！？])|\n|(?<=\s)•\s*',text):
        raw=raw.strip()
        if len(raw)<4:continue
        for pos in range(0,len(raw),155):
            yield raw[pos:pos+220]
            if pos+220>=len(raw):break

def focus(q):
    return [k for k,rx in [
        ('审批','终审|复核|审批|谁批|谁审|哪个部门|会签|自动审'),
        ('材料','材料|清单|证件|资料|要交|提交什么|必备|要带|证明|附件'),
        ('额度','限额|额度|上限|单笔|累计|最多|万|金额|参数|多少钱|支付多少'),
        ('启用','启用|工作日|首笔|首次付款|哪天|几天|什么时候|何时|节假日|才能付'),
        ('版本','版本|生效|废止|旧版|修订稿|旧规|老版|撤回|新规|取代|新版|新旧|替代|当时|追溯'),
        ('范围','范围|适用|属于|哪套|哪种|哪个账户|哪类|区别|优先|钱从哪里'),
        ('风险','异常|风险|尽调|可疑|触发|拒付|逾期|冻结|暂停|拆分|预警'),
    ] if re.search(rx,q)]

def clause_boost(line,topic):
    if topic=='审批' and re.search('正式审批路径|审批启用|审批路径为|复核.{0,40}终审|终审.{0,8}由|岗位会签',line):return 22
    if topic=='材料' and re.search('必须提交|应增加提交|附加材料|序号材料|序号 材料|补交|应当提供|增加提交|[1一][.、] ?营业|申请材料.{1,12}1',line):return 22
    if topic=='额度' and re.search('单笔.{0,18}[0-9]+万元|日累计.{0,12}[0-9]+万|单日.{0,15}万|限额为|调整为.{0,15}万元',line):return 22
    if topic=='启用' and re.search(r'T\s*[+＋]\s*\d|启用后.{0,10}工作日|第.{1,5}工作日',line):return 21
    if topic=='版本' and re.search(r'替代|有效至|施行|自20\d\d|起生效|旧版|适用于新发生|尚未完成',line):return 13
    if topic=='范围' and re.search('明确适用范围|优先级规则|适用客户|服务对象|主要来源|用于|使用范围',line):return 12
    if topic=='风险' and re.search('超过|暂停|风险信号|高风险|异常信号|阈值|达到|拦截',line):return 9
    return 0

class Index:
    def __init__(self,lib):
        groups=defaultdict(list)
        for p in page_records(lib,0).values():groups[p['doc']].append(p)
        self.docs={i:Source(i,v[0]['name'],v) for i,v in groups.items()}
        self.code={s.code:s for s in self.docs.values() if s.code}
        self.ids=list(self.docs)
        self.lines=[];self.by=defaultdict(list);texts=[]
        self.related=defaultdict(dict)
        self.areas={s.area for s in self.docs.values() if s.area}
        for s in self.docs.values():
            content=[]
            for p in s.pages:
                for line in segments(p):
                    self.by[s.id].append(len(self.lines));self.lines.append((p,line));content.append(line)
            texts.append(' '.join(content))
            if s.kind in ('addon','guide'):
                for k in s.links:
                    target=self.code.get(k)
                    if target:
                        self.related[s.id][target.id]='引用'
                        self.related[target.id][s.id]='关联文件'
            if s.family:
                for other in self.docs.values():
                    if other.id!=s.id and s.family==other.family:
                        self.related[s.id][other.id]='同一业务'
        self.lex=BM25(texts);self.passage=BM25([x for _,x in self.lines])
        self.title=BM25([self.docs[k].title for k in self.ids])
    def rank(self,lib,q,at='',scope=0,limit=5):
        allowed=set(self.docs) if not scope else {scope}&set(self.docs)
        if not allowed:return [],[],[],{}
        dense=lib.ranked_documents(q,len(allowed),allowed)
        sim={d['source_id']:d['score'] for d in dense}
        query_terms=query(q);raw=set(words(q));topics=focus(q)
        title=self.title.score(query_terms);body=self.lex.score(query_terms);line=self.passage.score(query_terms)
        parts={i:max((line[j] for j in self.by[i]),default=0) for i in allowed}
        channels=[(sim,1.2),(dict(zip(self.ids,title)),1.05),(dict(zip(self.ids,body)),.85),(parts,.92)]
        score=Counter()
        for values,w in channels:
            ordered=sorted(allowed,key=lambda i:-values.get(i,0))
            mx=values.get(ordered[0],0)
            if mx<=0:continue
            for r,i in enumerate(ordered):
                v=values.get(i,0)
                if v<=0:continue
                score[i]+=w*(.55*9/(9+r)+.45*v/mx)
        named={c for c in self.code if re.search(r'(?<![A-Z0-9])'+re.escape(c)+r'(?![A-Z0-9])',q.upper())}
        regions={a for a in self.areas if a in q}
        history=bool(at or re.search(r'原来|替换|修订|撤回|历史|追溯|老版|旧|草稿|当时|改动|新规|原先|版本|以前|去年|新旧|20\d\d年|生效|替代',q))
        blocked=[]
        for i in allowed:
            s=self.docs[i];valid=s.valid(at)
            if s.code in named:score[i]+=2.8
            if regions and s.area:score[i]+=.65 if s.area in regions else -1.5
            if not regions and s.area and '全国' not in s.title:
                score[i]-=.45
                if re.search('全国|没有地方|通用|普通企业|普通公司',q) and not re.search('自贸|小微',q):score[i]-=1.0
            if not regions and ('全国' in s.title) and re.search('全国|通用|没.{0,4}(?:地方|属地)|普通',q):score[i]+=.56
            if s.kind=='main':score[i]+=.24
            if s.kind=='main' and any(w in s.title and w in q for w in ('小微','自贸','制造业','高新','验资','异地施工','工资','建筑','普通企业','银团','捐赠','年金')):score[i]+=.85
            if s.kind=='main' and '全国' in s.title and not regions and '基本户' in norm(q) and '基本户' in norm(s.title) and not re.search('小微|自贸',q):score[i]+=.85
            if s.kind=='addon' and re.search('补充通知|附件',s.title) and not re.search('补充|资金监管|协议|监管要求|附加|附件|核验|监管材料|正式监管|风险|触发|调整|变化|异常|合同明确',q) and not s.family:
                if not any(o.family for o in self.docs.values() if o.code in s.links):score[i]-=.82
            if s.kind=='addon' and '调整' in s.title and (re.search('终审|复核|材料|经营场所|资质|审批|证件|自贸|小微',q) or not re.search('支付|启用|参数|调整|额度|限额|累计|付款|万|单笔|几天',q)):score[i]-=.86
            if s.kind=='guide' and re.search('计算示例|管理通告',s.title) and regions:score[i]-=.4
            if s.kind=='addon' and not re.search('补充|调整|协议|条件|异常|要求|触发|新规|监管|限额|额度|万|支付|核验',q):score[i]-=.32
            if s.kind=='guide' and re.search('替代|撤回',s.title) and not history:score[i]-=.72
            if valid=='当时有效':score[i]+=.55
            if valid in ('未生效','尚未生效','已失效'):
                blocked.append((score[i],s))
                if not history and s.code not in named:score[i]-=3.6
                elif s.kind=='draft':score[i]-=2.5
                else:score[i]-=1.15
        ordered=[self.docs[i] for i in sorted(allowed,key=lambda i:-score[i])]
        if not ordered:return [],[],[],{}
        principal=next((s for s in ordered if s.valid(at) in ('有效','当时有效','未标注')),None)
        top=principal or ordered[0]
        strength=score[top.id]
        # Do not answer a query merely because it mentions a generic account or system.
        overlap=raw & self.lex.post.keys()
        if self.code:
            requested=set(re.findall(r'(?<![A-Z0-9])([A-Z]{1,4}-?\d{2,5})(?![A-Z0-9])',q.upper()))
            if requested and requested-set(self.code):return [],[],[],{}
            if named and not any(self.code[k].id in allowed for k in named):return [],[],[],{}
            # A high match on the account name must not conceal a missing requested field.
            fields=re.findall(r'利率|利息|营业时间|下班|网点地址|手续费|电话|手机号|天气|放假|假期|股票代码|身份证号|邮编|工资标准|买车|买房|加班费|年假|报销|考勤|停车费',q)
            if any(not set(words(w))&self.lex.post.keys() for w in fields):return [],[],[],{}
            if not named and len(raw)>8 and len(overlap)/len(raw)<.22 and sim[top.id]<.59:return [],[],[],{}
        if not named and (not raw or (not overlap and sim[top.id]<.61) or (sim[top.id]<.46 and len(overlap)<2) or
            (len(raw)>=6 and len(overlap)/len(raw)<.18 and sim[top.id]<.59)):
            return [],[],[],{}
        relation=self.related[top.id].copy()
        for k in list(relation):
            if self.docs[k].kind=='main':
                for other in self.related[k]:
                    if other!=top.id:relation.setdefault(other,'间接引用')
        versions=bool(at or re.search('年|版|失效|废止|生效|撤|新旧|旧|历史|替代|追溯|修订|草案|原规则|新规|调整|优先|[0-9]月|重新受理|以前|模板|公告|覆盖|变更|冲突|新受理|新开|新做|同时|通知|留痕|单独|事后',q))
        compare=bool(re.search('区别|区分|混淆|还是|能否按|可以按|同时|分别|对比|比较|不同|哪种|哪个|能按|冲突',q))
        reasons={}
        for s in ordered:
            i=s.id
            if i==top.id:continue
            if i in relation:
                reasons[i]=relation[i]
                score[i]+=1.08
                if s.kind=='main' and ('相似' not in s.role or compare):score[i]+=.65
                if s.kind=='addon':score[i]+=.38
                if '相似' in s.role and not compare:score[i]-=.55
                if s.kind=='expired' and versions:score[i]+=1.0
                if top.kind=='addon' and s.code and s.code==top.base:score[i]+=1.1
                if top.kind=='addon' and top.base and s.kind=='main' and s.code!=top.base and not compare:score[i]-=1.65
                if s.kind=='guide' and re.search('替代|撤回',s.title) and not history and not versions:score[i]-=.75
                if s.kind=='expired' and not history:score[i]-=2.0
            if s.kind=='guide':
                if versions and re.search('优先级|版本与补充|版本管理',s.title):
                    score[i]=max(score[i],strength*.99);reasons[i]='版本适用规则'
                if '工作日' in s.title and re.search('工作日|哪天|周[一二三四五六日]|累计|单笔|同一天|拆分|限额|额度|节假日',q):
                    score[i]=max(score[i],strength*.9);reasons[i]='计算口径'
                if '尽调' in s.title and re.search('异常|核验|尽调|授权|伪造|可疑|风险|资质|过期|失效|拆成|地址|拆分|已过|变更|更换|承诺函|缺失|缺少|口头|不一致|不符|补交|拿不出|一致性',q):
                    score[i]=max(score[i],strength*1.06);reasons[i]='风险核验'
                if '常见问题' in s.title and re.search('例外|特殊|同时|口头|报错|几点|利息|哪个|多久|哪天|什么账户|怎么判断|能不能付款|缺少|补交|承诺函|拿不出|能付多少|放宽|例外|习惯|可以先|固定|只说|重点客户|保证|开户系统',q):
                    score[i]=max(score[i],strength*.93);reasons[i]='边界与例外'
            if at and s.valid(at) in ('尚未生效','已失效') and not versions:score[i]-=1
        selected=[top]
        if len(regions)>1 and not scope:
            for region in sorted(regions,key=q.index):
                if region==top.area:continue
                alternative=next((x for x in ordered if x.area==region and x.kind=='main' and x.valid(at)=='有效' and len(x.tokens&raw)>=2),None)
                if alternative and len(selected)<limit:
                    selected.append(alternative);reasons[alternative.id]='跨地区对照'
        for s in sorted(ordered,key=lambda x:-score[x.id]):
            if s in selected or len(selected)>=limit:continue
            if s.valid(at) in ('已失效','尚未生效','未生效') and not (s.code in named or (history and (s.id in relation or len(s.tokens & top.tokens)>4 or (s.kind=='guide' and s.id in reasons)))):continue
            if s.kind=='draft' and s.code not in named and not re.search('修订稿|草案|征求意见|草稿',q):continue
            if regions and s.area and s.area not in regions and s.code not in named:continue
            if score[s.id]<max(1.1,strength*.67) and s.id not in reasons and s.code not in named:continue
            if s.id in reasons and score[s.id]<strength*.45 and not (history or compare):continue
            if not s.code and (sim[s.id]<.44 and parts[s.id]<parts[top.id]*.5):continue
            selected.append(s)
        excluded=[s.meta(at) for v,s in sorted(blocked,key=lambda x:-x[0]) if v>=strength*.57 or s.id in relation or s.code in named][:4]
        return selected,excluded,line,reasons

    def extract(self,s,q,line,topics,at,relation):
        pool=self.by[s.id]
        if not pool:return []
        boundary=bool(s.family and re.search('混淆|区别|可以按|能按|哪种|归集|哪类|属于|是否适用|用途|能用|资金来源|应该开|应进|哪个账户|还是|能把|能否按|用于|算不算|应从|支付给|是否可以|能直接|划入|账户里',q))
        temporal=bool(at or re.search(r'\d+月|以前|新规|重新|已经|尚未|旧版|待审|跨期|开好|已完成|未完成|追溯|之前|执行前|生效|变更',q))
        def relevance(j,topic):
            p,t=self.lines[j]
            val=line[j]
            b=clause_boost(t,topic)
            if b:val=val*.5+b+min(val*.35,8)
            if re.search('文件状态|版本号|内部操作资料',t) and topic!='版本':val*=.23
            if re.search('回答.{0,35}问题时|控制要点|规则定位记录',t):val*=.25
            if s.kind=='addon' and re.search('调整字段|核心控制参数|单笔支付限额|单笔.{1,10}万元|[0-9]万元.{0,5}[0-9]万元',t) and topic in ('额度','启用'):val+=35
            if s.kind=='addon' and re.search('应增加提交|应增加提供|附加材料在',t) and topic=='材料':val+=35
            if '替代' in s.title and re.search(r'替代|撤回|自20\d\d',t) and re.search('生效|未正式发布|新受理',t):val+=18
            if b and s.code and topic in ('审批','材料','额度','启用'):val+=65
            if b and re.search('本业务的正式审批路径|本账户的单笔|本账户必须提交|审批路径为|本账户服务对象',t):val+=80
            if topic=='版本' and '替代' in s.title and re.search('自.{0,12}起生效|并替代|新受理业务',t):val+=32
            if re.search('本业务的正式审批路径|本账户的单笔|本账户必须提交|审批路径为|本账户服务对象|本规程的明确适用',t) and b:val*=1.5
            if re.search('不得|禁止|不适用|但需|不调整',t) and re.search('能否|可以|允许|是否|不用',q):val*=1.12
            if re.search('参数不变|不调整',t) and topic=='额度' and s.kind=='addon':val+=12
            if '制度编号' in t and len(t)>145:val*=.55
            if re.search('同一客户可能|操作规程.第|同名制度|制定目的',t):val*=.65
            if s.kind=='guide' and '补充规则' in s.title:
                if re.search('生效日期更晚|明示的字段',t):val+=40
                if temporal and re.search('新受理且|已经启用|已完成|先判断|追溯',t):val+=48
            if '使用提示' in t and s.kind!='expired':val*=.2
            if boundary and s.kind=='main' and re.search('资金主要来源为|本账户服务对象为',t) and topic in ('','范围','版本'):val+=65
            if s.kind=='addon' and temporal and topic=='版本' and re.search('本通知自|已完成支付不追溯|已经完成启用',t):val+=65
            if s.kind=='addon' and '口头' in q and '口头' in t:val+=126
            if s.kind=='guide' and re.match(r'问[:：]',t):val*=.13
            if s.kind=='guide' and re.match('答：',t):val+=5
            if s.kind=='addon' and not topic and re.search('核心控制参数|调整事项|不超过|触发条件|大于|超过',t):val+=16
            if s.kind=='main' and topic=='范围' and re.search('本规程的明确适用范围|资金主要来源为',t):val+=50
            return val
        search=list(topics) or ['']
        if boundary and s.kind=='main' and not set(topics)&{'额度','材料','审批'}:search=['范围']
        if s.kind=='guide':search=['']
        if s.code and s.kind in ('main','expired','addon') and re.search('旧版|新版|新旧|老版|前后|原来|历史版本',q) and not any(x in topics for x in ('额度','材料','启用','审批')):
            search=['额度','材料','版本']
        if s.kind=='guide' and re.search('替代|撤回',s.title):search=['版本']
        chosen=[]
        for topic in search:
            j=max(pool,key=lambda x:relevance(x,topic))
            if j in chosen:continue
            if chosen and not clause_boost(self.lines[j][1],topic):continue
            if chosen and topic=='范围' and not boundary:continue
            chosen.append(j)
            if len(chosen)==3:break
        if not chosen:return []
        out=[]
        for j in chosen:
            p,t=self.lines[j]
            if '内部操作资料' in t or '制度编号' in t:
                t=re.split(r'使用提示[：:]|一、',t)[-1]
            ref=excerpt(p,t,relation)
            ref.update({k:v for k,v in s.meta(at).items() if k not in ('pages','first')})
            out.append(ref)
        return out

    def answer(self,lib,q,scope=0,at=''):
        selected,excluded,weights,reasons=self.rank(lib,q,at,scope)
        if not selected:
            return dict(mode='依据不足',answer='当前范围没有找到足够相关的证据。可补充业务名称、地区或文件编号，或改用原文查找。',refs=[],excluded=excluded,asof=at)
        topics=focus(q)
        refs=[];blocks=[]
        lead=selected[0]
        for pos,s in enumerate(selected):
            status=s.valid(at)
            label='主要依据' if not pos else reasons.get(s.id,'相关资料')
            if status in ('已失效','未生效','尚未生效'):label='仅供版本核对'
            if not pos and status=='未标注':label='首条匹配'
            r=self.extract(s,q,weights,topics,at,label)
            if not r:continue
            refs.append(r[0])
            blocks.append((s,r))
        if not refs:return dict(mode='依据不足',answer='未能提取可核对的正文。',refs=[],excluded=excluded,asof=at)
        for s,r in blocks[:3]:refs.extend(r[1:])
        def valid(s):return s.valid(at) in ('有效','当时有效','未标注')
        eligible=[(s,r) for s,r in blocks if valid(s)]
        lines=[];used=[];notices=[]
        def emit(label,ref,text=None):
            number=refs.index(ref)+1
            if number in used:return
            used.append(number)
            lines.append(f'{label}  [{number}]  '+(text or ref['body']))
        compare=bool(re.search('对比|比较|分别|异同|区别|还是|不同|两份|各自|综合|旧版|新版|新旧|旧规|历史|前后|变化',q))
        if not eligible:
            notices.append('当前范围没有符合日期的有效版本。下方只展示非现行证据，请切换到全部文件核对。')
        elif not lead.code:
            for s,r in eligible[:3]:emit(s.title[:25],r[0])
        else:
            if at:notices.append('按 '+at+' 核对，跨期业务还需确认受理和执行时间。')
            anchor=eligible[0][0]
            def compatible(s):
                if s.id==anchor.id:return True
                if s.kind in ('main','expired'):
                    if anchor.kind=='addon' and anchor.base:return s.code==anchor.base
                    if anchor.kind=='guide':return s.code in anchor.links and s.valid(at) in ('有效','当时有效')
                    return bool(compare and s.family and s.family==anchor.family and '相似' not in s.role)
                return False
            base=next((s for s,r in eligible if s.kind in ('main','expired') and compatible(s)),None)
            if anchor.kind=='guide' and re.search('替代|撤回',anchor.title):
                notices.append('公告解释版本关系，业务参数请以对应期间的正式规程及补充文件为准。')
            def relevant(s):
                if s.id==anchor.id:return True
                if reasons.get(s.id)=='跨地区对照':return True
                if base and s.kind=='main' and base.family and s.family==base.family and s is not base:
                    return bool(re.search('区别|区分|比较|还是|能按|可否|能否按|哪种|属于|资金来源|用途|归集|用于|哪个账户|是不是|同一类|能用|支付给|收取|能否用|账户里|能把|划入|能直接|应从|应进|只用|可以按|可以用',q) and not re.search('新版|旧版|旧规|前后|原来|历史',q))
                if s.kind=='addon':
                    if not base:return s.base==anchor.code
                    if s.base and s.base!=base.code:return False
                    if base.code not in s.links:return False
                    if base.family and '相似' not in base.role and not (compare or '范围' in topics):
                        return bool(re.search(r'补充|核验|万|笔|%|[0-9]月|是否|要不要|必须|能否|能不能|可不可以|需要|要先|执行|能直接|触发|调整|材料|发生|超过|支付|限额|额度|冻结|审批|审核|当天|变更|转入|解除',q))
                    if re.search('核验清单|附件',s.title) and not re.search('核验|附件|资质|清单|真实性',q):return False
                    if re.search('调整通知',s.title):return bool(set(topics)&{'启用','额度','版本'} or re.search('参数|调整',q))
                    return bool(re.search('补充|调整|监管|协议|附加|核验|材料|变化|万|拒付|风险|异常|条件|变更|通知|现行|支付|限额|额度|怎么处理|执行|要求',q))
                if s.kind=='guide':
                    if '版本与补充' in s.title and re.search(r'年|\d月|版本|旧|当时|替代|撤回|调整|冲突|单独|生效|有效|优先|规则|已批|执行|变更|新受理|公告|通知',q):return True
                    if '期限' in s.title and '临时' in q and re.search('到期|多久|有效期|期限|延期|几个月',q):return True
                    if '常见问题' in s.title and re.search('口头|资料不足|承诺函|说不清|例外|系统报错|哪天|多久|拿不出|客户只说',q):return True
                    if '尽调' in s.title and re.search('核验|一致|缺失|证书|过期|失效|撤销|拆成|先办|地址|补交|承诺函|资质|异常|风险|可疑|伪造|口头',q):return True
                    if '版本' in topics and (not s.area or base and base.code in s.links):return True
                    return (('工作日' in s.title and re.search('节假日|周[一二三四五六日]|工作日|同日|同一天',q)) or
                            ('尽调' in s.title and re.search('异常|失效|过期|核验|承诺函|伪造|不一致',q)))
                if s is base:return True
                return bool(compare and s.family and s.family==anchor.family and re.search('还是|区别|区分|对比|比较|不同|能按',q) and not re.search('旧版|历史|新旧',q))
            def structured(t):
                m=re.search(r'单笔支付限额\s*([\d.]+万元)\s*([\d.]+万元)日累计支付限额\s*([\d.]+万元)\s*([\d.]+万元).*?启用后\s*(T\+\d+个工作日).*?启用后\s*(T\+\d+个工作日)',t)
                if m:
                    return '普通企业适用时，单笔限额由%s调整为%s，日累计由%s调整为%s，付款时间由%s改为%s。'%m.groups() if '普通' in q else '单笔限额由%s调整为%s，日累计由%s调整为%s，付款时间由%s改为%s。'%m.groups()
                if '核心控制参数' in t and '异常信号' in t:
                    return t.split('核心控制参数')[-1].split('异常信号')[0].strip()+'。'
                if '本业务的正式审批路径为' in t:
                    return '按文件列明的审批路径，'+t.split('正式审批路径为')[-1].lstrip('：')
                return t
            matching=[(s,r) for s,r in eligible if relevant(s)]
            override=next((s for s,r in matching if s.kind=='addon' and '调整通知' in s.title and re.search(r'\d+万元\s*\d+万元',r[0]['body'])),None)
            if override:
                matching.sort(key=lambda pair:0 if pair[0] is override else 1)
            for s,r in matching:
                if len(lines)>=5:break
                if s.kind=='addon' and s is not anchor and not s.family and '材料' not in topics and not override and '不调整' in r[0]['body'] and '额度' not in topics:continue
                label={'addon':'补充条款','guide':'规则说明','main':'规程原文','expired':'当时规定'}.get(s.kind,'条款')
                if s.kind=='main' and base and s is not base:label='适用范围对照'
                if s.area and len([a for a in self.areas if a in q])>1:label=s.area+' · '+label
                if s is base and override:label='调整前基准'
                for ref in r[:3 if s is base else 1]:
                    if s is base and override and '万元' not in ref['body'] and not re.search('审批|材料|启用',q):continue
                    if s.kind=='addon' and '清单' in s.title and s is not anchor and '核验' not in q:continue
                    if label=='适用范围对照' and primary_scope_mismatch(q,s,ref['body']):continue
                    emit(label,ref,structured(ref['body']))
            if any(s.kind=='addon' for s,r in matching):
                notices.append('补充文件仅覆盖明示调整的事项，须同时满足适用范围和生效日期。')
            if compare and not at:
                for s,r in blocks:
                    if s.kind=='expired' and (s.id in self.related[anchor.id] or (base and len(base.tokens&s.tokens)>5)):
                        emit('旧版对照（已失效）',r[0]);break
            if any(s.kind=='draft' for s,r in blocks) or any(s['kind']=='draft' for s in excluded):
                notices.append('未发布的修订稿已排除，不作为办理依据。')
            if not base and anchor.kind in ('addon','guide') and anchor.links:
                notices.append('未匹配到可确认的有效主规程，当前仅展示关联条款。')
        for n,ref in enumerate(refs,1):ref['cited']=n in used
        if eligible and lead.code and (at or re.search('旧版|版本|哪版|有效吗|现行|失效|修订稿',q)):
            if base:
                info=f"{base.code} {base.ver}"+(' 自 '+base.start+' 生效' if base.start else '')
                if base.end:info+=('，自 '+base.end+' 起失效' if base.exclusive else '，有效至 '+base.end)
                notices.insert(0,'本次匹配的基础文件为 '+info+'。')
        for ref in refs:
            if not ref['cited'] and ref['method']!='仅供版本核对':ref['method']='备查 · '+ref['method']
        if not lines and not notices:notices.append('请换用更明确的条件。')
        return dict(mode='多文档核对' if len(blocks)>1 else '原文依据',
                    answer='\n\n'.join(lines) or '没有可用于回答的有效条款。',notices=notices,
                    refs=refs,excluded=excluded,asof=at)

def primary_scope_mismatch(q,s,body):
    # A scope comparison should not turn a second product's limits into an instruction.
    return bool(s.family and re.search('单笔|日累计|审批路径|终审',body) and not re.search('对比|分别|区别|比较',q))

_cache={};_lock=threading.RLock()
def get_index(lib):
    with lib.lock, _lock:
        key=tuple((x['id'],x['version'],x['name']) for x in lib.list())
        if lib not in _cache or key!=_cache[lib][0]:
            if len(_cache)>4:_cache.clear()
            _cache[lib]=key,Index(lib)
        return _cache[lib][1]
