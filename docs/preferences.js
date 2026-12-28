'use strict'
const Preferences=(()=>{
  const key='silvia.profile.v1'
  const sections=['世界','人工智能','银幕','漫画','联名','收藏','音乐','SM','电竞','Social Watch']
  const normalize=p=>({
    editionName:typeof p.editionName==='string'?p.editionName.slice(0,45):'Silvia Daily.',
    accent:/^#[0-9a-f]{6}$/i.test(p.accent)?p.accent:null,
    size:['compact','standard','comfort'].includes(p.size)?p.size:'standard',
    sections:Array.isArray(p.sections)?sections.filter(x=>p.sections.includes(x)):sections,
    dark:typeof p.dark==='boolean'?p.dark:matchMedia('(prefers-color-scheme:dark)').matches
  })
  let state=normalize({})
  try{state=normalize(JSON.parse(localStorage.getItem(key)||'null')||{dark:localStorage.dark==null?undefined:localStorage.dark==='true'})}catch{}
  function apply(){
    const root=document.documentElement
    root.dataset.dark=state.dark
    root.dataset.size=state.size
    if(state.accent&&!state.dark)root.style.setProperty('--green',state.accent)
    else root.style.removeProperty('--green')
    const title=document.querySelector('h1')
    title.textContent=state.editionName.replace(/\.$/,'')
    if(state.editionName.endsWith('.'))title.append(Object.assign(document.createElement('span'),{textContent:'.'}))
    document.getElementById('reading').value=state.size
  }
  function update(patch){
    state=normalize({...state,...patch})
    try{localStorage.setItem(key,JSON.stringify(state))}catch{}
    apply()
  }
  apply()
  return {update,sections:()=>state.sections.slice(),exportProfile:()=>JSON.stringify(state),
          importProfile:text=>update(normalize(JSON.parse(text)))}
})()
