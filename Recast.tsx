import React,{useEffect as E,useState as S,useRef as R} from 'react'
import {ArrowLeft,ArrowRight,Check,CircleHelp,Clapperboard,Clock3,Copy,Download,Film,History,ImagePlus,Layers,LoaderCircle,Minus,MousePointer2,Plus,RotateCcw,Scissors,SlidersHorizontal,Sparkles,Undo2,Upload,Video,WifiOff,X} from 'lucide-react'
import './recast.css'

type Point={x:number,y:number,include:boolean}
type Meta={width:number,height:number,duration:number,audio:boolean,codec:string}
type Form={video:string,reference:string,points:Point[],refpoints:Point[],offset:number,duration:number,quality:string,rights:boolean}
type Task={id:string,kind:'track'|'render'|'export',spec:any,result:any,created:number,modified:number,state:string,info:string}
type Options={isolated:boolean,prompt:string,seed:number,protect:boolean,fast:boolean,audio:boolean}
type Props={source:string,api:(url:string)=>Promise<any>,upload:(f:File)=>Promise<string>,onClose:()=>void,onUse:(file:string,duration:number)=>void,shot?:string,canReplace?:boolean,work:boolean}
const API='/api/recast'
const example='H3Studio_AmberStage.mp4',portrait='CafeRefA_00001_.png'
const duoExample='H3Studio_TwoActors.mp4'
const pairPrompt="Waist-up view of a smiling adult barista with a short auburn bob, a yellow hair clip, navy rolled-up sleeves and a vivid yellow apron, standing behind the wood counter. She raises one hand on the left, waves at the camera and gently lowers it. Her other arm remains down at her side. Keep the background, dark teal cup at bottom right, green tiles, wood shelves, amber pendant light, stable camera. Hand-drawn cel animation with clean outlines. One person."
const prompt0='Replace the selected actor with the same adult character as the reference. Preserve the exact face, hairstyle, clothing and colors of the new character. Follow the original movement, gesture and timing. Keep all other people, the set, lighting and framing consistent. Stable identity, natural proportions and well formed hands.'
const cafePrompt='Waist-up shot in a sunlit coffee shop. A smiling adult female barista with short auburn bob hair, a yellow hair clip, a navy shirt and a vivid mustard yellow apron stands behind a wooden counter. She raises one hand, waves to the camera and lowers it. The other arm rests on the counter. A dark teal coffee mug at the bottom left, a potted plant on the bottom right. Teal tiled wall, wood shelves and coffee tins, copper pendant lights. Locked tripod camera, traditional hand-drawn cel anime, stable outlines, warm morning colors.'
const desc={track:'跟踪人物',render:'替换主角',export:'整片导出'}
const media=(f:string)=>'/media/'+f.split('/').map(encodeURIComponent).join('/')
const full=(t:Task)=>t?.state==='完成'
const waiting=(t:Task)=>['运行中','排队中'].includes(t?.state)
const fmt=(n:number)=>Number(n).toFixed(2)+'s'
const time=(v:number)=>new Date(v*1000).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'})
const read=(key:string,base:any)=>{try{return JSON.parse(localStorage.getItem('h3.cast.'+key)||'null')??base}catch{return base}}
const save=(key:string,x:any)=>localStorage.setItem('h3.cast.'+key,JSON.stringify(x))
const empty=(video=''):Form=>({video,reference:'',offset:0,duration:3,quality:'normal',points:[],refpoints:[],rights:false})
const prefs=():Options=>({isolated:true,prompt:'',seed:73429,protect:true,fast:true,audio:true})
const point=(x:number,y:number)=>({x,y,include:true})
function valid(s:string,ref:boolean){return (ref?/\.(jpg|jpeg|png|webp)$/i:/\.(mp4|webm|mov)$/i).test(s)}
async function call(url:string,payload?:any){
 const res=await fetch(API+url,{cache:'no-store',signal:AbortSignal.timeout(35000),...(payload?{method:'POST',body:JSON.stringify(payload),headers:{'Content-Type':'application/json'}}:{})})
 const data=await res.json()
 if(!res.ok)throw Error(data.error||data.detail||'请检查素材后重试')
 return data
}
function Pick({src,title,icon,items,include,change,onFile,assets,refPic=false,locked}:any){
 const upload=R<HTMLInputElement>(null)
 const [bad,badSrc]=S(false),[ready,setReady]=S(''),[drag,setDrag]=S(false)
 E(()=>{badSrc(false)},[src])
 const choose=(f:File)=>{if(f&&!locked)onFile(f)}
 return <div className="rc-pick"><div className="rc-line rc-pickhead">{icon}<strong>{title}</strong><span className="rc-fill"/>
 <select aria-label={title+'素材库'} value="" disabled={locked} onChange={e=>{if(e.target.value)onFile(e.target.value)}}>
 <option value="">从素材库选</option>{assets.filter((v:string)=>valid(v,refPic)).map((v:string)=><option key={v} value={v}>{v}</option>)}</select>
 {src&&<button disabled={locked} onClick={()=>upload.current?.click()}><Upload/>更换</button>}
 <input ref={upload} aria-label={title+'上传'} type="file" hidden accept={refPic?'.png,.webp,.jpg,.jpeg':'.mp4,.mov,.webm'} onChange={ev=>{choose(ev.target.files?.[0]);ev.target.value=''}}/></div>
 <div className={'rc-stage'+(drag?' drag':'')} onDragOver={e=>{e.preventDefault();setDrag(true)}} onDragLeave={()=>setDrag(false)} onDrop={e=>{e.preventDefault();setDrag(false);choose(e.dataTransfer.files[0])}}>
 {src&&!bad?<div className={'rc-still'+(include?' adding':' subtracting')} onClick={ev=>{
    if(locked||ready!==src||items.length>=24)return
    let b=ev.currentTarget.getBoundingClientRect()
    const x=(ev.clientX-b.left)/b.width,y=(ev.clientY-b.top)/b.height
    if(x>=0&&y>=0&&x<=1&&y<=1)change([...items,{x,y,include}])
  }}>
    <img key={src} src={src} alt={title} draggable={false} onLoad={()=>setReady(src)} onError={()=>badSrc(true)}/>
    {ready===src&&items.map((v:Point,i:number)=><span className={'rc-pin'+(v.include?'':' out')} key={i} style={{left:v.x*100+'%',top:v.y*100+'%'}}>{v.include?'+':'−'}</span>)}
 </div>:<button className="rc-empty" onClick={()=>upload.current?.click()} disabled={locked}>{refPic?<ImagePlus/>:<Upload/>}
 <b>{bad?'无法读取，点击重选':refPic?'上传新角色图':'导入原视频'}</b><span>{refPic?'清晰单人，脸、衣服和四肢尽量完整':'连续镜头、主角清晰，支持拖入文件'}</span><small>{refPic?'JPG · PNG · WEBP':'MP4 · MOV · WEBM　≤ 512 MB'}</small></button>}</div>
 <div className="rc-line rc-foot"><span>{items.length?items.filter((v:Point)=>v.include).length+' 个选中点 · '+items.filter((v:Point)=>!v.include).length+' 个排除点':refPic?'点击新角色的脸和躯干':'点击要替换的人，先点躯干'}</span><span className="rc-fill"/><button title={'撤回'+title+'选点'} disabled={locked||!items.length} onClick={()=>change(items.slice(0,-1))}><Undo2/>撤回</button><button disabled={locked||!items.length} onClick={()=>change([])}>清空</button></div>
 </div>
}
function Clip({url,autoplay=false}:{url:string,autoplay?:boolean}){
 return <video key={url} controls playsInline muted={autoplay} autoPlay={autoplay} loop preload="auto" src={media(url)}/>
}
function DownloadFile({file,children}:{file:string,children:any}){return <a className="rc-dl" href={media(file)} download><Download/>{children}</a>}
function CheckRow({checked,onChange,children,disabled=false}:any){return <label className="rc-check"><input type="checkbox" disabled={disabled} checked={!!checked} onChange={e=>onChange(e.target.checked)}/>{children}</label>}
function NumberField({title,v,set,min=0,max=100000,step=.01}:any){
 const [s,put]=S(String(v))
 E(()=>put(String(v)),[v])
 return <label>{title}<input type="number" min={min} max={max} step={step} value={s} onChange={e=>{const val=e.target.value;put(val);if(val!==''&&+val>=min&&+val<=max)set(+val)}} onBlur={()=>{let x=Math.max(min,Math.min(max,Number(s)||0));set(x);put(String(x))}}/></label>
}
export default function Recast({source,api,upload,onClose,onUse,shot,canReplace,work}:Props){
 const initial=source?'':read('active','')
 const [form,F]=S<Form>(()=>source?empty(source):{...empty(),...read('form',{}),rights:false})
 const [options,O]=S<Options>(()=>source?prefs():{...prefs(),...read('options',{})})
 const [assets,A]=S<string[]>([]),[online,H]=S<any>(null)
 const [meta,M]=S<Meta>(),[list,L]=S<Task[]>([]),[active,T]=S<string>(initial),[choice,C]=S(true),[url,Z]=S('')
 const [busy,B]=S(''),[error,N]=S(''),[modal,U]=S(''),[accept,G]=S(false),[view,V]=S('compare'),[marked,K]=S<string[]>([]),[wholeSound,AS]=S(true)
 const [trackID,TI]=S(''),[returned,back]=S(false)
 const patch=(v:Partial<Form>)=>F(f=>({...f,...v})),option=(v:Partial<Options>)=>O(o=>({...o,...v}))
 const find=(id:string)=>list.find(i=>i.id===id)
 const current=find(active),linked=find(trackID||(current?.kind==='track'?current.id:current?.kind==='export'?find(current.spec.clips[0])?.spec.track:current?.spec.track))
 const done=current&&full(current)&&current.kind!=='track'
 const step=done?3:full(linked)||waiting(current)&&current.kind==='render'?2:1
 const locked=!!busy||waiting(current)
 const free=online?.engine&&!work&&!locked
 const available=assets.includes(example)&&assets.includes(portrait)
 const clipName=(task:Task)=>{
   if(!task)return ''
   const f=task.spec.video||find(task.spec.track)?.spec.video||''
   return f===example?'咖啡馆 · 单人':f===duoExample?'咖啡馆 · 双人':f?f.slice(0,14)+(f.length>14?'…':''):''
 }
 const demos=[example,duoExample].map(src=>list.find(t=>t.kind==='render'&&full(t)&&find(t.spec.track)?.spec.video===src&&find(t.spec.track)?.spec.reference===portrait&&t.result.compare&&(src!==duoExample||t.result.matte))).filter(Boolean)
 const usable=list.filter(t=>t.kind==='render'&&full(t)&&find(t.spec.track)?.spec.video===form.video)
 const refresh=()=>api('/api/assets').then(v=>A(v.filter((s:string)=>!/^RC_/i.test(s)||/_(out|full)\.mp4$/i.test(s)))).catch(()=>{})
 async function latest(){
   try{
    const [h,t]=await Promise.all([call('/health'),call('/tasks')]);H(h);L(t)
    return t
   }catch{H(false)}
 }
 E(()=>{refresh();latest();const h=setInterval(latest,3200);return()=>clearInterval(h)},[])
 E(()=>{save('form',{...form,rights:false})},[form])
 E(()=>{save('options',options)},[options])
 E(()=>{save('active',active)},[active])
 E(()=>{if(current?.state==='完成'){
   refresh()
   if(current.kind==='render'){
      K(old=>old.length?old:[current.id])
      AS(current.spec.audio)
   }else if(current.kind==='export'){K(current.spec.clips);AS(current.spec.audio);V('file')}
 }},[current?.id,current?.state])
 E(()=>{let stale=false;M(undefined);Z('')
  if(form.video&&online!==false)call('/metadata?file='+encodeURIComponent(form.video)).then((m:Meta)=>{
    if(stale)return
    if(m.duration<.45){N('原片短于 0.45 秒，请选择更长的视频。');return}
    M(m)
    const off=Math.min(form.offset,Math.max(0,m.duration-.45))
    if(off!==form.offset||form.duration>m.duration-off)patch({offset:off,duration:Math.min(form.duration,m.duration-off)})
  }).catch(e=>{if(!stale)N('原片读取失败，'+e.message)})
  return()=>{stale=true}
 },[form.video,online?.service])
 E(()=>{if(!meta||!form.video)return;Z('')
   const h=setTimeout(()=>Z(API+'/still?file='+encodeURIComponent(form.video)+'&offset='+form.offset),180)
   return()=>clearTimeout(h)
 },[meta,form.offset,form.video])
 E(()=>{
   const follow=()=>{U('');N('')}
   window.addEventListener('hashchange',follow)
   window.addEventListener('popstate',follow)
   return()=>{window.removeEventListener('hashchange',follow);window.removeEventListener('popstate',follow)}
 },[])
 E(()=>{function esc(e:KeyboardEvent){if(e.key==='Escape')U('')}window.addEventListener('keydown',esc);return()=>window.removeEventListener('keydown',esc)},[])
 async function run(label:string,fn:()=>Promise<any>){if(busy)return;B(label);N('');try{await fn()}catch(e:any){N(e.message)}finally{B('')}}
 function reset(next:Form=empty(),opts:Options=prefs()){
   F(next);O(opts);T('');TI('');U('');G(false);C(true);N('');V('compare');back(false)
   if(next.video!==form.video){M(undefined);Z('');K([]);AS(true)}
 }
 function demo(){
   reset({...empty(example),reference:portrait,points:[point(.5,.25),point(.5,.62),point(.237,.81),point(.743,.83)],refpoints:[point(.5,.26),point(.5,.62),point(.30,.72),point(.70,.72)]},{...prefs(),protect:false,prompt:cafePrompt})
 }
 function duo(){
   reset({...empty(duoExample),reference:portrait,points:[point(.306,.305),point(.304,.62),point(.119,.865),point(.43,.796),point(.306,.17),point(.229,.208),point(.38,.21),point(.313,.87),{x:.7,y:.32,include:false},{x:.727,y:.67,include:false},{x:.518,y:.889,include:false}],refpoints:[point(.5,.26),point(.5,.62),point(.3,.72),point(.7,.72)]},{...prefs(),prompt:pairPrompt})
 }
 function file(f:File|string,ref:boolean){
  run('正在读取素材',async()=>{
    if(!valid(typeof f==='string'?f:f.name,ref))throw Error('请检查文件格式')
    if(typeof f!=='string'&&f.size>512*1024**2)throw Error('文件超过 512 MB，请先剪短')
    const name=typeof f==='string'?f:await upload(f)
    reset(ref?{...form,reference:name,refpoints:[],rights:false}:{...empty(name),reference:form.reference,refpoints:form.refpoints},[cafePrompt,pairPrompt].includes(options.prompt)?prefs():options)
    refresh()
  })
 }
 function select(t:Task){
   const r=t.kind==='export'?find(t.spec.clips[0]):t.kind==='render'?t:undefined
   const a=t.kind==='track'?t:find(r?.spec.track)
   if(a)F({...a.spec,rights:false})
   if(r){const {prompt,seed,protect,fast,audio}=r.spec;O({prompt,seed,protect,fast,audio,isolated:!!r.spec.isolated})}else O(a?.spec.video===duoExample?{...prefs(),prompt:pairPrompt}:a?.spec.video===example?{...prefs(),prompt:cafePrompt,protect:false}:prefs())
   T(t.id);TI(a?.id||'');U('');N('');G(false);back(false);V('compare')
   K(t.kind==='export'?t.spec.clips:r?[r.id]:[]);AS(t.kind==='export'?t.spec.audio:r?.spec.audio??true)
 }
 async function start(route:string,data:any){
   const t=await call('/'+route,data)
   L(all=>[t,...all.filter(a=>a.id!==t.id)]);T(t.id);U('');back(false)
   if(route==='track'){TI(t.id);G(false)}
   if(route==='render'){K([t.id]);V('compare');AS(t.spec.audio)}
   if(route==='export')V('file')
   window.scrollTo(0,0)
 }
 function analyze(){run('发送跟踪任务',()=>start('track',form))}
 const seed=Math.round(options.seed)
 function render(reuse=false){
   const redo=returned&&current?.kind==='render'&&full(current)
   run('发送换角任务',()=>start('render',{...options,prompt:options.prompt.trim()||prompt0,track:linked.id,seed,approved:accept,rawFrom:reuse&&redo?current.id:undefined}))
 }
 const changeTime=(v:number)=>{
   const next=Math.min(Math.max(v,0),Math.max(0,meta.duration-.45))
   if(Math.abs(next-form.offset)>.0001)patch({offset:next,points:[],duration:Math.min(form.duration,meta.duration-next)})
 }
 const startOk=!!(form.video&&form.reference&&meta&&form.duration>=.45&&form.duration<=5&&form.rights&&form.points.some(p=>p.include)&&form.refpoints.some(p=>p.include))
 const reuse=returned&&current?.kind==='render'&&full(current)&&!!(linked?.result?.plan?.window&&options.isolated)===!!current.spec.isolated&&['seed','prompt','fast'].every(k=>(k==='prompt'?options.prompt.trim()||prompt0:options[k])===current.spec[k])
 const progress=current?.info.match(/(\d+)\/(\d+)$/)
 const stage=returned?2:step
 const historyRows=<div className="rc-hist">{list.map(t=><button key={t.id} className={active===t.id?'picked':''} onClick={()=>select(t)}>
  <div><b>{desc[t.kind]} · {t.state}</b><small>{clipName(t)}{t.spec.isolated?'　· 局部生成':''}{t.spec.rawFrom?'　· 重新合成':''}</small><small>{time(t.created)}　{t.result.elapsed?t.result.elapsed+' 秒 · ':''}{t.id.slice(-6)}</small></div>
  <span>{t.kind==='track'?fmt(t.spec.offset)+' – '+fmt(t.spec.offset+t.spec.duration):t.kind==='render'?t.spec.fast?'快速':'精细':t.spec.clips.length+' 段'}</span><ArrowRight/></button>)}
  {!list.length&&<p>{available?'还没有任务。点「加载咖啡馆示例」从选角开始。':'还没有任务。请先导入视频和新角色参考图。'}</p>}</div>
 return <div className="rc">
  <div className="rc-nav"><div className="rc-line rc-max">
   <button onClick={onClose} className="rc-home"><ArrowLeft/><Clapperboard/> H3 Studio</button>
   <div className="rc-tabs"><span><Video/>视频换角 · 支持双人镜头</span></div>
   <span className="rc-fill"/>
   <span className="rc-status"><i className={online?'ok':''}/>{online?'本机 · 可用 '+online.space+' GB':online===false?'未连接':'连接中'}</span>
   <button onClick={()=>U('如何换角')}><CircleHelp/>指南</button>
   <button onClick={()=>U('任务记录')}><History/>记录{list.filter(t=>waiting(t)).length||''}</button>
  </div></div>
  <div className="rc-page rc-max">
   {online===false&&<div role="alert" className="rc-warning"><WifiOff/> 本机换角服务未连接。请双击桌面 H3 Studio 快捷方式重开服务，页面会自动重连。</div>}
   {online&&!online.engine&&<div role="alert" className="rc-warning">未检测到 ComfyUI 本地环境。请配置本机 ComfyUI 后再生成。</div>}
   {error&&<div role="alert" className="rc-warning">{error}<button onClick={()=>N('')}><X/></button></div>}
    <div className="rc-top rc-line"><div><div className="rc-kicker">H3 STUDIO　/　RECAST</div><h1>{stage===1?'为这场戏换个主角':stage===2?'检查人物范围':'验收换角效果'}</h1>
      <p>{stage===1?'一段原片，一张新角色图。先跟踪人物，确认后再生成。':stage===2?'看一遍完整动作，检查头发、手指、衣摆和遮挡。':'保留原片，可下载对比、重新合成，或放回原时间线。'}</p></div>
      <span className="rc-fill"/>
      <div className="rc-steps">{['标记人物','检查遮罩','验收导出'].map((v,i)=><span key={v} className={stage===i+1?'live':stage>i+1?'passed':''}><b>{stage>i+1?<Check/>:i+1}</b>{v}</span>)}</div>
    </div>
    {current&&waiting(current)&&<div className="rc-progress">
      <div className="rc-line"><LoaderCircle className="spin"/><b>{desc[current.kind]}</b>{current.info}<span className="rc-fill"/><small>可离开此页，在「记录」中查看</small>
        {current.state==='排队中'&&<button onClick={()=>run('正在取消',async()=>{await call('/cancel',{id:active});await latest()})}>取消排队</button>}</div>
      <div><i style={{width:progress?(100*Number(progress[1])/Number(progress[2]))+'%':'25%'}} className={progress?'':'uncertain'}/></div>
    </div>}
    {current&&!full(current)&&!waiting(current)&&<div className="rc-warning">{desc[current.kind]}{current.state} · {current.info}
     {current.kind==='export'&&<button onClick={()=>select(find(current.spec.clips[0]))}>返回成片</button>}</div>}
    {current?.result?.note&&<div className="rc-warning">{current.result.note}</div>}
    {work&&<div className="rc-warning">创作台有运行中的任务，请等队列空闲后再跟踪或生成。</div>}
    {stage===1?<div className="rc-grid"><div className="rc-board">
      <div className="rc-tools rc-line">
       <div className="rc-tabs"><button disabled={locked} className={choice?'yes':''} onClick={()=>C(true)}><Plus/>选中</button><button disabled={locked} className={!choice?'no':''} onClick={()=>C(false)}><Minus/>排除</button></div>
       <span>{choice?'点在人物身上，补选衣摆和手臂':'点在误选的背景、道具或其他人身上'}</span><span className="rc-fill"/>
       {available&&<button className="rc-link" disabled={locked} onClick={demo}><Sparkles/>加载咖啡馆示例</button>}
       {available&&assets.includes(duoExample)&&<button className="rc-link" disabled={locked} onClick={duo}><Layers/>双人选角示例</button>}
       <button disabled={locked} onClick={()=>reset()} title="清空本页草稿，保留原文件和任务"><RotateCcw/>重置</button>
      </div>
      <div className="rc-pair">
       <Pick src={url} title="原片主角" icon={<Film/>} assets={assets} items={form.points} include={choice} locked={locked} change={points=>patch({points})} onFile={v=>file(v,false)}/>
       <Pick src={form.reference?media(form.reference):''} title="新角色" refPic icon={<ImagePlus/>} assets={assets} items={form.refpoints} include={choice} locked={locked} change={refpoints=>patch({refpoints})} onFile={v=>file(v,true)}/>
      </div>
      <div className="rc-scrub">
       <div className="rc-line"><Scissors/><b>截取单个镜头</b><span className="rc-fill"/>{meta&&<small>{meta.width} × {meta.height}　{fmt(meta.duration)}　{meta.audio?'有原声':'无音轨'}</small>}
         <button disabled={!meta} onClick={()=>U('播放原片')}>播放原片</button></div>
       <div className="rc-range">
        <div className="rc-region" style={{left:100*form.offset/(meta?.duration||1)+'%',width:meta?Math.min(100,100*form.duration/meta.duration)+'%':'0%'}}/>
        <input type="range" aria-label="选取起点" step=".01" min="0" max={meta?.duration||1} disabled={!meta||locked} value={form.offset} onChange={e=>changeTime(+e.target.value)}/>
       </div>
       <fieldset className="rc-line rc-numbers" disabled={!meta||locked}>
        <NumberField title="起点 / 秒" v={Math.round(form.offset*100)/100} min={0} max={Math.max(0,(meta?.duration||.45)-.45)} set={changeTime}/>
        <NumberField title="片长 / 秒" v={Math.round(form.duration*100)/100} min={.45} max={Math.min(5,(meta?.duration||5)-form.offset)} set={duration=>patch({duration})}/>
        <div className="rc-tabs">{[1,3,5].map(s=><button disabled={form.offset+s>(meta?.duration||0)+.001} key={s} className={form.duration===s?'is':''} onClick={()=>patch({duration:s})}>{s} 秒</button>)}</div>
        <span className="rc-fill"/><span>{meta?'到 '+fmt(form.offset+form.duration):'导入后可选起点'}</span>
       </fieldset>
       <small>移动起点会切换首帧并清空原片选点。长视频可分段替换，每次 0.45–5 秒。</small>
      </div>
    </div>
    <aside className="rc-aside">
     <div className="rc-title"><MousePointer2/>跟着做一次</div>
     {!!demos.length&&<button className="rc-see" disabled={!!busy} onClick={()=>U('换角实测')}><Video/>先看 3 秒成片 · 不占显卡</button>}
     <ol>{['选择一段原视频和一张新角色图','分别在两张图上点选目标人物','检查起点和片长，再跟踪动作'].map((v,i)=><li key={v} className={[!!(meta&&form.reference),!!(form.points.some(p=>p.include)&&form.refpoints.some(p=>p.include)),!!(meta&&form.duration>=.45&&form.duration<=5)][i]?'ok':''}><b>{i+1}</b>{v}</li>)}</ol>
     <label>跟踪与生成分辨率<select disabled={locked} value={form.quality} onChange={e=>patch({quality:e.target.value})}><option value="test">试拍 · 长边约 352 px</option><option value="normal">标准 · 长边约 512 px</option><option value="detail">精细 · 长边至多 640 px</option></select></label>
     <small>推荐从 1 秒单人镜头试起。精细档更耗显存。长边在导出时适配原片，最高 1280 px。</small>
     <div className="rc-rule"/>
     <CheckRow checked={form.rights} disabled={locked} onChange={rights=>patch({rights})}>我有权使用这两份素材。涉及真人时已获相关人员的单独同意，不冒充他人或误导观众。</CheckRow>
     <button className="rc-primary" onClick={analyze} disabled={!free||!startOk}>{busy||'跟踪人物'}<ArrowRight/></button>
     {form.video===duoExample&&<small>本例演示只替换左边的店员。右侧配角和中间的杯子用红点排除，青色遮罩应只覆盖左边。</small>}
     <small>{!meta?'先导入原视频。':!form.reference?'还需要一张新角色图片。':!form.points.some(p=>p.include)||!form.refpoints.some(p=>p.include)?'两张图均需至少一个选中点。':!form.rights?'请先确认素材授权。':'只生成遮罩。确认后才开始替换人物。'}</small>
    </aside></div>:stage===2?<div className="rc-grid">
      <div className="rc-board">
        {full(linked)&&<>
        <div className="rc-line rc-tools"><b className="rc-cyan">青色为选中区域</b><span className="rc-fill"/><small>{linked.result.plan.n} 帧 · {linked.result.plan.size.join(' × ')} · {linked.result.elapsed} 秒</small></div>
        <div className="rc-tracks"><div><Clip url={linked.result.tracking} autoplay/><small>原片跟踪 · 检查每次抬手和转身</small></div><div><img alt="新角色遮罩" src={media(linked.result.identity)}/><small>新角色 · 检查头发和衣服</small></div></div>
        <div className="rc-coverage" title="各帧中人物占画面的比例">{linked.result.coverage.map((a:number,i:number)=><i key={i} className={linked.result.plan.repaired?.includes(i+1)?'repair':''} style={{height:Math.min(100,a*130)+'%'}}/>)}</div>
        <div className="rc-line rc-tools"><small>每帧选区占比　{(100*Math.min(...linked.result.coverage)).toFixed(1)}% – {(100*Math.max(...linked.result.coverage)).toFixed(1)}%</small>
          <span className="rc-fill"/><button disabled={locked} onClick={()=>reset({...linked.spec,rights:false},options)}><Undo2/>调整选点</button>
          {returned&&<button disabled={locked} onClick={()=>back(false)}>返回成片</button>}</div>
          {linked.result.plan.repaired?.length>0&&<div className="rc-warning">相邻轮廓补全了第 {linked.result.plan.repaired.join('、')} 帧，请重点检查。</div>}
          <div className="rc-scrub"><label>补充角色外观、动作和场景　·　可留空<textarea rows={4} disabled={locked} maxLength={2400} placeholder="默认采用新角色外观，沿用原片动作。可补充服装、姿态和环境细节，建议英文。" value={options.prompt} onChange={e=>option({prompt:e.target.value})}/></label></div>
        </>}
      </div>
      <aside className="rc-aside">
       <div className="rc-title"><SlidersHorizontal/>换角设置</div>
       <fieldset disabled={locked}>
        <label>采样方式<select value={options.fast?'fast':'slow'} onChange={e=>option({fast:e.target.value==='fast'})}><option value="fast">快速 · 6 步</option><option value="slow">完整 · 22 步</option></select></label>
        <NumberField title="随机种子" v={options.seed} set={seed=>option({seed:Math.round(seed)})} min={1} max={2147483647} step={1}/>
        {linked?.result?.plan?.window&&<><CheckRow checked={options.isolated} onChange={isolated=>option({isolated})}>只生成主角经过的区域</CheckRow>
         <small>按轨迹收窄到 {linked.result.plan.window[2]} × {linked.result.plan.window[3]}，避开其他演员，并在生成后再次跟踪新角色的轮廓。遮挡或越界时仍需复核。</small></>}
        <CheckRow checked={options.protect} onChange={protect=>option({protect})}>优先保留原背景</CheckRow>
        <small>新旧角色轮廓差异大或袖口被截断时，关闭此项试试。关闭后背景细节可能变化。</small>
        <CheckRow checked={options.audio&&linked?.result.plan.source.audio} disabled={!linked?.result.plan.source.audio} onChange={audio=>option({audio})}>{linked?.result.plan.source.audio?'保留原声 · 不克隆声线':'原片无音轨'}</CheckRow>
       </fieldset>
       <div className="rc-rule"/>
       <CheckRow disabled={locked} checked={accept} onChange={G}>已检查两处遮罩，确认只替换所选主角。</CheckRow>
       {reuse&&<button className="rc-primary" disabled={!free||!accept} onClick={()=>render(true)}>仅重新合成 · 不重跑模型</button>}
       <button className={reuse?'':'rc-primary'} disabled={!free||!accept||!linked} onClick={()=>render()}><Sparkles/>{busy||'生成换角片段'}</button>
       <small>本机 SCAIL-2 处理，成片保留 AI 生成标识。结果需逐镜审核。</small>
      </aside>
    </div>:<div className="rc-grid">
      <div className="rc-board">
        <div className="rc-tools rc-line">
         {current.kind==='render'?<div className="rc-tabs"><button className={view==='compare'?'is':''} onClick={()=>V('compare')}>左右对比</button><button className={view==='file'?'is':''} onClick={()=>V('file')}>仅看成片</button></div>:<b>整片导出</b>}
         <span className="rc-fill"/><small>耗时 {current.result.elapsed} 秒</small>
        </div>
        <div className="rc-final"><Clip url={view==='compare'&&current.result.compare||current.result.file} autoplay/></div>
        <div className="rc-line rc-tools"><b>{view==='compare'&&current.result.compare?'左侧原片　/　右侧换角':'换角结果'}</b><span className="rc-fill"/><span>{current.result.meta.width} × {current.result.meta.height} · {fmt(current.result.meta.duration)} · {current.result.meta.audio?'有原声':'无音轨'}</span></div>
        <div className="rc-line rc-download"><DownloadFile file={current.result.file}>下载{current.kind==='export'?'整片':'换角片段'}</DownloadFile>{current.result.compare&&<DownloadFile file={current.result.compare}>下载对比</DownloadFile>}
         <span className="rc-fill"/>
         {current.kind==='render'&&<button onClick={()=>{back(true);G(false)}}>重做或调整声音</button>}
         {current.kind==='render'&&canReplace&&<button className="rc-primary" title={shot} onClick={()=>onUse(current.result.file,current.result.meta.duration)}>放入当前镜头</button>}
        </div>
      </div>
      <aside className="rc-aside"><div className="rc-title"><Layers/>放回原时间线</div>
       <p>选择同一原片上互不重叠的片段，其他时段保持原画面。整片上限 10 分钟、长边 2160 px。</p>
       <div className="rc-clips">{usable.map(t=>{
        const a=find(t.spec.track).spec
        return <CheckRow key={t.id} checked={marked.includes(t.id)} onChange={v=>K(v?[...marked,t.id]:marked.filter(x=>x!==t.id))}><span>{fmt(a.offset)} – {fmt(a.offset+a.duration)}<small>{time(t.created)}　{t.id===current.id?'当前版本':t.id.slice(-5)}</small></span></CheckRow>
       })}</div>
       <CheckRow disabled={!meta?.audio} checked={wholeSound&&meta?.audio} onChange={AS}>{meta?.audio?'整片使用原视频音轨（包括替换段）':'原片无声'}</CheckRow>
       <button className="rc-primary" disabled={locked||!marked.length||!online||!meta} onClick={()=>run('准备导出',()=>start('export',{video:form.video,clips:marked,audio:wholeSound}))}>合成整片 · {marked.length} 段</button>
       <div className="rc-rule"/>
       <button onClick={()=>{const offset=form.offset+form.duration;const next=meta&&meta.duration-offset>=.45;reset({...form,points:[],offset:next?offset:0,duration:next?Math.min(3,meta.duration-offset):form.duration,rights:false},options)}}><Scissors/>在原片上再选一段</button>
       <button onClick={()=>reset()}><Plus/>新建换角</button>
      </aside>
    </div>}
     <div className="rc-bottom"><span>素材和任务仅保存在本机。</span></div>
  </div>
  {modal&&<div className="rc-shade" onMouseDown={e=>{if(e.target===e.currentTarget)U('')}}>
   <div className={'rc-dialog'+(modal==='换角实测'?' rc-watch':'')} role="dialog" aria-modal="true" aria-label={modal}>
    <div className="rc-line"><h2>{modal}</h2><span className="rc-fill"/><button aria-label="关闭" onClick={()=>U('')}><X/></button></div>
    {modal==='换角实测'?<div className="rc-demos">{demos.map((t,i)=><div key={t.id}><Clip url={t.result.compare} autoplay={i===0}/><div className="rc-line"><b>{clipName(t)}</b><small>左侧原片　右侧换角</small><span className="rc-fill"/><DownloadFile file={t.result.compare}>下载对比</DownloadFile></div></div>)}<p>比较手和头发，也要看其他人物有没有变化。示例均为原创，片长 3 秒，无声。</p></div>:modal==='任务记录'?<div>{historyRows}</div>:modal==='播放原片'?<><Clip url={form.video}/><small>浏览器不支持的编码仍可从首帧选点。移动起点后请重新标记。</small></>:<>
     <p><b>1　先试 1 秒。</b> 选一个动作清晰的单人镜头。导入原视频，再选一张主体清晰的新角色参考图。</p>
     <p><b>2　告诉软件谁要换。</b> 左侧点原片人物，右侧点新角色。绿点选中，红点排除。先点胸口和脸，别点边缘。手臂或包没选到时，给它补一个点。</p>
     <p><b>3　跟踪后看青色部分。</b> 播完动作再确认。若选到路人或背景，点「调整选点」，切到「排除」并点误选处。双人示例里，右侧的人和杯子用红点排除，左侧的头发、袖口用绿点补齐。连续遮挡或切镜请拆段。</p>
     <p><b>4　换角后对比。</b> 背景变化大就开启原背景保护，衣袖缺角则关闭。只改声音或保护开关，可以复用现有结果。其他设置会重新采样。</p>
     <p><b>5　完成交付。</b> 下载单段、前后对比，或勾选互不重叠的片段，合成完整视频。手指、口型、配饰和前后遮挡需人工审核。</p>
     <p>仅处理有权使用的素材和获同意的形象。示例为原创虚拟角色。输出带 AI 标识，发布时还应按平台要求主动声明。不要在 GitHub 公开区传客户素材。</p>
     <button className="rc-primary" onClick={()=>U('')}>开始使用</button>
    </>}
   </div>
  </div>}
 </div>
}
