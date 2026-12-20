import React,{useState as S,useEffect as E,useRef as R,lazy,Suspense} from 'react'
import {createRoot} from 'react-dom/client'
import {Sparkles,Clapperboard,PanelsTopLeft,FolderOpen,Plus,Settings2,Palette,Film,Images,Video,Clock3,Ratio,ChevronDown,ArrowUpRight,Play,RefreshCw,Layers,Box,Lock,LockOpen,Send,Download,X,ChevronRight,LoaderCircle,WandSparkles,History,Camera,Save,Workflow,Activity,ArrowLeft,Check,ImagePlus,MonitorPlay} from 'lucide-react'
import './style.css'
import ModelLibrary from './ModelLibrary'
const Recast=lazy(()=>import('./Recast'))
const Stage=lazy(()=>import('./Stage').then(m=>({default:m.Stage})))
const Graph=lazy(()=>import('./Graph'))
const uid=()=>crypto.randomUUID(),styles=['日系动画','国漫','电影写实','3D 动画','水彩','像素风','自定义'],roles={character:'人物图',scene:'场景图',first:'起始画面',last:'结束画面'}
const defaults={idea:'',style:styles[0],ratio:'16:9',duration:30,kind:'AI 漫剧',audio:'原生声音',quality:'标准',refs:{},custom:''}
const inspirations=[
 [7,'星夜来信','日系动画','在深夜的天台，银发少女收到一封来自十年后的信。'],
 [3,'掌心之城','奇幻微缩','一座沉睡百年的微缩城市，在一盏灯下逐渐苏醒。'],
 [4,'最后一盏灯','暗夜奇幻','守灯人守护着最后一盏灯，火焰中映出失落的故乡。'],
 [2,'门后的世界','冒险漫剧','少女推开一道发光的门，看见另一个世界的自己。'],
 [1,'穿过缝隙的光','悬疑短片','一线光从古老的门下钻进来，照亮藏在地板下的地图。'],
 [8,'风的翅膀','日系动画','第一次飞行的少女展开双翼，在风中寻找向北的路。'],
 [6,'绿宝石的预言','奇幻漫剧','少女摊开掌心，一颗绿色宝石向她展示明天的景象。'],
 [5,'小镇的出口','微缩电影','小镇尽头多出一扇比楼房还高的门，邮差决定出去看看。']]
