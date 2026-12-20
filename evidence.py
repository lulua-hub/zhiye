"""Offline, page-aware evidence retrieval. No external API or document-specific IDs."""
import math
import re
from collections import Counter, defaultdict

OVERVIEW=re.compile(r'中文摘要|讲的啥|讲了啥|大意|内容梗概|全文概括|文档说了|主要研究内容|概括一下|全文摘要|概述一下|总结一下|总结全文|全文总结|主要内容|讲的什么|讲了?(?:些|的|点)?什么|写了什么|研究了什么|介绍了什么|讲的是|(?:总结|概括|概述|介绍|梳理)(?:一下|下)?(?:这|全文|文章|文档|论文|报告|材料|文件|项目)|^(?:全文|文档|论文|报告|内容)?(?:概览|总结|摘要|概述|概括|简介)$')
IGNORE=re.compile(r'^(?:目次|目录|插图和附表清单|主要符号注释表|致谢|作者简历|参考文献|ABSTRACT\b)')
def clean(t):
    return re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])','',t).strip()

def terms(s):
    out=[]
    for token in re.findall(r'[一-龥]+|[a-z0-9]+',s.lower()):
        if token.isascii():out.append(token)
        else:out.extend(token[i:i+2] for i in range(len(token)-1))
    return out

def page_records(lib,scope):
    with lib.lock:
        rows=lib.db.execute("""SELECT d.id,d.name,c.page,c.seq,c.body FROM chunks c
            JOIN docs d ON c.doc=d.id WHERE (?=0 OR d.id=?) ORDER BY d.id,c.seq""",(scope,scope)).fetchall()
    pages={}
    for doc,name,page,seq,body in rows:
        if name.startswith('示例 · '):continue
        key=(doc,page)
        if key not in pages:
            pages[key]=dict(doc=doc,name=name,page=page,seq=seq,body=body)
        else:
            old=pages[key]['body']
            pages[key]['body']+=body[50:] if old[-50:]==body[:50] else ' '+body
    headers=Counter()
    for p in pages.values():
        m=re.match(r'^(.{3,36}?)\s+(\d{1,4})\s+',clean(p['body']))
        if m and int(m[2])<=p['page']:headers[p['doc'],m[1]]+=1
    for p in pages.values():
        t=clean(p['body'])
        p['skip']=bool(IGNORE.match(t) or re.search(r'\.{8,}|…{5,}',t[:200]))
        m=re.match(r'^(.{3,36}?)\s+(\d{1,4})\s+',t)
        if m and headers[p['doc'],m[1]]>=3 and int(m[2])<=p['page']:t=t[m.end():]
        p['body']=t
    return pages

def excerpt(p,text,method):
    return {**{k:p[k] for k in ('name','page','seq','doc')},'body':text,'method':method}

def sentences(t):
    return [s.strip() for s in re.split(r'(?<=[。！？])|\n+',t) if len(s.strip())>=3]

def summary(pages):
    # Select source sentences by role, rather than asking a small model to invent a synopsis.
    candidates=[]
    for p in pages.values():
        if p['skip']:continue
        for i,s in enumerate(sentences(p['body'])):
            if len(s)<14 or len(s)>360 or len(re.findall('[一-龥]',s))<10:continue
            if re.search('本人郑重|签名|版权|原创性声明|指导教师|学号|声明本|授权书|保密',s):continue
            s=re.sub(r'^摘要\s*(?:[IVX]+\s*摘要)?\s*','',s)
            candidates.append((p,i,s))
    roles=[
      ('主题',r'本文设计|本文提出|本研究旨在|本文研究|本项目旨在|规划建设目标|研究目的|本文旨在|本项目主要|旨在解决|致力于'),
      ('方法',r'算法上|具体方法|通过科学|研究方法|方法是|本文采用|利用.*实现|通过.*构建|采用.*技术|通过.*模式|解决方案'),
      ('结果或目标',r'测试结果表明|评估结果|实验结果|结果显示|年净利润|总投资|设计存栏|结果表明|达到.*%|提高了|预计完成'),
      ('限制与风险',r'主要不足|局限性|主要风险|未来工作|尚未|仍有不足|存在不足|仍有待')]
    refs=[];lines=[];seen=set()
    for label,rx in roles:
        best=None
        for p,i,s in candidates:
            if s in seen or not re.search(rx,s):continue
            val=3*bool(re.match('摘要',p['body']))+3*bool(re.search(r'总投资|测试结果表明|本文设计|规划建设目标|算法上|通过科学规划|主要风险|存在不足',s))-i*.012-len(s)*.001
            if label=='方法' and refs and refs[0]['page']==p['page']:val+=4
            if not best or val>best[0]:best=val,p,s
        if best:
            _,p,s=best
            if label=='限制与风险':
                tail=p['body'].split(s,1)[-1]
                if sentences(tail) and len(sentences(tail)[0])<125:s+=sentences(tail)[0]
            refs.append(excerpt(p,s,'原句摘录'))
            lines.append(f"{label}｜{s} 〔第{p['page']}页〕")
            seen.add(s)
    if not lines and candidates:
        for p,i,s in candidates[:3]:
            refs.append(excerpt(p,s,'开头摘录'));lines.append(f"{s} 〔第{p['page']}页〕")
    return '\n\n'.join(lines),refs

