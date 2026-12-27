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
  document.documentElement.dataset.dark=localStorage.dark??matchMedia('(prefers-color-scheme:dark)').matches
}catch{}
$('theme').onclick=()=>{
  document.documentElement.dataset.dark=!dark()
  try{localStorage.dark=dark()}catch{}
}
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
function render(){
  const rows=book?saved:issue?.items||[]
  const list=rows.filter(a=>category==='全部'||category===a.category)
  $('date').textContent=issue?label(issue.id):'北京时间'
  $('issues').value=db.issues.indexOf(issue)
  press($('archive'),!$('history').hidden);press($('saved'),book)
  for(const id of ['am','pm'])press($(id),!book&&!!issue?.id.endsWith(id))
  const nav=document.querySelector('nav')
  nav.replaceChildren()
  for(const c of ['全部','世界','人工智能','银幕','漫画','联名','收藏','音乐','电竞']){
    const b=node(nav,'button',c==='收藏'?'模玩':c)
    press(b,c===category)
    b.onclick=()=>{category=c;render()}
  }
  const stale=db.checked&&Date.now()-Date.parse(db.checked)>13*3600000
  $('status').textContent=[missing,offline||!navigator.onLine?'离线或网络异常 · 使用缓存':'',
    stale?'更新可能延迟':'',db.checked?'采集于 '+db.checked.slice(0,16).replace('T',' ')+' 北京时间':'未能取报，请联网刷新',
    db.failed?.length?db.failed.length+'/'+db.total+' 路采集失败（'+db.failed.join('、')+'）':'',
    db.backups?.length?'备用 Bing 订阅已启用（'+db.backups.join('、')+'）':'',
    db.empty?'本期暂无更新，保留上期':''].filter(Boolean).join('　·　')
  $('heading').textContent=book?'我的收藏':category==='全部'?'本期要闻':category==='收藏'?'模玩':category
  $('count').textContent=list.length+' 篇'
  const box=$('stories');box.replaceChildren()
  list.forEach((a,i)=>{
    const item=node(box,'article')
    const meta=node(item,'div');meta.className='meta'
    node(meta,'span',String(i+1).padStart(2,'0')+'　/　'+(a.category==='收藏'?'模玩':a.category))
    const b=node(meta,'button')
    const has=saved.some(x=>x.url===a.url)
    press(b,has);b.setAttribute('aria-label',(has?'取消收藏':'收藏')+a.title)
    b.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><path stroke="currentColor" stroke-width="1.6" fill="'+(has?'currentColor':'none')+'" d="M5 2h14v20l-7-5-7 5z"/></svg>'
    b.onclick=()=>{
      const next=has?saved.filter(x=>x.url!==a.url):[a,...saved]
      try{localStorage.saved=JSON.stringify(next);saved=next;render()}catch{alert('本机存储不可用，收藏未更改')}
    }
    link(node(item,'h3'),a,a.title)
    if(a.summary)node(item,'p',a.summary)
    const by=node(item,'div');by.className='by'
    node(by,'span',a.date.slice(0,10)+'　')
    link(by,a,a.source+(a.via?' · 经 Google 新闻':'')+' ↗')
  })
  $('end').textContent=list.length?'—　'+(book?'收藏已读完':'本期读毕')+'，谢谢阅读。　—':book?'这里暂无收藏。':'本栏目暂无报道。'
}
async function load(){
  try{
    const r=await fetch('news.json',{cache:'no-store'})
    if(!r.ok)throw Error()
    const data=await r.json()
    offline=r.headers.has('X-Offline')
    const old=issue===db.issues[0]?null:issue?.id
    db=data
    issue=db.issues.find(i=>i.id===old)||db.issues[0]
    $('issues').replaceChildren()
    db.issues.forEach((i,k)=>{node($('issues'),'option',label(i.id)).value=k})
  }catch{offline=true}
  render()
}
if('serviceWorker'in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>{})
load()
addEventListener('online',load)
addEventListener('offline',render)
document.addEventListener('visibilitychange',()=>{if(!document.hidden)load()})
