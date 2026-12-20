const {chromium}=require('playwright'),assert=require('assert');
(async()=>{
let b=await chromium.launch({executablePath:process.env.BROWSER_BIN||undefined,headless:true});try{
let p=await b.newPage({viewport:{width:1340,height:855}});p.setDefaultTimeout(5000)
let errors=[];p.on('pageerror',e=>{console.log(e);errors.push(e)})
await p.goto('http://127.0.0.1:8766/');let has=async(s,t)=>await p.waitForFunction(([s,t])=>document.querySelector(s)?.textContent.includes(t),[s,t])
await has('#paperText mark','300万元');await p.screenshot({path:'docs/images/search.png'})
await p.click('.compare tr:nth-child(3)');await has('#paperText mark','250万元')
await p.click('.sectionTitle .link');await has('.compare','+100 万元')
await p.screenshot({path:'docs/images/version.png'})
await p.click('nav [data-tab=records]');await p.click('.record .plain');await p.selectOption('#saved',{index:1});await p.click('.record .link');await has('.compare','200 万元')
await p.fill('#q','2025年1月15日成都工程款专户要交什么材料？');await p.click('#go');await has('ol','营业执照')
await p.click('[data-tab=library]');await p.fill('#filter','A02');await has('#docRows','成都')
await p.click('#dev');await has('#numbers','首条命中');await p.screenshot({path:'docs/images/evaluation.png'})
await p.click('nav [data-tab=search]');await p.click('#clear');await p.click('#advanced');await p.click('[data-mode=literal]');await p.fill('#q','工程款');await p.click('#go');await has('#out','匹配')
await p.setViewportSize({width:390,height:844});await p.reload();await has('.compare','300 万元');await p.screenshot({path:'docs/images/mobile.png'});await p.click('.compare .link');await p.waitForSelector('#reader',{state:'visible'});await p.click('#closeReader');assert(!errors.length);console.log('PASS')
}finally{await b.close()}})()