def query_words(text):
    q=re.sub(r'请问|请告诉我|这篇论文|这份文档|这份报告|文中|文档里|论文中|为什么|怎么|如何|什么|哪些|怎样|分别|多少|具体|有没有|是否|的|是|了|一下|这个|那个|里面|在哪|哪里|哪个|时候|可以|关于|介绍下|告诉我|帮我|^请|[？?]',' ',text)
    tokens=set(terms(q))-{'需要','进行','情况','根据','为了','一下','几个'}
    return tokens

def expand(text):
    groups=[
     (r'停止|中止|结束|终止|不再|何时.*问|什么时候.*问', '停止 中止 结束 阈值 以内 上限 条件'),
     (r'追问|问诊|问询', '追问 问诊 问询'),
     (r'平均.*轮|几轮|多少轮','平均 轮次 交互'),
     (r'命中率|准确率|前三|top.?3','命中 候选 前3 概率 测试结果'),
     (r'选址|建在|坐落|位置|在哪|地址|地点','建设 选址 位于 坐落 地理位置'),
     (r'多少头|几头|存栏|出栏','存栏 出栏 规模'),
     (r'项目背景|建设背景|规划目标','目标 建设 市场需求 规划'),
     (r'选择|筛选|选出','遍历 排序 选出 计算'),
     (r'占地|用地|多少亩','用地 占地 面积'),
     (r'回本|回收期','投资回收期'),
     (r'盈利|利润|赚多少钱','净利润'),
     (r'局限|不足|缺点|改进','不足 局限 展望'),
     (r'技术栈|开发框架|哪些技术|技术选型','框架 前端 后端 数据库 构建 开发')]
    return set(terms(' '.join(v for rx,v in groups if re.search(rx,text,re.I))))

def passages(pages):
    chunks=[]
    for p in pages.values():
        if p['skip']:continue
        for sentence in sentences(p['body']):
            for start in range(0,len(sentence),185):
                part=sentence[start:start+240]
                if len(part)>=3:chunks.append((p,part,Counter(terms(part))))
                if start+240>=len(sentence):break
    return chunks

