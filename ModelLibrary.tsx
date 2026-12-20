import React, { useEffect, useState } from 'react'
import { Download, CheckCircle2, FolderOpen, Pause, Play } from 'lucide-react'
import './model-library.css'

const size = (n:number) => !n ? '0 B' : n < 1048576 ? Math.ceil(n/1024)+' KiB' :
 n < 1073741824 ? (n/1048576).toFixed(1)+' MiB' : (n/1073741824).toFixed(2)+' GiB'

export default function ModelLibrary({api,onFirst}:{api:(path:string,d?:any)=>Promise<any>,onFirst:()=>void}){
 const [catalog,setCatalog]=useState<any>(), [plan,setPlan]=useState<any>()
 const [pack,setPack]=useState('h3'), [drive,setDrive]=useState(''), [source,setSource]=useState('auto')
 const [job,setJob]=useState<any>({}), [agree,setAgree]=useState(false), [busy,setBusy]=useState(false)
 const [error,setError]=useState(''), [pending,setPending]=useState(false)
 const running=job.status==='running'
 useEffect(()=>{
  let live=true
  Promise.all([api('/api/models'),api('/api/models/status')]).then(([data,task])=>{
   if(!live)return
   setCatalog(data)
   if(task.status==='running'||task.status==='paused'){
    setPack(task.pack);setDrive(task.drive);setSource(task.source)
   }else setDrive(data.default)
   setJob(task.status==='done'?{}:task)
  }).catch(e=>setError(e.message))
  return ()=>{live=false}
 },[])
 useEffect(()=>{
  if(!running)return
  let live=true
  const poll=async()=>{
   try{
    const v=await api('/api/models/status')
    if(live){setJob(v);setError('');if(v.status!=='running')setPending(false)}
   }catch(e:any){if(live)setError(e.message)}
  }
  const handle=setInterval(poll,1200)
  return ()=>{live=false;clearInterval(handle)}
 },[running])
 useEffect(()=>{
  if(!drive)return
  let live=true
  setPlan(null);setAgree(false)
  api('/api/models/plan?pack='+pack+'&drive='+drive).then(p=>{if(live)setPlan(p)})
   .catch(e=>{if(live)setError(e.message)})
  return ()=>{live=false}
 },[pack,drive,running])
 async function action(){
  setBusy(true);setError('')
  try{
   if(running){await api('/api/models/pause',{});setPending(true)}
   else setJob(await api('/api/models/start',{pack,drive,source,agree}))
  }catch(e:any){setError(e.message)}finally{setBusy(false)}
 }
 const warn=!catalog?.configured?'先运行 Install-H3Studio.cmd，选择含 main.py 的 ComfyUI 文件夹。':
  plan?.items.some(i=>i.conflict)?'同名文件大小有误，请先检查下方路径。不会覆盖原文件。':
  plan&&!plan.enough?'空间不足。请换一个盘，下载完成后需保留 5 GiB。':''
 const done=job.pack===pack&&job.drive===drive&&job.status==='done'
 const pct=job.size?Math.round(100*job.current/job.size):0
 return <section className="ml">
  {error&&<div role="alert">{error}</div>}
  {!catalog?<p>正在读取本机磁盘…</p>:<>
   <p>选一个创作任务。已有模型会就地校验，只下载缺少的文件。</p>
   <fieldset disabled={busy||running}>
    <label>模型组<select value={pack} onChange={e=>setPack(e.target.value)}>
     {Object.entries(catalog.packs).map(([k,v]:[string,any])=><option key={k} value={k}>{v.title}</option>)}
    </select></label>
    <label>新模型保存位置<select value={drive} onChange={e=>setDrive(e.target.value)}>
     {catalog.drives.map(d=><option key={d.key} value={d.key}>{d.key===catalog.default?'推荐 · ':''}{d.key==='comfy'?'ComfyUI 默认目录':d.key+' 盘'} · 剩余 {size(d.free)}</option>)}
    </select></label>
    <small><FolderOpen size={14}/> {catalog.drives.find(d=>d.key===drive)?.path}</small>
    <label>下载来源<select value={source} onChange={e=>setSource(e.target.value)}>
      <option value="auto">自动 · Hugging Face，失败后尝试 HF Mirror</option>
      <option value="hf">仅 Hugging Face</option><option value="mirror">仅 hf-mirror.com</option>
    </select></label>
   </fieldset>
   {plan&&<>
    <div className="ml-summary">
      <div>总大小<strong>{size(plan.total)}</strong></div>
      <div>已有文件<strong>{plan.items.filter(i=>i.existing).length} / {plan.items.length}</strong></div>
      <div>需下载<strong>{size(plan.need)}</strong></div>
    </div>
    <details><summary>查看文件、保存位置和许可</summary>
     {plan.items.map(i=><div className="ml-file" key={i.key}>
      <b>{i.conflict?'大小异常':i.existing?'已找到':i.partial?'待续传':'待下载'} · {size(i.size)}</b>
      <small>{i.path}</small><a href={'https://huggingface.co/'+i.repo} target="_blank" rel="noreferrer">{i.repo} ↗</a>
     </div>)}
     {plan.needsSplit&&<a href={'https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE'} target='_blank' rel='noreferrer'>MiniMax H3 模型许可 ↗</a>}
    </details>
    {plan.needsSplit&&!plan.split&&<p>校验完成后，将在 ComfyUI 的 custom_nodes 中安装随包的 H3Split 节点。</p>}
    {pack==='edit'&&<p>还需自行安装 ComfyUI-GGUF 节点。</p>}
    {warn&&<div role="alert">{warn}</div>}
    {!running&&!warn&&!(done&&pack==='h3')&&<label className="ml-check"><input type="checkbox" checked={agree} onChange={e=>setAgree(e.target.checked)}/>我已核对模型许可和保存位置，同意下载并配置。</label>}
   </>}
   {running?<div className="ml-progress" role="status">
    <b>{job.phase} {job.index&&job.index+' / '+job.count}</b>
    <small>{job.file}</small><progress max="100" value={pct}/>
    <small>{size(job.current)} / {size(job.size)} · {pct}%</small>
    <button disabled={pending||busy} onClick={action}><Pause/>{pending?'正在暂停…':'暂停并保留进度'}</button>
   </div>:<>
    {job.pack===pack&&job.drive===drive&&job.message&&<p role="status" className={done?'ml-done':''}>{done&&<CheckCircle2 size={16}/>} {job.message}</p>}
    {done&&pack==='h3'?<button className="cta" onClick={onFirst}><Play/>重新检查并试拍首镜</button>:
     <button className="cta" disabled={!plan||!agree||busy||!!warn} onClick={action}><Download/>{plan?.need?'一键下载并校验':'校验并配置已有模型'}</button>}
   </>}
   <p>可关闭此面板，保持本机服务运行。中断后选择原来的盘和模型组即可继续。Studio 启动的引擎会自动读取跨盘模型。</p>
  </>}
 </section>
}
