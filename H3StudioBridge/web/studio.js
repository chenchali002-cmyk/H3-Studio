import {app} from '../../scripts/app.js'
import {api} from '../../scripts/api.js'
app.registerExtension({name:'H3Studio.local',async setup(){
 let busy=false,seen=''
 setInterval(async()=>{
  if(busy||document.hidden)return
  busy=true
  try{
   const res=await api.fetchApi('/h3studio/pull',{cache:'no-store'})
   if(!res.ok)return
   const msg=await res.json()
   if(!msg.id||seen===msg.id)return
   seen=msg.id
   let state='已同步到 ComfyUI'
   const old=app.graph.serialize()
   try{
    if(typeof app.loadApiJson!=='function')throw Error('当前 ComfyUI 前端没有 loadApiJson')
    sessionStorage.setItem('h3studio.prev',JSON.stringify(old))
    await app.loadApiJson(msg.graph,'H3 Studio')
    const restore=document.createElement('button')
    restore.innerText='H3 Studio · 恢复上一画布'
    restore.style='position:fixed;bottom:16px;right:18px;padding:10px;z-index:1200;color:white;background:#40302a;border-radius:10px;cursor:pointer'
    restore.onclick=async()=>{await app.loadGraphData(old);restore.remove()}
    document.body.appendChild(restore)
   }catch(e){state='同步失败：'+e.message;await app.loadGraphData(old)}
   await api.fetchApi('/h3studio/ack',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:msg.id,state})})
  }catch(e){console.warn('H3 Studio',e)}finally{busy=false}
 },2500)
}})