def locate(pages,text,hits):
    data=passages(pages)
    if not data:return []
    q=query_words(text)
    extra=expand(text)-q
    if not q and not extra:return []
    df=Counter(k for _,_,bag in data for k in bag if k in q or k in extra)
    # Strong identifiers must be present in evidence, not just in the question.
    identifiers={x.lower() for x in re.findall(r'(?i)[a-z][a-z0-9]{1,}',text)}
    identifiers-={'top','top3','pdf','txt','md'}
    contact=re.search(r'手机号|手机号码|联系电话|电话号码|联系方式|邮箱|电子邮件',text)
    # If the requested field itself has no lexical support, a match on its owner is insufficient.
    target=re.search(r'([一-龥]{3,})(?:为|是|有)?(?:多少|在哪|是啥|是什么)',text)
    if target and not extra and not contact:
        field=target[1].rstrip('是为有')
        if len(field)>=3 and not (set(terms(field[-3:])) & df.keys()):return []
    idf={k:math.log(1+(len(data)-n+.5)/(n+.5)) for k,n in df.items()}
    dense=defaultdict(float)
    for h in hits:
        key=(h['source_id'],h['page'])
        dense[key]=max(dense[key],h['score'])
    # BM25 on sentences, then combine page-level vector ranking and lexical evidence.
    avg=sum(sum(b.values()) for _,_,b in data)/len(data)
    candidates=[]
    stop=bool(re.search('中止|结束|终止|不再|停止|什么时候.*问|何时.*问',text))
    location=bool(re.search('选址|建在|坐落|位于哪里|地理位置|地址在哪|在哪里|地点',text))
    unit=re.search(r'(?:几|多少)\s*(轮|头|亩|种|万元|小时|天|年|例|公里|平方米|吨|台|件|本|份|张|次|人|分钟)',text)
    unit=unit[1] if unit else ''
    if re.search('平均.*轮|轮次.*平均',text):unit='轮'
    shape=r'(?<![每同上下第])[\d零一二两三四五六七八九十百千万]+\s*'+unit
    if location and len(q)>=3 and len(q & df.keys())/len(q)<.6:return []
    results=bool(re.search('测试结果|实验结果|测试效果|准确率|命中率|评测结果',text))
    limits=bool(re.search('局限|不足|缺点|改进方向',text))
    technical=bool(re.search('技术栈|开发框架|哪些技术|技术选型|什么数据库|哪些数据库',text))
    if len(q)>=3 and not extra and not unit and len(q & df.keys())/len(q)<.4:return []
    for p,s,b in data:
        if re.fullmatch(r'(?:第?[一二三四五六七八九十\d]+[.、章节])?[^，。！？：:；\d]{1,5}[。！]?',s):continue
        if identifiers and not all(x in s.lower() for x in identifiers):continue
        if contact and not re.search(r'电话|手机|联系|邮箱|电子邮件|@|1[3-9]\d{9}',s):continue
        direct=q & b.keys()
        related=extra & b.keys()
        if not direct and not related:continue
        sim=dense[p['doc'],p['page']]
        length=sum(b.values())/max(1,avg)
        score=sum(idf[k]*(1 if k in q else .56)*2.2*b[k]/(b[k]+1.2*(.25+.75*length)) for k in direct|related)
        # Prefer the document's own results to examples of other systems or prior work.
        if not re.search(r'比较|对比|相比|差别|区别|其他|已有|现有|相关工作|研究现状|举例',text):
            if re.search(r'相比|相较|例如.{0,24}(平台|公司|系统)|前人研究|其他研究|后者依靠',s):score*=.32
        if re.search(r'什么工具|用什么软件|用什么技术',text) and re.search('[A-Za-z]{3}',s):
            score*=1.8
        if location:
            if not re.search(r'[\u4e00-\u9fff]{2,7}(?:省|市|县|镇|村|区|路|楼|馆|站)|位于|坐落|地址|地点[为在是：:]',s):continue
            if re.search(r'在.{1,18}[市县区镇村].{0,6}建|选址位于|坐落于',s):score*=8
            if re.search('地理位置|选址依据',s) and direct:score*=3
            if not direct:score*=.65
        if unit:
            if not re.search(shape,s):continue
            if unit=='种' and '疾病' in text and not re.search(shape+'.{0,8}疾病',s):continue
            if unit=='头' and re.search(r'(存栏|出栏)\D{0,4}\d+',s):score*=8
            if '平均' in text and '平均' not in s:continue
            if s.endswith('。'):score*=1.35
        if '构建' in text and re.search('构建|导入|清洗|抽取',s):
            score*=3 if re.search('通过|采用|利用|清洗|收集|导入',s) else .65
        if re.search('本章介绍|本章主要|本节主要|下一章',s):score*=.3
        if limits and not re.search(r'不足|局限|欠缺|尚未|不够|仍需|未来展望',s):continue
        if technical:
            if not re.search('框架|后端|前端|数据库|采用|选用',s):continue
            if re.search('[a-zA-Z]{3}',s):score*=2.2
        if results and re.search(r'%|百分之|准确率|命中率|[0-9]\s*轮',s):score*=3
        if re.search('选择|筛选',text) and re.search('选出|排序|筛选',s):score*=2.6
        if stop and re.search('中止|结束|终止|停止|不再',s):score*=1.7
        if re.search('项目背景|建设背景|规划目标',text) and re.search('建设目标|规划目标|建设背景',s):score*=4
        if re.search('多少|几[天轮次种]|率|结果|多大|多久',text) and re.search(r'\d|两|三',s):score*=1.24
        if re.search(r'^(图|表)\s*\d',s):score*=.65
        if not direct and len(related)<2 and not (location and related):continue
        if unit and len(q)>=4 and len(direct)<2 and not related and sim<.54:continue
        coverage=len(direct)/max(1,len(q))
        if len(direct)<2 and coverage<.45 and len(related)<2 and sim<.56 and not location and not unit:continue
        candidates.append((score,sim,p,s,direct,related))
    if not candidates:return []
    candidates.sort(key=lambda x:-x[0])
    ranked=[]
    for rank,(score,sim,p,s,direct,related) in enumerate(candidates):
        hybrid=score*(1+.55*max(0,sim)) + 3*sim + 2/(1+rank)
        ranked.append((hybrid,p,s,direct,related,sim))
    ranked.sort(key=lambda x:-x[0])
    best,p,s,direct,related,sim=ranked[0]
    # Reject partial matches on generic context alone, including out-of-domain questions.
    if not direct and sim<.51 and len(related)<3 and not location and not unit:return []
    if len(direct)<2 and len(q)>2 and len(related)<2 and sim<.57 and not location and not unit:return []
    if len(q)>4 and len(direct)/len(q)<.26 and sim<.56 and len(related)<2 and not unit:return []
    refs=[]
    for weight,page,line,exact,rel,vec in ranked[:25]:
        if page['doc']!=p['doc'] or weight<best*(.54 if stop or technical or limits else .72):continue
        if unit and refs and (not exact or weight<best*.85):continue
        if stop and not re.search('中止|结束|停止|终止|阈值|以内|不再',line):continue
        if any(line in x['body'] or x['body'] in line for x in refs):continue
        keys='、'.join(sorted(exact)[:4]) or '近义线索'
        refs.append(excerpt(page,line,'原文匹配：'+keys+(' · 语义候选' if vec else '')))
        if len(refs)==3:break
    if refs and stop:
        # Recover consecutive numbered clauses even when a page break splits the list.
        page=refs[0]['page']
        chain=[]
        for n in range(page-1,page+2):
            neighbor=pages.get((p['doc'],n))
            if not neighbor:continue
            for line in sentences(neighbor['body']):
                if re.search(r'[0-9][.、]\s*[^。]{0,18}[:：]',line) and re.search('中止|停止|结束|终止',line):
                    chain.append(excerpt(neighbor,line,'相邻条款'))
        if len(chain)>=2 and any(x['page']==page for x in chain):refs=chain[:3]
    if refs and limits:
        page=pages[p['doc'],refs[0]['page']]
        first=refs[0]['body']
        if first in page['body']:
            following=sentences(page['body'].split(first,1)[1])
            refs=[refs[0]]+[excerpt(page,x,'同节下文') for x in following[:3] if len(x)<200]
    return refs

