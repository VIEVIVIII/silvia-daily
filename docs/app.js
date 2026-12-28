'use strict'
const $=id=>document.getElementById(id)
function node(parent,tag,text){
  const n=document.createElement(tag)
  if(text)n.textContent=text
  parent.append(n)
  return n
}
const press=(b,on)=>b.setAttribute('aria-pressed',String(on))
const dark=()=>document.documentElement.dataset.dark==='true'
let saved=[],db={issues:[]},issue,category='全部',book=false,offline=false,missing=''
try{
  saved=JSON.parse(localStorage.saved||'[]')
 }catch{}
$('theme').onclick=()=>Preferences.update({dark:!dark()})
$('reading').onchange=e=>Preferences.update({size:e.target.value})
const same=(a,b)=>a.event&&b.event?a.event===b.event:a.url===b.url
function label(id){return id.slice(0,10)+' · '+(id.endsWith('am')?'早报':'晚报')}
function choose(i){
  issue=i;book=false;missing='';category='全部'
  $('history').hidden=true
  render()
}
$('archive').onclick=()=>{
  $('history').hidden=!$('history').hidden
  press($('archive'),!$('history').hidden)
}
$('issues').onchange=e=>choose(db.issues[e.target.value])
$('saved').onclick=()=>{book=!book;category='全部';missing='';$('history').hidden=true;render()}
for(const id of ['am','pm'])$(id).onclick=()=>{
  const latest=db.issues.find(i=>i.id.endsWith(id))
  if(latest)choose(latest)
  else{missing=(id==='am'?'早报':'晚报')+'暂无已出版期次';render()}
}
function link(parent,a,text){
  const n=node(parent,'a',text)
  n.href=a.url;n.target='_blank';n.rel='noopener noreferrer'
}
const sectionName=c=>c==='SM'?'K-POP':c==='收藏'?'模玩':c
function render(){
  const rows=book?saved:(issue?.items||[]).filter(a=>Preferences.sections().includes(a.category))
  const list=rows.filter(a=>category==='全部'||category===a.category||a.tags?.includes(category))
  $('date').textContent=issue?label(issue.id)+(issue.version?'':' · 旧版'):'北京时间'
  $('issues').value=db.issues.indexOf(issue)
  press($('archive'),!$('history').hidden);press($('saved'),book)
  for(const id of ['am','pm'])press($(id),!book&&!!issue?.id.endsWith(id))
  const nav=document.querySelector('nav')
  nav.replaceChildren()
  for(const c of ['全部',...Preferences.sections()]){
    const b=node(nav,'button',sectionName(c))
    press(b,c===category)
    b.onclick=()=>{category=c;render()}
  }
  const stale=db.checked&&Date.now()-Date.parse(db.checked)>13*3600000
  $('status').textContent=[missing,offline||!navigator.onLine?'离线或网络异常 · 使用缓存':'',
    stale?'更新可能延迟':'',db.checked?'最近采集 '+db.checked.slice(0,16).replace('T',' ')+' 北京时间':'未能取报，请联网刷新',
    db.failed?.length?db.failed.length+'/'+db.total+' 路未能核查，详见记录':'',
    !book&&issue?.log?issue.mode+' · '+(issue.status==='已出版 · 有新增'?'已出版':issue.status)+' · 新增 '+issue.log.fresh+' 篇 · 七日补充 '+issue.log.supplement+' 篇':'',
    !book&&issue?.start?'本期窗口 '+issue.start.slice(5,16).replace('T',' ')+' 至 '+issue.cutoff.slice(5,16).replace('T',' '):''].filter(Boolean).join('　·　')
  $('heading').textContent=book?'我的收藏':category==='全部'?'本期要闻':sectionName(category)
  $('count').textContent=list.length+' 篇'
  const accounts=$('accounts')
  accounts.replaceChildren()
  const social=!book&&category==='Social Watch'
  const checks=issue?.checks||[]
  if(!book&&category==='音乐'&&issue?.concerts){
    const calendar=issue.concerts
    const today=new Date(Date.now()+8*3600000).toISOString().slice(0,10)
    const plans=calendar.items.filter(x=>x.day>today)
    if(plans.length)$('count').textContent=plans.length+' 场'+(list.length?' · '+list.length+' 篇':'')
    node(accounts,'strong','外籍艺人 · 中国大陆演出')
    node(accounts,'div','Live Nation 中国 · '+calendar.at.slice(0,10)+' 核查 · 仅列明日起场次，以主办方最新公告为准')
    for(const x of plans){
      const line=node(accounts,'div')
      link(line,x,[x.day,x.artist,x.city,x.venue].join(' · ')+' ↗')
    }
    if(calendar.note)node(accounts,'p','未能完整核查 · '+calendar.note)
    else if(!plans.length)node(accounts,'p','本期未收录后续场次。')
  }
  if(social){
    node(accounts,'p','博主个人动态 · 仅核查公开原帖')
    for(const account of checks){
      const line=node(accounts,'div')
      link(line,account,account.name+' ↗')
      node(line,'span','　'+(account.error||('已核查可见部分 · 匹配 '+account.count+' 条')))
      if(account.note)node(line,'div',account.note)
    }
    if(!checks.length)node(accounts,'p','此期没有账号核查记录。')
  }
  if(!book&&!social&&issue?.coverage?.[category]){
    node(accounts,'p','本栏目有 '+issue.coverage[category]+' 路信源未能核查，详见出版日志。')
  }
  const box=$('stories');box.replaceChildren()
  list.forEach((a,i)=>{
    if(!book&&a.section==='supplement'&&list[i-1]?.section!=='supplement'){
      const divider=node(box,'h3','七日补充 · 非本期新增')
      divider.className='supplement'
    }
    const item=node(box,'article')
    item.dataset.section=a.section||'archive'
    const meta=node(item,'div');meta.className='meta'
    node(meta,'span',String(i+1).padStart(2,'0')+'　/　'+sectionName(a.category))
    node(meta,'span',(a.snapshot?'赛事快照 · ':a.section==='supplement'?'七日补充 · ':a.section==='new'?'本期新增 · ':'')+(a.status?a.status+' · '+a.method:'V1.0 存档'))
    const b=node(meta,'button')
    const has=saved.some(x=>same(x,a))
    press(b,has);b.setAttribute('aria-label',(has?'取消收藏':'收藏')+a.title)
    b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path stroke="currentColor" stroke-width="1.6" fill="'+(has?'currentColor':'none')+'" d="M5 2h14v20l-7-5-7 5z"/></svg>'
    b.onclick=()=>{
      const next=has?saved.filter(x=>!same(x,a)):[a,...saved]
      try{localStorage.saved=JSON.stringify(next);saved=next;render()}catch{alert('本机存储不可用，收藏未更改')}
    }
    link(node(item,'h3'),a,a.title)
    if(a.score){
      const line=node(item,'div')
      line.className='score'
      node(line,'span',a.score.teams[0])
      node(line,'b',a.score.wins.join(' : '))
      node(line,'span',a.score.teams[1])
      node(line,'small',a.score.round+' · '+a.date)
    }
    if(a.table){
      const table=node(item,'ol')
      table.className='standings'
      a.table.forEach(row=>node(table,'li',row))
    }
    if(a.summary)node(item,'p',a.summary)
    if(a.sources){
      const facts=Object.entries(a.facts||{})
      if(facts.length){
        const dl=node(item,'dl')
        facts.forEach(([k,v])=>{node(dl,'dt',k);node(dl,'dd',v)})
      }
      const box=node(item,'div');box.className='by'
      node(box,'div',(a.snapshot?'赛事快照 '+a.date:a.league&&a.method==='赛事数据'?'比赛日 '+a.date:a.published?'原发 '+a.published.slice(0,16).replace('T',' '):'最早来源 '+a.date)+'　·　采集 '+a.collected.slice(0,16).replace('T',' ')+' 北京时间')
      a.sources.forEach(s=>{
        const line=node(box,'div')
        link(line,s,s.name+' ↗')
        node(line,'span','　'+s.status+' · '+s.date)
        if(s.image)link(line,{url:s.image},'　原视频封面 ↗')
      })
      return
    }
    const by=node(item,'div');by.className='by'
    node(by,'span',a.date.slice(0,10)+'　')
    link(by,a,a.source+(a.via?' · 经 Google 新闻':'')+' ↗')
  })
  $('end').textContent=list.length?'—　'+(book?'收藏已读完':'本期读毕')+'，谢谢阅读。　—':book?'这里暂无收藏。':issue&&!rows.length?(issue.status?.includes('部分未核查')?'本期已出版，已核查来源没有可刊登的新稿。':issue.status?.includes('采集不可用')?'本期已出版，采集未成功，无法判断是否有新增。':issue.status?.includes('未运行')?'本期已补建，原定采集未运行。':'本期已出版，没有符合收录条件的新消息。'):'本栏目暂无报道。'
  if(!book&&!list.length&&category==='音乐'&&issue?.concerts)$('end').textContent='本期暂无其他音乐报道。'
  if(!list.length&&social)$('end').textContent=!checks.length||checks.some(x=>x.error)?'核查不完整，无法确认是否有新博文。':'已核查的公开内容中没有新增匹配项。'
  if(!list.length&&!book&&!social&&issue?.coverage?.[category])$('end').textContent='当前没有可刊登的稿件，部分信源未能核查。'
}
async function load(){
  try{
    const r=await fetch('news.json',{cache:'no-store'})
    if(!r.ok)throw Error()
    const data=await r.json()
    offline=r.headers.has('X-Offline')
    const old=issue===db.issues[0]?null:issue
    db=data
    missing=''
    issue=db.issues.find(i=>i.id===old?.id&&i.version===old?.version)||db.issues[0]
    $('issues').replaceChildren()
    db.issues.forEach((i,k)=>{node($('issues'),'option',label(i.id)+(i.version?'':' · V1.0 存档')).value=k})
  }catch{offline=true}
  render()
  if($('audit').open)showAudit()
}
async function showAudit(){
  const box=$('logs')
  box.textContent='读取信源记录…'
  try{
    const r=await fetch('sources.json',{cache:'no-store'})
    const audit=await r.json()
    box.replaceChildren()
    node(box,'h4','出版日志')
    for(const h of audit.history.filter(x=>x.slot)){
      const line=node(box,'div')
      node(line,'strong',label(h.slot)+'　'+h.status+'　'+h.at.slice(11,16))
      node(line,'br')
      const detail=h.raw==null?'旧版未记录原始总数，关键词与编辑合计排除 '+h.combinedRejected:'读取 '+h.raw+' · 无效 '+h.invalid+' · 关键词排除 '+h.keywordRejected+' · 编辑排除 '+h.ruleRejected+' · 编辑错误 '+h.editErrors
      node(line,'span',detail+' · 解析 '+h.parsed+' · 日期排除 '+(h.dateRejected??(h.expired+h.future))+' · 七日内 '+h.recent+' · 有效稿 '+h.valid+' · 已刊重复 '+h.duplicates+' · 同期合并 '+(h.merged||0)+' · 限额排除 '+(h.limited||0)+' · 最终刊登 '+h.printed)
      if(h.detail){
        const more=node(line,'details')
        node(more,'summary','查看旧版各源明细（解析 / 七日内 / 入选）')
        for(const f of h.detail)node(more,'div',f.name+'　'+(f.error||[f.parsed,f.recent,f.accepted].join(' / ')))
      }
    }
    node(box,'p','记录时间 '+audit.checked.slice(0,16).replace('T',' ')+' 北京时间。成功解析不代表有新稿。数字依次为读取、解析、七日内、合并前入选。')
    for(const tier of ['official','media','personal']){
      const feeds=audit.feeds.filter(f=>f.tier===tier)
      node(box,'h4',(tier==='official'?'官方发布渠道':tier==='personal'?'博主订阅':'补充媒体')+' · '+feeds.filter(f=>!f.error).length+' / '+feeds.length)
      for(const f of feeds){
        const line=node(box,'div')
        link(line,f,f.name+' ↗')
        if(f.parser==='concerts'&&!f.error){
          node(line,'span','　核查 '+f.parsed+' / '+f.rawCount+' · 收录 '+f.plans.length+' 场 · 艺人待核 '+f.pending.length+' 位 '+(f.warning||''))
          continue
        }
        node(line,'span','　'+(f.error||[f.rawCount??'—',f.parsed,f.recent,f.accepted].join(' / ')+(f.recent?'':' · 七日无有效条目'))+(f.retry?' · 首次 503，已重试':'')+(f.warning?' '+f.warning:''))
      }
    }
    node(box,'h4','覆盖范围与备用来源')
    for(const [k,v] of Object.entries(audit.alternatives)){
      node(box,'strong',k);node(box,'p',v)
    }
    node(box,'h4','最近采集记录')
    for(const h of audit.history){
      const failures=Object.entries(h.failures).map(([k,v])=>k+' '+v)
      node(box,'p',h.at.slice(0,16).replace('T',' ')+'　'+(failures.join('、')||'无请求或解析错误'))
    }
  }catch{box.textContent='暂时无法读取信源记录，请联网重试。'}
}
$('audit').ontoggle=()=>{if($('audit').open)showAudit()}
if('serviceWorker'in navigator){
  const hadController=!!navigator.serviceWorker.controller
  let reloading=false
  navigator.serviceWorker.addEventListener('controllerchange',()=>{
    if(hadController&&!reloading){reloading=true;location.reload()}
  })
  navigator.serviceWorker.register('./sw.js',{updateViaCache:'none'}).then(reg=>{
    document.addEventListener('visibilitychange',()=>{if(!document.hidden&&navigator.onLine)reg.update().catch(()=>{})})
  }).catch(()=>{})
}
load()
addEventListener('online',load)
addEventListener('offline',render)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()})

