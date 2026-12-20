'use strict'
const $=id=>document.getElementById(id)
const paths={
 search:'M20 20l-5-5 M10 17a7 7 0 1 0 0-14 7 7 0 0 0 0 14',
 stack:'M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4',
 chart:'M3 3v18h18 M8 16v-4 M13 16V5 M18 16V9',
 plus:'M5 12h14 M12 5v14',close:'M6 6l12 12 M6 18L18 6',
 book:'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 calendar:'M4 5h16v15H4z M4 10h16 M8 3v4 M16 3v4',
 box:'M3 8h18v12H3z M2 4h20v4H2z M10 12h4',
 scope:'M3 9V4h5 M16 4h5v5 M21 15v5h-5 M8 20H3v-5 M9 12h6',
 doc:'M5 2h9l5 5v15H5z M14 2v6h5 M9 12h6 M9 16h6',
 left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',external:'M13 4h7v7 M20 4l-9 9 M10 5H4v15h15v-6'
}
function icon(key){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 for(const [k,v] of Object.entries({width:16,height:16,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor','stroke-width':1.7,'stroke-linejoin':'round','stroke-linecap':'round','aria-hidden':'true'}))svg.setAttribute(k,v)
 const path=document.createElementNS(svg.namespaceURI,'path');path.setAttribute('d',paths[key]);svg.append(path);return svg
}
document.querySelectorAll('[data-icon]').forEach(el=>el.prepend(icon(el.dataset.icon)))
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function btn(text,fn,cls='plain'){const n=el('button',text,cls);n.type='button';n.onclick=fn;return n}
async function api(url,body,method){
 const opts={method:method||(body?'POST':'GET'),cache:'no-store'}
 if(body instanceof FormData)opts.body=body
 else if(body){opts.body=JSON.stringify(body);opts.headers={'Content-Type':'application/json'}}
 const r=await fetch(url,opts)
 if(!r.ok){let v=await r.json().catch(()=>({}));throw Error(typeof v.detail==='string'?v.detail:'操作失败，请检查输入或刷新重试')}
 return r.json()
}
let timer
function toast(msg){clearTimeout(timer);$('toast').hidden=false;$('toast').textContent=msg;timer=setTimeout(()=>$('toast').hidden=true,3900)}
let docs=[],space='bank',mode='ask',tab='search',current=0,run=0,readRun=0,loadRun=0,stats=null
const bank=()=>space==='bank',getDoc=id=>docs.find(d=>d.doc===Number(id))
const kind=s=>({main:'基础规程',addon:'补充文件',guide:'说明与指引',expired:'历史版本',draft:'修订稿'})[s]||'资料'
function badge(s){return el('span',s,'tag '+(s==='未标注'?'gray':['有效','当时有效'].includes(s)?'':'off'))}
function name(d){return (d.code?d.code+'  ':'')+d.title}
function dateInfo(d){return d.start?d.start+(d.end?(d.exclusive?' 至 '+d.end+' 前':' 至 '+d.end):' 起生效'):'生效日期未标注'}
function reset(){
 advanced(false);
 run++;readRun++;current=0;$('out').replaceChildren();$('examples').replaceChildren();$('message').textContent='';$('q').value='';$('at').value='';showDate();$('go').disabled=false
 $('scope').value='0';setMode('ask');document.body.classList.remove('reader','showSide');$('main').scrollTop=0
}
function switchTab(next){
 tab=next;document.body.dataset.tab=next;if(next==='records')drawLog();document.body.classList.toggle('wide',next!=='search')
 document.body.classList.remove('showSide')
 for(const t of ['search','library','review','records'])$(t).hidden=t!==next
 document.querySelectorAll('[data-tab]').forEach(n=>n.classList.toggle('on',n.dataset.tab===next))
 $('main').scrollTop=0
 if(next==='review')loadStats().catch(e=>toast(e.message))
}
document.querySelectorAll('[data-tab]').forEach(n=>n.onclick=()=>switchTab(n.dataset.tab))
function setMode(m){
 mode=m
 if(m!=='ask')advanced(true)
 $('query').classList.toggle('overview',m==='overview')
 document.querySelectorAll('[data-mode]').forEach(n=>n.classList.toggle('on',n.dataset.mode===mode))
 $('q').hidden=m==='overview';$('q').required=m!=='overview'
 $('q').placeholder=m==='literal'?'输入要逐字查找的内容':bank()?'搜索条款，或询问某个日期适用的规定':'输入有关所选文档的问题'
 $('when').hidden=m!=='ask';$('resetDate').hidden=m!=='ask'||!$('at').value
 $('go').replaceChildren(icon('search'),m==='overview'?'生成概览':m==='literal'?'查找':'检索')
}
document.querySelectorAll('[data-mode]').forEach(n=>n.onclick=()=>{expire();setMode(n.dataset.mode);if(mode==='overview'&&!Number($('scope').value)&&current)$('scope').value=String(current);if(mode!=='overview')$('q').focus()})
function drawDocs(){
 const k=$('filter').value.trim().toLowerCase(),st=$('status').value
 const visible=docs.filter(d=>(!st||d.status===st)&&(!k||[d.name,d.version,d.code,d.title].join(' ').toLowerCase().includes(k)))
 $('count').textContent='文档  '+visible.length
 $('docs').replaceChildren();$('docRows').replaceChildren()
 $('libraryNote').textContent=bank()?'公开模拟制度，仅供检索与版本测试。点击标题查看原文，使用左侧搜索和状态筛选。':'文件只保存在本机。更新前会显示索引变化，原始磁盘文件不受影响。'
 for(const d of visible){
  const b=btn('',()=>{switchTab('search');preview(d.doc,d.first,'',false)},'doc')
  b.dataset.doc=d.doc;b.title=d.name;b.classList.toggle('active',d.doc===current)
  const info=el('div');info.append(el('span',d.title,'name'),el('small',[d.code,d.version,d.pages+' 页',d.status==='有效'||d.status==='未标注'?'':d.status].filter(Boolean).join('  ·  '),['已失效','未生效'].includes(d.status)?'bad':''))
  b.append(icon('doc'),info);$('docs').append(b)
  const row=el('tr'),op=el('div',undefined,'row')
  op.append(btn('检索',()=>restrict(d.doc)))
  if(!bank())op.append(btn('更新',()=>update(d)),btn('删除',()=>remove(d)))
  for(const node of [btn(name(d),b.onclick,'link'),d.version||'—',badge(d.status),d.pages,op]){
    const td=el('td');td.append(node);row.append(td)
  }
  $('docRows').append(row)
 }
 if(!visible.length)$('docs').append(el('div',docs.length?'无匹配文档':'点击右上角导入文件。','empty'))
}
$('filter').oninput=drawDocs;$('status').onchange=drawDocs
$('browse').onclick=()=>document.body.classList.toggle('showSide')
$('main').addEventListener('click',e=>{if(!e.target.closest('#browse'))document.body.classList.remove('showSide')})
async function loadSpace(s,example=false,selected=0){
 $('libspace').value=s;$('disclaimer').textContent=s==='bank'?'公开模拟制度 · 仅供演示':'个人资料 · 本机检索'
 const id=++loadRun;reset();space=s;$('space').value=s;$('filter').value='';$('status').value='';docs=[];drawDocs()
 $('scope').replaceChildren(new Option('全部文档','0'));$('sidefoot').textContent=bank()?'模拟制度 · 仅供检索评测':'本地存储 · 个人文件不与示例混检'
 const result=await api('/catalog?space='+s)
 if(loadRun!==id)return
 docs=result.docs
 for(const d of docs)$('scope').add(new Option(name(d),d.doc))
 drawDocs()
 if(selected&&getDoc(selected))$('scope').value=String(selected)
 examples()
 if(example&&bank()&&tab==='search'&&!$('q').value&&docs.length)askExample(samples[2],true)
 if(selected&&getDoc(selected)){switchTab('search');preview(selected,getDoc(selected).first,'',true)}
}
$('space').onchange=()=>{switchTab('search');loadSpace($('space').value).catch(e=>toast(e.message))}
const samples=['上海普通基本户目前单笔和日累计支付额度是多少？','成都工程款专户由谁终审，可以自动终审吗？','成都和上海工程款专户的支付限额分别是多少？','2025年1月15日成都工程款专户要交什么材料？','成都工程款专户新旧版本的额度有何区别？']
function examples(){
 const box=$('examples');box.replaceChildren()
 if(!docs.length){box.append(el('p','导入 PDF、TXT 或 Markdown 后即可提问。','empty'));return}
 const scoped=Number($('scope').value)>0
 const hints=scoped?['查看所选文档概览']:(bank()?samples.filter(q=>q!==$('q').value):['比较不同文档中的研究方法','各份资料分别给出了哪些测试结果？'])
 box.append(el('b',scoped?'单文档操作':'示例检索'))
 for(const q of hints.slice(0,3))box.append(btn(q,()=>{if(scoped){setMode('overview');ask()}else askExample(q)},'example'))
}
function askExample(q,auto=false){setMode('ask');$('q').value=q;$('scope').value='0';$('at').value='';showDate();ask(auto)}
function showDate(){$('dateText').textContent=$('at').value||'自动日期';$('resetDate').hidden=!$('at').value||mode!=='ask'}
function expire(){
 run++;readRun++;$('go').disabled=false;$('out').replaceChildren();$('message').textContent='';document.body.classList.remove('reader')
}
$('at').onchange=()=>{expire();showDate()}
$('resetDate').onclick=()=>{expire();$('at').value='';showDate()}
$('scope').onchange=()=>{run++;$('go').disabled=false;$('out').replaceChildren();$('message').textContent='';examples();let d=getDoc($('scope').value);if(!d)document.body.classList.remove('reader');if(d)preview(d.doc,d.first,'',true)}
function restrict(id){switchTab('search');reset();$('scope').value=String(id);$('scope').onchange();$('q').focus()}
$('clear').onclick=()=>{reset();drawDocs();examples();$('q').focus()}
$('query').onsubmit=e=>{e.preventDefault();ask()}
$('q').onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing&&!e.shiftKey){e.preventDefault();ask()}}
async function ask(auto=false,generate=false){
 const scope=Number($('scope').value),q=mode==='overview'?'这份文档主要讲了什么？':$('q').value.trim()
 if(!docs.length)return toast('请先导入资料')
 if(mode==='overview'&&!scope)return toast('请先在检索范围中选择一份文档')
 if(!q)return $('q').focus()
 const key=++run;readRun++;document.body.classList.remove('reader')
 $('go').disabled=true;$('out').replaceChildren();$('message').textContent=generate?'正在本机整理…':'正在检索…'
 const payload={q,scope,space,at:mode==='ask'?$('at').value||null:null,literal:mode==='literal',cross:!bank()&&!scope&&docs.length>1&&!/[a-z]{2,10}-\d{3,10}/i.test(q),generate}
 if(!bank()&&!scope&&docs.length===1)payload.scope=docs[0].doc
 if(!bank()&&payload.scope){
  const doc=getDoc(payload.scope)
  payload.cross=Boolean(doc&&(doc.code||doc.start||doc.status!=='未标注'))
 }
 try{
  const r=await api('/ask',payload)
  if(key!==run)return
  $('message').textContent=''
  if(!auto)remember(payload)
  inspectResult(r,payload)
  display(r,auto,payload)
 }catch(e){if(key===run)$('message').textContent=e.message}
 finally{if(key===run)$('go').disabled=false}
}
function display(r,auto,payload){
 const out=$('out');out.replaceChildren()
 const head=el('div',undefined,'row');head.append(el('h2',r.refs.length?(payload.literal?'匹配结果':'核对结果'):'未找到依据'))
 if(!bank()&&payload.scope&&mode==='ask'&&r.refs.length&&!payload.generate&&r.mode==='混合检索 · 原文证据')head.append(btn('本地模型整理',()=>ask(false,true)))
 out.append(head)
 const answer=el('div',undefined,'summary')
 for(const line of r.answer.split('\n\n')){
  const p=el('p'),m=line.match(/^(.{1,28}?)\s+\[(\d+)\]\s+([\s\S]+)$/)
  if(m&&r.refs[+m[2]-1]){
   const h=r.refs[+m[2]-1]
   p.append(el('strong',m[1]),btn(h.code||m[2],()=>openHit(h,+m[2]),'chip'),m[3])
  }else p.textContent=line
  answer.append(p)
 }
 out.append(answer)
 if(r.notices?.length){
  const n=el('div',undefined,'note');for(const t of r.notices)n.append(el('div',t));out.append(n)
 }
 const cited=r.refs.map((h,i)=>[h,i+1]).filter(([h])=>h.cited!==false)
 const rest=r.refs.map((h,i)=>[h,i+1]).filter(([h])=>h.cited===false)
 if(cited.length){
  const h=el('div',undefined,'row sectionTitle');h.append(el('b','引用原文  '+cited.length),el('span','点击定位至原文','meta'));out.append(h)
  for(const [hit,i] of cited)out.append(refButton(hit,i))
 }
 if(rest.length){
  const box=el('details');box.append(el('summary','备查资料  '+rest.length+' · 未用于回答'))
  for(const [hit,i] of rest)box.append(refButton(hit,i))
  out.append(box)
 }
 if(r.excluded?.length){
  const box=el('details');box.append(el('summary','不适用的版本  '+r.excluded.length))
  for(const d of r.excluded)box.append(btn(d.status+' · '+name(d)+' · '+dateInfo(d),()=>preview(d.doc,d.first,'',false,d),'example'))
  out.append(box)
 }
 const first=compact(r,payload,cited,answer,head)
 if(first)openHit(first[0],first[1],true)
 else document.body.classList.remove('reader')
 examples()
}
function refButton(h,i){
 const b=btn('',()=>openHit(h,i),'ref');b.dataset.ref=i
 const line=el('div',undefined,'row')
 line.append(el('span',String(i).padStart(2,'0'),'meta'),el('b',h.title?name(h):h.name))
 if(h.status)line.append(badge(h.status))
 line.append(el('span','第 '+h.page+' 页','meta'));b.append(line,el('p',h.body));return b
}
function openHit(h,num,auto=false){
 document.querySelectorAll('[data-ref]').forEach(n=>n.classList.toggle('active',+n.dataset.ref===num))
 const src=getDoc(h.doc||h.source_id)||docs.find(d=>d.name===h.name)
 if(src)preview(src.doc,h.page,h.body,auto,h)
}
async function preview(id,page,quote,auto=false,hit=null){
 const d=getDoc(id);if(!d)return
 const k=++readRun;current=id
 document.body.classList.remove('showSide');document.body.classList.add('reader')
 $('reader').classList.toggle('auto',auto)
 document.querySelectorAll('.doc').forEach(n=>n.classList.toggle('active',+n.dataset.doc===id))
 const h=$('sourceHead'),meta=el('div',undefined,'lineMeta')
 meta.append(badge(hit?.status||d.status),d.code?[d.code,d.version,kind(d.kind)].filter(Boolean).join('  ·  '):d.pages+' 页')
 if(d.start)meta.append(el('span',dateInfo(d),'meta'))
 h.replaceChildren(el('h2',d.title),meta);$('paperText').textContent='读取中…'
 $('pdf').hidden=!bank();$('pdf').href='/source/'+id+'#page='+page
 $('prev').disabled=$('next').disabled=true
 try{
  const p=await api('/library/'+id+'/page/'+page+'?space='+space)
  if(k!==readRun)return
  $('pageN').textContent='第 '+p.page+' 页 / 共 '+d.pages+' 页'
  for(const [key,num] of [['prev',p.prev],['next',p.next]]){
   $(key).disabled=!num;$(key).onclick=()=>preview(id,num,'',false,hit)
  }
  const paper=$('paperText');paper.replaceChildren()
  const pos=quote?p.body.indexOf(quote):-1
  function text(t){for(const s of t.split(/(\s[一二三四五六七八九十]+、)/))paper.append(s.match(/^\s[一二三四五六七八九十]+、$/)?el('strong',s):document.createTextNode(s))}
  if(pos!==-1){text(p.body.slice(0,pos));paper.append(el('mark',quote));text(p.body.slice(pos+quote.length))}
  else text(p.body)
  const mark=paper.querySelector('mark');$('paper').scrollTop=0
  if(mark)$('paper').scrollTop=Math.max(0,mark.getBoundingClientRect().top-$('paper').getBoundingClientRect().top-$('paper').clientHeight*.22)
 }catch(e){if(k===readRun)$('paperText').textContent=e.message}
}
$('closeReader').onclick=()=>{document.body.classList.remove('reader');readRun++}
$('restrict').onclick=()=>restrict(current)
$('overview').onclick=()=>{restrict(current);setMode('overview');ask()}

$('add').onclick=()=>{$('importResult').textContent='';$('importDialog').showModal()}
$('upload').onclick=async()=>{
 const files=Array.from($('file').files),text=$('note').value.trim()
 if(!files.length&&!text){$('importResult').textContent='请选择文件或粘贴正文';return}
 const messages=[];let last=0
 $('upload').disabled=true
 try{
  for(const file of files){
   $('importResult').textContent='正在解析 '+file.name
   try{const f=new FormData();f.append('file',file);last=(await api('/upload',f)).doc}
   catch(e){messages.push(file.name+' · '+e.message)}
  }
  if(text)try{last=(await api('/note',{name:$('noteName').value,text})).doc;$('noteName').value=$('note').value=''}catch(e){messages.push(e.message)}
  if(last)await loadSpace('personal',false,last)
  $('file').value=''
  if(!messages.length){$('importDialog').close();toast('导入完成，已切换到我的资料库')}
  else $('importResult').textContent=messages.join('\n')
 }catch(e){$('importResult').textContent=e.message}
 finally{$('upload').disabled=false}
}
async function remove(d){
 if(bank()||!confirm('从个人知识库删除「'+d.name+'」？磁盘原文件不受影响。'))return
 try{await api('/library/'+d.doc,null,'DELETE');await loadSpace('personal');toast('已从个人资料库移除')}
 catch(e){toast(e.message)}
}
function update(d){
 if(bank())return
 const picker=el('input');picker.type='file';picker.accept='.txt,.md,.pdf'
 picker.onchange=async()=>{
  if(!picker.files.length)return
  const form=new FormData();form.append('file',picker.files[0])
  const path='/library/'+d.doc+'/revision?version='+d.revision
  try{
   const r=await api(path,form)
   if(r.unchanged)return toast('正文未发生变化')
   if(!confirm('替换「'+d.name+'」并保留原名称？将复用 '+r.reused+' 段，重算 '+r.encoded+' 段，移除 '+r.removed+' 段。'))return
   await api(path+'&confirm='+r.digest,form)
   await loadSpace('personal',false,d.doc);toast('索引已更新')
  }catch(e){toast(e.message)}
 };picker.click()
}
async function loadStats(){
 if(!stats){
  stats=await api('/evaluation')
  $('split').replaceChildren(...Object.keys(stats.stats.full).map(k=>new Option(k+' · '+stats.stats.full[k].n+' 题',k)))
 }
 renderStats()
}
function renderStats(){
 const split=$('split').value,miss=$('miss').value,data=stats.stats
 const table=el('table')
 function line(cells,type='td'){let r=el('tr');for(const x of cells)r.append(el(type,x));table.append(r)}
 line(['指标','旧版','纯向量','新版'],'th')
 for(const [key,label] of [['top1','首条命中'],['complete','候选找全'],['cited_all','引用找全'],['precision','候选精确率'],['avg_docs','平均来源数']]){
  line([label,...['old','dense_full','full'].map(k=>{
   const v=data[k][split];if(key==='cited_all'&&k==='dense_full')return '—'
   if(key==='avg_docs')return v[key]
   if(key==='precision')return v[key]+'%'
   const n=v[key]??v.complete;return n+' / '+v.n+'  ('+(100*n/v.n).toFixed(1)+'%)'
  })])
 }
 $('numbers').replaceChildren(table)
 const tbody=$('evalRows');tbody.replaceChildren()
 for(const r of stats.rows){
  if(split!=='全量'&&r.tag!==split&&r.split!==split)continue
  if(miss==='cited'?r.gold.split(' ').every(i=>r.cited.split(' ').includes(i)):(miss&&r[miss]==='1'))continue
  const tr=el('tr'),cell=el('td')
  const b=btn(r.question,async()=>{switchTab('search');if(!bank())await loadSpace('bank');askExample(r.question)},'link')
  cell.append(el('div',r.id+' · '+r.tag+' · '+r.split,'meta'),b);tr.append(cell)
  for(const field of ['gold','found','cited'])tr.append(el('td',r[field]||'—'))
  tbody.append(tr)
 }
 if(!tbody.children.length)tbody.append(el('tr','该条件下没有记录'))
}
$('split').onchange=$('miss').onchange=renderStats
document.addEventListener('keydown',e=>{if(e.key==='Escape')document.body.classList.remove('showSide','reader')})
let memory=[]
try{memory=JSON.parse(localStorage.getItem('zhiye.log.v1')||'[]')}catch{}
function persist(){try{localStorage.setItem('zhiye.log.v1',JSON.stringify(memory))}catch{toast('浏览器限制存储，仅在本页保留')}}
function remember(p){
 const x={q:p.q,space,mode,at:p.at,doc:getDoc(p.scope)?.name||'',time:Date.now()}
 const old=memory.find(v=>['q','space','mode','at','doc'].every(k=>v[k]===x[k]))
 x.star=old?.star||false;memory=[x,...memory.filter(v=>v!==old)]
 if(memory.length>80)memory.splice(memory.findLastIndex((v,i)=>i&&!v.star),1)
 persist()
}
function drawLog(){
 const list=$('entries');list.replaceChildren()
 for(const x of memory.filter(x=>!$('saved').selectedIndex||x.star)){
  const row=el('div',undefined,'record'),block=el('div')
  block.append(btn(x.q,async()=>{
   switchTab('search')
   try{
    await loadSpace(x.space)
    const d=docs.find(d=>d.name===x.doc)
    if(x.doc&&!d)return toast('原文档已移除，请重新选择')
    $('scope').value=String(d?.doc||0);$('at').value=x.at||'';showDate();setMode(x.mode);$('q').value=x.q;ask()
   }catch(e){toast(e.message)}
  },'link'),el('small',[x.space==='bank'?'制度示例库':'我的资料库',x.doc,x.at,new Date(x.time).toLocaleString('zh-CN')].filter(Boolean).join(' · '),'meta'))
  row.append(block,btn(x.star?'★ 已收藏':'☆ 收藏',()=>{x.star=!x.star;persist();drawLog()}),btn('移除',()=>{memory=memory.filter(v=>v!==x);persist();drawLog()}))
  list.append(row)
 }
 if(!list.children.length)list.append(el('p','暂无记录','empty'))
}
$('saved').onchange=drawLog
$('erase').onclick=()=>{if(confirm('清除本机检索记录和收藏？')){memory=[];persist();drawLog()}}
function download(text,file){
 const a=el('a');a.href=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1500)
}
$('download').onclick=()=>download(memory.filter(x=>!$('saved').selectedIndex||x.star).map(x=>[new Date(x.time).toLocaleString(),x.space,x.doc,x.at,x.star?'★':'',x.q].filter(Boolean).join(' · ')).join('\n'),'知页检索记录.txt')
function advanced(v){$('modes').hidden=!v;$('advanced').textContent=v?'收起 ⌃':'高级检索 ⌄'}
$('advanced').onclick=()=>{if(!$('modes').hidden){setMode('ask');advanced(false)}else advanced(true)}
$('libspace').onchange=()=>loadSpace($('libspace').value).catch(e=>toast(e.message))
function inspectResult(r,p){
 $('trace').replaceChildren(el('h3',p.q),el('p',r.mode+' · '+r.seconds.toFixed(3)+' 秒 · '+r.refs.length+' 个候选片段'))
 for(const h of r.refs)$('trace').append(el('p',[h.cited===false?'备查':'引用',h.code||h.name,'第 '+h.page+' 页',h.method,h.score?.toFixed?.(3)].filter(Boolean).join(' · ')),el('div',h.body))
}
function family(title){
 return (title||'').replace(/（旧版）|建筑企业|操作规程/g,'').trim()
}
function compact(r,p,cited,answer,head){
 const out=$('out'),text=[p.q,r.answer,...(r.notices||[]),...cited.map(([h,n])=>'['+n+'] '+h.name+' · 第 '+h.page+' 页')].join('\n\n')
 if(!cited.length)return null
 const tools=el('div',undefined,'row')
 tools.append(btn('复制结果',async()=>{try{await navigator.clipboard.writeText(text);toast('已复制结果及出处')}catch{toast('请使用导出功能')}},'link'),btn('导出',()=>download(text,'知页检索结果.txt'),'link'))
 head.append(tools)
 const limits=[]
 for(const [h,n] of cited){
  const m=(h.body||'').match(/单笔支付限额为\s*([\d,.]+)\s*万元[，,、 ]+\s*日累计支付限额为\s*([\d,.]+)\s*万元/)
  if(m&&bank()&&mode==='ask'&&h.status!=='未生效'&&h.kind!=='draft'&&/限额|额度|多少万|上限/.test(p.q)&&!/(材料|审批|终审|启用|流程)/.test(p.q))limits.push({h,n,one:m[1],day:m[2],city:h.title?.match(/^(.{2,6}?)分行/)?.[1]})
 }
 const folded=el('details');folded.append(el('summary','引用与适用条件'))
 let first=cited[0]
 if(limits.length){
  const compare=limits.length===2&&limits.some(v=>v.h.status==='已失效')
  limits.sort((a,b)=>compare?Number(a.h.status==='已失效')-Number(b.h.status==='已失效'):p.q.indexOf(a.city)-p.q.indexOf(b.city))
  head.firstChild.textContent=(compare?'新旧版本 · ':p.q.includes('工程款')?'工程款专户 · ':'')+'支付限额'
  first=[limits[0].h,limits[0].n]
  const wrap=el('div',undefined,'compare'),table=el('table'),tr=el('tr')
  for(const t of [compare?'版本':'适用范围','单笔限额','日累计限额','依据'])tr.append(el('th',t))
  table.append(tr)
  for(const {h,n,one,day,city} of limits){
   const row=el('tr'),label=compare?[h.version,h.status].join(' · '):city||h.title||h.name
   row.dataset.ref=n;row.onclick=()=>openHit(h,n)
   const ref=el('td');ref.append(btn((h.code||n)+' ↗',e=>{e.stopPropagation();openHit(h,n)},'link'))
   row.append(el('td',label),el('td',one+' 万元'),el('td',day+' 万元'),ref);table.append(row)
  }
  if(compare&&family(limits[0].h.title)&&family(limits[0].h.title)===family(limits[1].h.title)&&limits[0].h.status==='有效'){
   const row=el('tr');row.append(el('td','变化'))
   for(const k of ['one','day']){const d=Number(limits[0][k].replaceAll(',',''))-Number(limits[1][k].replaceAll(',',''));row.append(el('td',(d>0?'+':'')+d+' 万元'))}
   row.append(el('td',''));table.append(row)
  }
  wrap.append(table);head.after(wrap)
  for(const para of [...answer.children]){
   const chip=para.querySelector('.chip')
   if(chip&&limits.some(v=>v.h.code===chip.textContent)&&!/(除外|例外|除非|仅限|特殊|不适用)/.test(para.textContent))folded.append(para)
  }
 }
 for(const para of [...answer.children]){
  const node=para.lastChild
  if(node?.nodeType!==3)continue
  const pieces=node.textContent.split(/(?:^|[：；\n])\s*\d+[.、]\s*/)
  if(pieces.length>=3){
   const ol=el('ol');for(const part of pieces.slice(1))ol.append(el('li',part))
   node.textContent=pieces[0];para.append(ol)
  }
 }
 if(!answer.children.length)answer.hidden=true
 const notes=out.querySelector('.note')
 if(notes){
  for(const n of [...notes.children])if(!/冲突|例外|无法|不一致|不足|不确定|注意|除外|限制|不适用|不能|尚未|仅限|缺少/.test(n.textContent))folded.append(n)
  if(!notes.children.length)notes.remove()
 }
 const section=out.querySelector('.sectionTitle')
 if(section&&bank()&&mode==='ask'&&(limits.length||answer.querySelector('.chip'))){
  section.replaceChildren(el('span',new Set(cited.map(([h])=>h.doc)).size+' 份来源'+(r.asof?' · '+r.asof:''),'meta'))
  const prior=limits.find(v=>v.h.status==='有效'&&v.h.title&&docs.some(d=>d.kind==='expired'&&family(d.title)===family(v.h.title)))
  if(prior&&!limits.some(v=>v.h.status==='已失效')&&!p.at){
   const topic=family(prior.h.title).replace('分行','').replace('工程款专用账户','工程款专户')
   section.append(btn('对比'+(prior.city||'历史')+'旧版 →',()=>askExample(topic+'新旧版本的额度有何区别？'),'link'))
  }
  for(const node of out.querySelectorAll(':scope > .ref'))folded.append(node)
 }
 if(folded.children.length>1){
  const extra=Array.from(out.querySelectorAll(':scope > details'))
  for(const d of extra)folded.append(d)
  if(extra.length)folded.firstChild.textContent='引用、适用条件与其他版本'
  out.append(folded)
 }
 return first
}

switchTab('search');loadSpace('bank',true).catch(async e=>{toast(e.message);await loadSpace('personal')})