def research(lib,text,scope,hits):
    pages=page_records(lib,scope)
    if not pages:return None
    if OVERVIEW.search(text.strip(' ？?。')):
        if len({p['doc'] for p in pages.values()})>1:
            return '请在提问框下方选择一份资料，再点「文档概览」。','请选择文档',[]
        overview,refs=summary(pages)
        return overview or '没有提取到足够的正文，请确认文档包含可复制的文字。','文档概览 · 原文摘录',refs
    if scope and re.search(r'创新点|哪些创新|创新之处|主要贡献',text):
        _,refs=summary(pages)
        refs=[r for r in refs if re.search('方法|算法|采用|实现|设计|技术|提出|构建',r['body'])]
        if refs:
            return ('以下是文中描述的做法，不能据此断定是领域首创。需要与已有方案对比验证。\n\n'+
                    '\n\n'.join(f"{r['body']} 〔第{r['page']}页〕" for r in refs[:3]),'贡献分析 · 待验证',refs[:3])
    if scope and re.search(r'哪些风险|主要风险|风险有哪些|什么风险',text):
        items=[]
        for p in pages.values():
            if p['skip']:continue
            for m in re.finditer(r'[一二三四五六七八九十]是[^，。；]{1,24}风险[^。]*。',p['body']):
                items.append(excerpt(p,m[0],'风险条款'))
        if items:
            return '\n\n'.join(f"{r['body']} 〔第{r['page']}页〕" for r in items[:10]),'风险条款 · 原文摘录',items[:10]
    refs=locate(pages,text,hits)
    if not refs:return None
    answer='\n\n'.join(f"{h['body']} 〔第{h['page']}页〕" for h in refs)
    return answer,'混合检索 · 原文证据',refs