async function api(path,d?:any){
 const raw=d instanceof FormData
 const res=await fetch(path,d?{method:'POST',headers:raw?{}:{'Content-Type':'application/json'},body:raw?d:JSON.stringify(d)}:{})
 const v=await res.json();if(!res.ok)throw Error(v.error||v.detail||'本地服务请求失败');return v
}
async function upload(file){const fd=new FormData();fd.append('file',file);return api('/api/upload',fd)}
function pick(list,value,cb){return <select value={value} onChange={e=>cb(e.target.value)}>{list.map(a=><option key={a}>{a}</option>)}</select>}
function Media({file}:any){return !file?null:/\.(mp4|webm|mov)$/i.test(file)?<video src={'/media/'+file} controls playsInline/>:<img src={'/media/'+file}/>}
function init(data,cfg){
 const n=data.shots.length
 return {...cfg,...data,id:uid(),shots:data.shots.map((s,i)=>({...s,id:uid(),seconds:+(cfg.duration/n).toFixed(2),seed:Math.floor(Math.random()*1e9)+1,refs:{...cfg.refs},model:cfg.kind==='图片生成'?'Z-Image':'H3'}))}
}
function spec(p,s){
 const test=p.quality==='快速预览'&&s.model==='H3',fine=p.quality==='精细'||s.model==='Z-Image'
 let size=p.ratio==='1:1'?[512,512]:fine?[640,352]:[384,224]
 if(p.ratio==='9:16')size.reverse()
 if(test)size=[512,512]
 let prompt=s.prompt||s.title
 if(s.model==='H3'&&s.sound&&!prompt.includes(s.sound))prompt+='\nSound direction: '+s.sound
 if(s.scene3)prompt+='\nStage directions (meters, +X right, +Z toward viewer, time in seconds): '+s.scene3.room+' '+s.scene3.items.map(o=>o.name+' '+o.type+' '+o.keys.filter((k,i,a)=>!i||i===a.length-1||i%Math.ceil(a.length/8)===0).map(k=>k.t+'s: '+[k.x,k.y,k.z].join(',')+' '+(o.type==='摄影机'?k.lens+'mm target '+[k.lookX,k.lookY,k.lookZ]:k.action+' yaw '+k.r+' arms '+[k.left,k.arm])).join(' → ')).join('; ')
 return {id:s.id,prompt,model:s.model,seconds:s.seconds,seed:s.seed,steps:s.steps||8,audio:p.audio,...s.refs,pose:s.pose,mask:s.mask,size,test}
}
class Guard extends React.Component<any,any>{state={error:''};static getDerivedStateFromError(e){return {error:e.message}}render(){return this.state.error?<p>片场载入失败，检查模型是否自包含或恢复版本。{this.state.error}</p>:this.props.children}}
function App(){
 const [firstCheck,FC]=S<any>(null)
 const [casting,showCast]=S(location.hash==='#recast'),[source,recastSource]=S('')
 function openCast(file=''){
   recastSource(file);showCast(true);U('');window.scrollTo(0,0)
   history.pushState({cast:true},'', '#recast')
 }
 function closeCast(){showCast(false);recastSource('');history.replaceState(null,'',location.pathname+location.search)}
 E(()=>{const follow=()=>{showCast(location.hash==='#recast');recastSource('')};window.addEventListener('popstate',follow);return()=>window.removeEventListener('popstate',follow)},[])
 async function checkGPU(){
   let data:any
   try{data=await (await fetch('/api/recast/tasks',{signal:AbortSignal.timeout(1600)})).json()}catch{return}
   if(Array.isArray(data)&&data.some(job=>['运行中','排队中'].includes(job.state)))throw Error('视频换角队列正在运行，请在换角记录中查看进度后继续。')
 }

 const [writer,setWriter]=S('Codex'),[keys,setKeys]=S({}),[models,setModels]=S({DeepSeek:'deepseek-flash',Claude:'claude-sonnet-4-6',Gemini:'gemini-2.5-flash'})
 function lesson(){
 const v=init({title:'练习 · 咖啡馆交接',logline:'绕过桌子，停步，递出包裹。练习不会调用模型。',shots:[{lesson:true,title:'赴约与交接',storyboard:{主体动作与表情:'阿宁绕过桌子，把包裹递给小禾',台词与语气:'小禾轻声说「谢谢」。'},prompt:'A young courier walks around a table to meet a friend, stops, turns and hands over a parcel. Static wide shot.'}]},{...defaults,duration:6});load(v);M('导演模式');localStorage.mode='导演模式'
 }
 const [mode,M]=S(localStorage.mode||'灵感模式'),pro=mode==='导演模式',[cfg,C]=S<any>(JSON.parse(localStorage.wish||'null')||defaults),[p,P]=S<any>(null),[ix,I]=S(0),[batch,B]=S(0),[popup,U]=S(''),[msg,N]=S(''),[work,W]=S(''),[projects,L]=S<any[]>([]),[jobs,J]=S<any[]>([]),[sys,Y]=S<any>({}),[versions,F]=S([]),[assets,A]=S([]),[chat,H]=S(''),[pending,D]=S<any>(null),[graph,G]=S([]),[inspect,Q]=S<any>(null),[panel,Z]=S('分镜'),[saveStatus,SS]=S(''),[slot,O]=S('character'),[target,K]=S('wish'),[syncId,Sy]=S(''),[sidx,SI]=S(0)
 const timer=R<any>(0),saveChain=R(Promise.resolve()),txt=R<HTMLTextAreaElement>(null)
 function notify(t){N(String(t));clearTimeout(timer.current);timer.current=setTimeout(()=>N(''),5700)}
 async function busy(label,fn){W(label);try{await fn()}catch(e:any){notify(e.message)}finally{W('')}}
 const list=()=>api('/api/projects').then(L)
 function persist(v){SS('保存中');saveChain.current=saveChain.current.then(()=>api('/api/save',v)).then(()=>{SS('已保存');list()}).catch(e=>{SS('保存失败');notify(e.message)});return saveChain.current}
 E(()=>{localStorage.wish=JSON.stringify(cfg)},[cfg])
 E(()=>{if(!p)return;localStorage.current=p.id;SS('编辑中');let h=setTimeout(()=>persist(p),650);const flush=()=>navigator.sendBeacon('/api/save',new Blob([JSON.stringify(p)],{type:'application/json'}));window.addEventListener('pagehide',flush);return ()=>{clearTimeout(h);window.removeEventListener('pagehide',flush)}},[p])
 E(()=>{const tick=()=>{api('/api/jobs').then(J).catch(()=>{});api('/api/system').then(Y).catch(()=>{})}
 tick();list();if(pro){if(localStorage.current)openProject(localStorage.current);else blank()}
 let h=setInterval(tick,4000);return ()=>clearInterval(h)},[])
 E(()=>{if(!syncId)return;const h=setInterval(async()=>{let status=await api('/api/sync/'+syncId);if(status){notify(status);Sy('')}},2000);return ()=>clearInterval(h)},[syncId])
 const s=p?.shots[ix],patch=d=>C(c=>({...c,...d})),update=d=>P(v=>({...v,shots:v.shots.map((a,i)=>i===ix&&(!a.lock||'lock'in d)?{...a,...d}:a)}))
 function switchMode(v){if(pro&&p&&v==='灵感模式'&&panel==='提示词')Z('分镜');M(v);localStorage.mode=v;U('');if(v==='导演模式'&&p)Z('提示词');if(v==='导演模式'&&!p){if(localStorage.current)openProject(localStorage.current);else blank()}}
 function load(v){if(p)persist(p);I(0);P(v);D(null);U('');H('');Z('分镜');window.scrollTo(0,0)}
 function blank(){load(init({title:'未命名片场',logline:cfg.idea,shots:[{title:'镜头 01',prompt:cfg.idea,storyboard:{}}]},{...cfg,duration:5}))}
 async function openProject(id){if(p)await persist(p);load(await api('/api/project/'+id))}
 function home(){if(p)persist(p);P(null);switchMode('灵感模式');window.scrollTo(0,0)}
 function openFirst(){U('生成第一个镜头');FC(null);busy('检查本地 H3',async()=>FC(await api('/api/first-shot')))}
 function makeFirst(){busy('准备首镜任务',async()=>{const p0=init({title:'首镜 · 灯塔与红狐',logline:'H3 本地首镜，768×480，22 帧。',shots:[{title:'红狐望向灯塔',prompt:'Fixed medium-wide shot at fox eye level, 35mm lens. A red fox in a blue scarf turns toward the light of a lighthouse at dusk.',storyboard:{主体动作与表情:'红狐转头望向灯塔'}}]},{...defaults,duration:0.92});await api('/api/save',p0);await api('/api/first-shot',{project:p0.id,shot:p0.shots[0].id});load(p0);J(await api('/api/jobs'));U('生成队列')})}
 function open(v){U(v);if(v==='我的作品')list();if(v==='版本历史')api('/api/versions/'+p.id).then(F);if(v==='素材库')api('/api/assets').then(rows=>A(rows.filter(n=>!/^RC_/i.test(n)||/_(out|full)\.mp4$/i.test(n))))}
 function asset(dest,role){K(dest);O(role);open('素材库')}
 function bind(v){if(target==='wish')patch({refs:{...cfg.refs,[slot]:v}});else update({refs:{...s.refs,[slot]:v}});U('')}
 const result=a=>a?.fileOverride||jobs.find(j=>j.project===p.id&&j.shot===a.id&&j.state==='完成')?.file||a?.file
 const assist=(edit=false)=>busy(edit?'AI 正在调整分镜与走位':'AI 正在编剧、拆镜与设计机位',async()=>{
 const c=edit?p:cfg
 if(!edit&&cfg.style==='自定义'&&!cfg.custom.trim()){open('创作设置');throw Error('请填写自定义画风')}
 if(!edit&&!cfg.idea.trim()){txt.current?.focus();throw Error('先写下你想拍的故事')}
 if(!edit&&c.kind==='图生视频'&&!c.refs.first)throw Error('请先添加起始画面')
 const duration=c.kind==='图片生成'?5:c.duration,count=edit?p.shots.length:Math.ceil(duration/5)
 const idea=edit?'按用户要求修改：'+chat+'。保持镜头顺序与锁定镜头不变，当前为第'+(ix+1)+'镜。原作：'+JSON.stringify({title:p.title,script:p.script,shots:p.shots.map(a=>({title:a.title,lock:a.lock,prompt:a.prompt,storyboard:a.storyboard,layout:a.scene3?.items.map(o=>[o.name,o.keys[0],o.keys.at(-1)])}))}):cfg.idea
 const data=await api('/api/generate',{provider:writer,key:keys[writer]||'',model:models[writer],idea,kind:c.kind,style:c.style==='自定义'?c.custom:c.style,ratio:c.ratio,audio:c.audio,seconds:duration/count,count})
 if(edit){D(data);return}
 load(init(data,{...c,duration}))
 })
 function applyEdit(){P({...p,...pending,shots:p.shots.map((a,i)=>a.lock||!pending.shots[i].changed?a:{...a,...pending.shots[i],scene3:undefined,pose:null,mask:null,dirty:true})});D(null);H('');U('')}
 function queue(arr,ref=''){busy('校验生成任务',async()=>{
 await checkGPU()
 const shots=arr.filter(a=>!a.lock).map(a=>ref?{...spec(p,a),id:a.id+':'+ref,model:'Z-Image',prompt:(ref==='scene'?p.locations:p.characters)||a.anchor||a.prompt,test:false}:spec(p,a))
 if(shots.some(a=>!a.prompt?.trim()))throw Error('请先填写当前镜的提示词')
 if(shots.some(a=>['SCAIL-2','Wan Animate 2'].includes(a.model)&&(!a.pose||!(a.character||a.first))))throw Error('动作迁移需要在参考素材中绑定人物图，并从片场导出姿态与遮罩')
 if(!shots.length)throw Error('没有可生成的未锁镜头')
 await persist(p);await api('/api/queue',{project:p.id,shots});if(!ref)P({...p,shots:p.shots.map(a=>shots.some(b=>a.id===b.id)?{...a,dirty:false,fileOverride:null}:a)});J(await api('/api/jobs'));U('生成队列')})}
 function generatePreview(){
 const first=p.shots[0]
 if(first.lock){notify('请先解锁第一镜');return}
 if(first.model!=='H3'||Object.values(first.refs).some(Boolean)){queue([first]);return}
 busy('Z-Image 正在生成首帧，请保持页面打开，完成后自动提交 H3',async()=>{
 await checkGPU()
 const prompt=[p.style,p.characters,p.locations,first.storyboard?.构图,first.storyboard?.光影,first.storyboard?.主体动作与表情,first.title,'单张插画，画面无文字，无拼贴'].filter(Boolean).join('。')
 const size=p.ratio==='9:16'?[352,640]:p.ratio==='1:1'?[512,512]:[640,352]
 const [key]=await api('/api/queue',{project:p.id,shots:[{...spec(p,first),id:first.id+':first',model:'Z-Image',test:false,prompt,size}]})
 for(let i=0;i<450;i++){
 await new Promise(r=>setTimeout(r,2000))
 const j=(await api('/api/jobs')).find(a=>a.id===key)
 if(['中断','失败'].includes(j?.state))throw Error(j.info||'首帧任务失败，请在队列查看')
 if(j?.file){
 const a={...first,refs:{...first.refs,first:j.file}},v={...p,shots:[a,...p.shots.slice(1)]}
 P(v);I(0);await persist(v)
 await api('/api/queue',{project:p.id,shots:[spec(v,a)]})
 J(await api('/api/jobs'));U('生成队列');return
 }}
 throw Error('等待首帧超时，请在队列中查看并绑定素材')
 })
 }
 const sync=()=>busy('同步中',async()=>{Sy(await api('/api/sync',spec(p,s)));notify('等待画布接收，请切换至 ComfyUI 窗口')})
 function inspectFile(file){busy('检查音视频轨道',async()=>{Q(await api('/api/inspect',{file}));U('抽帧检查')})}
 const sample=()=>busy('读取示例',async()=>{let data=init(await api('/api/sample'),defaults);data.script=data.shots.map(a=>a.title+'　'+a.storyboard.主体动作与表情).join('\n');data.characters='红狐，白色脸颊，湖蓝围巾，嘴里衔一封白信。';data.locations='海边草崖，橘红灯塔与青蓝色大海，日落时刻。';data.shots.forEach((a,i)=>{a.seed=24130+i});if((await api('/api/assets')).includes('LighthousePost.mp4'))data.film='LighthousePost.mp4';load(data)})
 const gallery=<div className="projects">{projects.map(v=><button key={v.id} onClick={()=>openProject(v.id)}><Film/><span>{v.title}<small>{new Date(v.modified*1000).toLocaleString()}</small></span><ChevronRight/></button>)}{!projects.length&&<p>你的项目会自动保存在本机。</p>}</div>
 const editor=s&&<div className="editor">
 <div className="row wrap">{['分镜','剧本','提示词','参考素材','模型参数'].map(v=><button key={v} className={panel===v?'active':''} onClick={()=>Z(v)}>{v}</button>)}</div>
 <fieldset disabled={s.lock}>
 {panel==='剧本'?['script','characters','locations'].map((v,i)=><label key={v}>{['完整剧本','角色设计','场景设计'][i]}<textarea value={p[v]||''} onChange={e=>P({...p,[v]:e.target.value})}/></label>):panel==='分镜'?<>
 <input value={s.title} onChange={e=>update({title:e.target.value})}/>{Object.keys(s.storyboard).map(v=><label key={v}>{v}<textarea rows={2} value={s.storyboard[v]} onChange={e=>update({storyboard:{...s.storyboard,[v]:e.target.value},dirty:true})}/></label>)}<p>{s.anchor}</p><button onClick={()=>{H('保留其他镜头，根据当前镜的分镜重写这一镜的 H3 提示词');U('编剧助手')}}>让编剧更新提示词</button></>:panel==='提示词'?<>
 <textarea rows={12} value={s.prompt} onChange={e=>update({prompt:e.target.value,dirty:true})}/><label>声音<textarea value={s.sound||''} onChange={e=>update({sound:e.target.value,dirty:true})}/></label><button onClick={()=>navigator.clipboard.writeText(spec(p,s).prompt).then(()=>notify('已复制'))}>复制含调度的提示词</button>
 </>:panel==='参考素材'?<>{Object.entries(roles).map(([k,v])=><div key={k} className="row"><button onClick={()=>asset('shot',k)}>＋ {v}</button>{s.refs[k]&&<><img width="80" src={'/media/'+s.refs[k]}/><button onClick={()=>update({refs:{...s.refs,[k]:null}})}>移除</button></>}{['character','scene'].includes(k)&&<button onClick={()=>queue([s],k)}>生成{v}</button>}</div>)}<small>H3 使用起止帧时优先于人物和场景图。生成的参考图可在队列中绑定。</small></>:<>
 <label>模型{pick(['H3','Z-Image','SCAIL-2','Wan Animate 2','Qwen'],s.model,model=>update({model}))}</label>
 <label>质量{pick(['快速预览','标准','精细'],p.quality,quality=>P({...p,quality}))}</label>
 <label>时长（秒）<input type="number" min="1" max="6.3" step=".1" value={s.seconds} onChange={e=>update({seconds:Math.max(1,Math.min(6.3,+e.target.value))})}/></label>
 <label>种子<input type="number" value={s.seed} onChange={e=>update({seed:+e.target.value})}/></label>
 {s.model==='H3'&&<label>采样步数<input type="number" min={1} max={40} value={s.steps||8} onChange={e=>update({steps:+e.target.value})}/></label>}
 <p>{spec(p,s).size.join(' × ')} {spec(p,s).test?' · 22 帧测试，非完整时长':''}</p>
 {s.model==='Qwen'&&<p>本机缺少 Qwen Image Edit 2511 权重</p>}</>}
 </fieldset></div>
if(casting)return <Suspense fallback={<p>正在打开视频换角…</p>}><Recast source={source} api={api} upload={upload} onClose={closeCast} canReplace={!!s&&!s.lock} shot={s?.title} work={!!work||jobs.some(t=>['运行中','排队中'].includes(t.state))} onUse={(file,seconds)=>{if(s&&!s.lock){update({fileOverride:file,seconds,dirty:false});closeCast();notify('已放入当前镜头，原视频仍在素材库。')}}}/></Suspense>
return <><header><div className="bar"><button className="brand" onClick={home}><span><Clapperboard/></span> H3 Studio</button>
 <nav>{['灵感模式','导演模式'].map((a,i)=><button key={a} className={mode===a?'on':''} onClick={()=>switchMode(a)}>{i?<Box/>:<Sparkles/>}{a}</button>)}</nav>
 <div className="row right"><button onClick={()=>U('模型下载')}>模型下载</button><button className="learn" onClick={()=>U('新手指南')}>新手指南</button><button onClick={()=>U('编剧设置')}>{writer} ▾</button><button title="生成队列" onClick={()=>open('生成队列')}><Layers/>{jobs.filter(a=>['运行中','排队中'].includes(a.state)).length||''}</button><button onClick={()=>open('我的作品')}><FolderOpen/>我的作品</button></div></div></header>
 {!s?<main className="home">
 <section className="hero"><div className="heroart"/><div className="copy"><div className="overline"><i/> H3 STUDIO　/　AI FILM LAB</div><h1>今天，想拍一个<br/>怎样的故事<span>？</span></h1></div>
 <button className="example" onClick={sample}><Play fill="white"/> 灯塔邮差 <span>·　30s</span></button></section>
 <section className="composer"><button className="cta" onClick={openFirst}><Play/>生成第一个镜头</button><button className="tryout" onClick={lesson}>▶ 试拍双人递物 · 6 秒</button><div className="kinds row">{['AI 漫剧','图片生成','视频生成','图生视频'].map((v,i)=>{const Icon=[Clapperboard,Images,Video,MonitorPlay][i];return <button key={v} className={cfg.kind===v?'selected':''} onClick={()=>patch({kind:v})}><Icon/>{v}</button>})}<button className="recast-entry" onClick={()=>openCast()}><RefreshCw/>视频换角</button></div>
 <textarea ref={txt} value={cfg.idea} onChange={e=>{const idea=e.target.value,m=idea.match(/(\d+)\s*(秒|分钟)/),auto=m?Math.min(300,+m[1]*(m[2]==='分钟'?60:1)):0;patch({idea,...(auto?{duration:auto}:{})})}} placeholder="我想拍一个关于……的故事。写下你的想法，交给 AI 来分镜。" onKeyDown={e=>{if(e.ctrlKey&&e.key==='Enter')assist()}}/>
 <div className="row wrap">{Object.entries(cfg.refs).map(([k,v])=>v?<button key={k} onClick={()=>patch({refs:{...cfg.refs,[k]:null}})}><img width="30" src={'/media/'+v}/>{roles[k]}<X/></button>:null)}</div>
 <div className="row options"><button onClick={()=>asset('wish',cfg.kind==='图生视频'?'first':'character')}><Plus/>添加素材</button><b/>
 <label><Palette/>{pick(styles,cfg.style,style=>{patch({style});if(style==='自定义')open('创作设置')})}<ChevronDown/></label>
 <label><Ratio/>{pick(['16:9','9:16','1:1'],cfg.ratio,ratio=>patch({ratio}))}<ChevronDown/></label>
 {cfg.kind!=='图片生成'&&<button onClick={()=>open('创作设置')}><Clock3/>{cfg.duration}s<ChevronDown/></button>}
 <button title="创作设置" onClick={()=>open('创作设置')}><Settings2/></button><span className="spacer"/><button className="cta" onClick={()=>assist()}><Sparkles fill="currentColor"/>开始创作</button></div></section>
 <div className="heading row"><h2>灵感推荐</h2><span className="spacer"/><button onClick={()=>B(1-batch)}><RefreshCw/>换一批</button></div>
 <div className="cards">{inspirations.slice(batch*4,batch*4+4).map(([id,name,tag,idea])=><button key={id} onClick={()=>{patch({idea,style:'日系动画'});txt.current?.focus()}}><div style={{width:'100%',height:'100%',background:'linear-gradient(135deg,hsl('+Number(id)*48+' 45% 39%),#131924)'}}/><span><strong>{name}</strong><small>{tag}</small></span><ArrowUpRight/></button>)}</div>
 <div className="heading row"><h2>最近创作</h2><span className="spacer"/><button onClick={()=>open('我的作品')}>全部作品<ChevronRight/></button></div>{gallery}</main>:
 <main className={pro?'director':'project'}><div className="row wrap titlebar"><button onClick={home}><ArrowLeft/>首页</button><input value={p.title} onChange={e=>P({...p,title:e.target.value})}/><small>{saveStatus}</small><span className="spacer"/>
 <button title="手动保存" onClick={()=>persist(p)}><Save/></button><button onClick={()=>open('版本历史')}><History/></button><button onClick={()=>U('编剧助手')}><Sparkles/>编剧助手</button><button onClick={()=>U('成片导出')}><Download/>成片导出</button></div>
 {!pro&&<><p>{p.logline}</p><div className="row wrap"><small>{p.style}　·　{p.ratio}　·　{p.shots.reduce((n,x)=>n+x.seconds,0).toFixed(1)} 秒　·　{p.shots.length} 个镜头</small>
 <span className="spacer"/>{p.shots[0].model==='H3'&&!Object.values(p.shots[0].refs).some(Boolean)&&<button title="先生成首帧再用它生成视频" onClick={generatePreview}>首帧 + 样片</button>}<button onClick={()=>queue([p.shots[0]])}>{p.shots[0].model==='Z-Image'?'生成首图':'生成第一镜样片'}</button><button className="cta" onClick={()=>queue(p.shots)}>生成全部未锁镜头</button>{p.shots.some(a=>a.dirty&&!a.lock)&&<button onClick={()=>queue(p.shots.filter(a=>a.dirty))}>只生成修改镜头</button>}</div></>}
 <div className="shotbar">{p.shots.map((a,i)=><button key={a.id} className={i===ix?'active':''} onClick={()=>I(i)}>{a.lock?<Lock/>:String(i+1).padStart(2,'0')} {a.title.replace(/^.*?｜/,'').split('（')[0]} · {a.seconds}s {result(a)&&<Check/>}</button>)}
 <button onClick={()=>{I(p.shots.length);P({...p,shots:[...p.shots,{...s,id:uid(),title:'新镜头',file:null,fileOverride:null,lock:false}]})}}><Plus/>续镜</button></div>
 {pro?<Guard key={s.id+JSON.stringify(s.blocking)}><Suspense fallback={<p>加载 3D 片场…</p>}><Stage {...{s,update,upload,api,busy,notify,ratio:p.ratio,file:result(s)}}/></Suspense></Guard>:<div className="split"><section><div className="screen">{result(s)?<Media file={result(s)}/>:s.refs.first?<Media file={s.refs.first}/>:<><Clapperboard/><p>{s.storyboard?.主体动作与表情||s.title}</p><small>等待确认生成</small></>}</div><p>{s.sound}</p>
 <button onClick={()=>switchMode('导演模式')}><Box/>进入导演模式精修</button> <label className="button">导入视频<input type="file" hidden accept=".mp4" disabled={s.lock} onChange={e=>{let f=e.target.files?.[0];if(f)busy('导入视频',async()=>update({fileOverride:await upload(f)}))}}/></label></section>{editor}</div>}
 <div className="row wrap bottom"><button className="recast-entry" onClick={()=>openCast(/\.(mp4|webm|mov)$/i.test(result(s)||'')?result(s):'')}><RefreshCw/>视频换角</button><button onClick={()=>update({lock:!s.lock})}>{s.lock?<Lock/>:<LockOpen/>}{s.lock?'已锁定':'锁定镜头'}</button>
 {pro&&<button onClick={()=>U('镜头编辑')}><Film/>分镜与提示词</button>}
 <button onClick={()=>busy('配置节点',async()=>{G(await api('/api/graph',spec(p,s)));SI(0);U('工作流')})}><Workflow/>工作流</button><button onClick={sync}>同步 ComfyUI</button><a target="_blank" href="http://127.0.0.1:18821/" title="未启动时双击桌面 H3 ComfyUI 画布">打开画布 ↗</a>
 <button onClick={()=>open('生成队列')}><Activity/>队列</button>
 {result(s)?.endsWith('.mp4')&&<button onClick={()=>inspectFile(result(s))}>抽帧检查</button>}
 <span className="spacer"/><small>{s.model} · {spec(p,s).size.join('×')}</small><button disabled={s.lock} className="cta" onClick={()=>queue([s])}><Play/>{result(s)?'重新生成当前镜':'生成当前镜'}</button></div>
 {pro&&<details><summary>当前镜提示词 · H3</summary>{editor}</details>}</main>}
 {popup&&<div className="shade" onMouseDown={e=>{if(e.target===e.currentTarget)U('')}}><section className={'drawer '+(popup==='工作流'?'large':'')}><div className="row heading"><h2>{popup}</h2><span className="spacer"/><button onClick={()=>U('')}><X/></button></div>
 {popup==='模型下载'&&<ModelLibrary api={api} onFirst={openFirst}/>}
 {popup==='生成第一个镜头'&&<><button onClick={()=>U('模型下载')}>下载或校验 H3 模型</button><p>MiniMax H3 本地样片：768×480、22 帧，约 0.9 秒。不会调用编剧服务，不需要 API Key。</p>{firstCheck?<><ul className="first-checks">{firstCheck.checks.map(x=><li key={x.label}><b>{x.ok?'通过':'待处理'} · {x.label}</b>{x.hint&&<small>{x.hint}</small>}</li>)}</ul><div className="row wrap"><button onClick={openFirst} disabled={!!work}>重新检查</button><button className="cta" disabled={!firstCheck.ready||!!work} onClick={makeFirst}>用本机显卡生成</button></div></>:<p>检查本机环境中…</p>}<p>检查只确认文件和端口，实际能否生成以显卡跑出的成片为准。</p></>}
 {popup==='编剧设置'&&<div className="form"><label>剧本、分镜和改稿共用此服务{pick(['Codex','DeepSeek','Claude','Gemini'],writer,setWriter)}</label>
 {writer==='Codex'?<p>使用本机 CLI 登录态和可选剧本技能。</p>:<><label>模型 ID，可按账号权限修改<input value={models[writer]} onChange={e=>setModels({...models,[writer]:e.target.value})}/></label><label>API Key，仅本次页面有效<input type="password" autoComplete="off" placeholder="留空使用服务端环境变量" value={keys[writer]||''} onChange={e=>setKeys({...keys,[writer]:e.target.value})}/></label><p>生成时将创意和相关分镜发给 {writer} 官方 API，按账号计费。不会发送本机私有技能文件。刷新页面清空密钥并回到 Codex。</p><button onClick={()=>setKeys({})}>清空所有临时密钥</button></>}
 <button className="cta" onClick={()=>U('')}>使用 {writer}</button></div>}
 {popup==='新手指南'&&<><h3>第一次当导演？先排一场 6 秒双人戏</h3><p>练习会另建项目，当前项目会保存。无需 API Key，也不会提交生成任务。</p><button className="cta" onClick={lesson}>打开双人递物练习</button>
 <h3>① 看一遍</h3><p>点「播放」，看阿宁绕桌走向小禾。拖动空白处旋转视角，选俯视检查路线。</p>
 <h3>② 让她多绕一点</h3><p>点「绕桌」，选阿宁，拖动橙色人偶。轨迹会自动更新。改错了点画面上方的撤销。</p>
 <h3>③ 精调手臂</h3><p>点「伸手」，在右侧动作面板选右手。点 +5° 或拖动滑块，当前时刻自动写入关键帧。点「交接」检查两只手的位置，再用 0.5× 回放。</p>
 <h3>④ 开拍自己的故事</h3><p>选上方编剧服务，回首页输入故事。生成方案后选一镜进导演模式。需要严格跟随走位时先绑定人物图，导出姿态与遮罩，再选 SCAIL-2。H3 使用文字调度。确认后才点生成。</p><a target="_blank" href="/guide.txt">打开完整说明书 ↗</a></>}
 {popup==='我的作品'&&<><button onClick={home}><Plus/>新建灵感</button><button onClick={()=>{blank();M('导演模式');localStorage.mode='导演模式'}}><Plus/>空白片场</button>{gallery}</>}
 {popup==='创作设置'&&<div className="form">{Object.entries({kind:['类型',['AI 漫剧','短电影','MV','广告','图片生成','视频生成','图生视频']],style:['画风',styles],ratio:['画幅',['16:9','9:16','1:1']],audio:['声音',['原生声音','对白','纯环境音','静音']],quality:['质量',['快速预览','标准','精细']]}).map(([k,[v,vs]])=><label key={k}>{v}{pick(vs,cfg[k],value=>patch({[k]:value}))}</label>)}
 {cfg.style==='自定义'&&<input placeholder="描述自定义画风" value={cfg.custom} onChange={e=>patch({custom:e.target.value})}/>}
 <label>时长（1–300 秒）<input type="number" value={cfg.duration} onChange={e=>patch({duration:Math.max(1,Math.min(300,+e.target.value))})}/></label>
 <div>{[5,15,30,60].map(n=><button key={n} onClick={()=>patch({duration:n})}>{n}s</button>)}</div>
 <small>标准模式按每镜约 5 秒分段。快速预览只生成 22 帧方形测试片。开始创作先调用所选编剧服务，确认生成后才使用显卡。</small><button className="cta" onClick={()=>U('')}>完成设置</button></div>}
 {popup==='素材库'&&<><div className="row wrap">{Object.keys(roles).map(k=><button key={k} className={slot===k?'active':''} onClick={()=>O(k)}>{roles[k]}</button>)}</div><label className="button"><ImagePlus/>上传{roles[slot]}<input type="file" hidden accept="image/png,image/jpeg,image/webp" onChange={e=>{let f=e.target.files?.[0];if(f)busy('上传素材',async()=>bind(await upload(f)))}}/></label><div className="assets">{assets.filter(v=>/png|jpg|jpeg|webp/i.test(v)).map(v=><button key={v} onClick={()=>bind(v)}><Media file={v}/></button>)}</div></>}
 {popup==='版本历史'&&<>{!versions.length&&<p>暂无更早版本</p>}{versions.map(v=><button className="wide" key={v} onClick={async()=>load(await api('/api/project/'+p.id+'?version='+v))}>恢复 {new Date(v*1000).toLocaleString()}</button>)}</>}
 {popup==='镜头编辑'&&editor}
 {popup==='编剧助手'&&<><p>当前第 {ix+1} 镜 · 锁定的镜头会保留</p><textarea rows={6} value={chat} placeholder="修改剧情、台词、人物，或描述你想要的走位和运镜…" onChange={e=>{H(e.target.value);D(null)}}/>
 <button className="cta" disabled={!chat.trim()} onClick={()=>assist(true)}><Send/>预览修改</button>
 {pending&&<><h3>将更新剧本和以下镜头</h3>{pending.shots.map((a,i)=>a.changed&&!p.shots[i].lock&&<p key={i}>{i+1}. {a.title}　{a.storyboard.主体动作与表情}</p>)}<small>受影响镜头会重新布景，原视频在队列保留。确认后再生成。</small><button onClick={applyEdit}>应用修改</button></>}</>}
 {popup==='生成队列'&&<><p>{sys.codex?'Codex CLI 已安装':'检查 CLI'} · {sys.skills?'剧本技能已加载':'未找到技能'}<br/>内存可用 {sys.ram} GB　{sys.engine?'显存可用 '+sys.vram+' GB':'专用引擎待机'}</p><button onClick={async()=>notify(await api('/api/free',{}))}>释放空闲模型</button>
 {!jobs.length&&<p>没有排队任务</p>}{jobs.map(a=><article key={a.id}><b>{a.spec.model} · {a.state}</b>　{new Date(a.created*1000).toLocaleTimeString()}<p>{a.info}{a.state==='运行中'&&a.spec.model==='H3'?' · 标准 5 秒镜头参考约 2–4 分钟，视资源而定':''}</p>{a.log&&<pre>{a.log}</pre>}
 {['失败','中断'].includes(a.state)&&<button onClick={async()=>{await api('/api/retry',a);J(await api('/api/jobs'))}}>重试</button>}
 {a.file&&<><Media file={a.file}/><a href={'/media/'+a.file} download>下载</a> {s&&a.file.endsWith('.mp4')&&<button disabled={s.lock} onClick={()=>{update({fileOverride:a.file});U('')}}>用作当前镜</button>} {s&&['character','scene','first','last'].includes(a.shot.split(':')[1])&&<button onClick={()=>{let role=a.shot.split(':')[1];update({refs:{...s.refs,[role]:a.file}});U('')}}>绑定到当前镜</button>}</>}
 <details><summary>生成参数</summary><pre>{JSON.stringify(a.spec,null,2)}</pre></details></article>)}</>}
 {popup==='工作流'&&<><div className="row">{graph.map((g,i)=><button key={i} className={sidx===i?'active':''} onClick={()=>SI(i)}>阶段 {i+1}</button>)}<button onClick={sync}>同步采样画布</button><a download="workflow.json" href={'data:application/json;charset=utf-8,'+encodeURIComponent(JSON.stringify(graph[sidx]))}>下载 API JSON</a></div>
 <Suspense fallback="载入节点…"><Graph key={sidx} g={graph[sidx]} edit={()=>U('镜头编辑')}/></Suspense></>}
 {popup==='成片导出'&&<><p>将按镜头顺序合成，缺少视频时请先生成。</p><button className="cta" onClick={()=>busy('FFmpeg 合成中',async()=>{let clips=p.shots.map(a=>({file:result(a),seconds:a.seconds,mute:p.audio==='静音'}));if(clips.some(c=>!c.file?.endsWith('.mp4')))throw Error('部分镜头尚未生成视频');P({...p,film:await api('/api/assemble',{clips})})})}>合成全部镜头</button>
 {p.film&&<><Media file={p.film}/><a download href={'/media/'+p.film}>下载成片</a> <button onClick={()=>inspectFile(p.film)}>抽帧检查</button>
 {['放大 2×','补帧 48fps','响度均衡'].map(action=><button key={action} onClick={()=>busy(action,async()=>P({...p,film:await api('/api/post',{file:p.film,action})}))}>{action}</button>)}</>}</>}
 {popup==='抽帧检查'&&inspect&&<><Media file={inspect.frame}/><pre>{JSON.stringify(inspect.streams,null,2)}</pre></>}
 </section></div>}
 {msg&&<div className="toast">{msg}</div>}
 {work&&<div className="busy"><LoaderCircle/>{work}…</div>}</>
}
createRoot(document.getElementById('root')!).render(<App/>)
