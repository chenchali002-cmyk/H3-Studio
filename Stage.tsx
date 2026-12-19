import React,{useState as S,useRef as R,useEffect as E,Suspense} from 'react'
import {Canvas,useThree} from '@react-three/fiber'
import {OrbitControls,useGLTF,Grid,Line,PerspectiveCamera,ContactShadows} from '@react-three/drei'
import * as T from 'three'
import {Play,Pause,Undo2,Redo2,Video,Diamond,Copy,FlipHorizontal,Plus,Focus,Circle,Trash2,Move3D} from 'lucide-react'
const V=T.Vector3, vec=(...p:number[])=>new V(...p), rad=Math.PI/180
const frame=(x=0,z=0,t=0,r=0)=>({x,z,t,r,y:0,tilt:0,roll:0,scale:1,arm:0,left:0,head:0,waist:0,step:0,palm:0,action:'站立',lens:42,lookY:1,lookX:0,lookZ:0})
const item=(name,type,x,z,r=0)=>({name,type,id:crypto.randomUUID(),keys:[frame(x,z,0,r)]})
function rehearsal(){
 const a=item('阿宁','人偶',-2,-1),b=item('小禾','人偶',2.24,1.2),table=item('咖啡桌','桌子',-.5,0),cam=item('全景','摄影机',0,3.7),box=item('包裹','道具',0,0)
 const key=(x,z,t,r,arm=0,left=0,head=0)=>({...frame(x,z,t,r),arm,left,head})
 a.keys=[key(-2,-1,0,0,40),key(-2,1.2,1.6,80,40),key(1,1.2,3.6,90,40),key(1,1.2,4,90,42),key(1,1.2,4.6,90,76),key(1,1.2,5,90,90),key(1,1.2,6,90,0,0,-25)]
 b.keys=[key(2.24,1.2,0,0),key(2.24,1.2,2,0,0,0,-55),key(2.24,1.2,3.6,-90),key(2.24,1.2,4.6,-90,0,65),key(2.24,1.2,5,-90,0,90),key(2.24,1.2,6,-90,0,52)]
 Object.assign(cam.keys[0],{y:2.55,z:7.6,lens:32})
 Object.assign(box,{bind:a.id,receive:b.id,when:5});box.keys[0].scale=.65
 return {room:'客厅',items:[a,b,table,cam,box],camera:cam.id}
}
export function draft(s){
 if(s.lesson)return rehearsal()
 const b=s.storyboard||{},move=/走|跑|穿过|行进/.test(b.主体动作与表情||s.title),a=item('主角','人偶',-1.65,1,65),camera=item('主机位','摄影机',1,6)
 camera.keys[0].y=2;camera.keys[0].z=7; camera.keys[0].lens=Math.min(42,Number(b.景别与焦段?.match(/(\d+)\s*mm/)?.[1])||38)
 if(move)a.keys.push({...frame(.45,1,s.seconds,90),action:'行走'})
 const b3=s.blocking,limit=(v,m)=>Math.max(-m,Math.min(m,v))
 if(b3){
 Object.assign(camera.keys[0],{x:limit(b3.cameraX,8),z:limit(b3.cameraZ,10),y:Math.min(7,Math.max(.1,b3.cameraY)),lens:Math.max(15,Math.min(135,b3.lens))})
 const list=b3.actors.slice(0,4).map(v=>{const actor=item(v.name,'人偶',limit(v.x,5),limit(v.z,4),limit(v.turn,180))
 actor.keys.push({...frame(limit(v.endX,5),limit(v.endZ,4),s.seconds,limit(v.turn,180)),arm:limit(v.arm,180)});return actor})
 return {room:b3.room,items:[...list,camera],camera:camera.id}
 }
 return {room:['教室','卧室','客厅','走廊','街道','天台'].find(n=>JSON.stringify(b).includes(n))||'摄影棚',items:[a,item('配角','人偶',1.6,.15,-60),camera],camera:camera.id}
}
function at(o,t){
 let a=o.keys[0],b=o.keys.at(-1)
 for(let k of o.keys){if(k.t<=t)a=k;if(k.t>=t){b=k;break}}
 const f={...a},dt=b.t-a.t,u=dt?Math.min(1,Math.max(0,(t-a.t)/dt)):0
 for(const n in a)if(typeof a[n]==='number')f[n]+=u*(b[n]-a[n])
 f.speed=dt?Math.hypot(a.x-b.x,a.z-b.z)/dt:0
 if(f.speed>.01){f.r=Math.atan2(b.x-a.x,b.z-a.z)/rad;f.action=f.speed>2.2?'跑步':'行走'}
 return f
}
function rig(f,t){
 const run=f.action==='跑步',walk=run||f.action==='行走',swing=walk?Math.sin(t*(run?14:8)):0
 const hip=vec(0,.91+Math.abs(swing)*.042,0),neck=hip.clone().add(vec(0,.57,0).applyAxisAngle(vec(1,0,0),f.waist*rad))
 const p=[hip,neck,neck.clone().add(vec(0,.205,0)),neck.clone().add(vec(Math.sin(f.head*rad)*.17,.21,Math.cos(f.head*rad)*.17))]
 function limb(root,delta,length,bend){
 const d=delta.clone().clampLength(.04,length*1.999),axis=d.clone().normalize(),mid=root.clone().addScaledVector(d,.5)
 mid.addScaledVector(bend.addScaledVector(axis,-bend.dot(axis)).normalize(),Math.sqrt(length**2-d.lengthSq()/4))
 p.push(root,mid,root.clone().add(d))
 }
 for(let side of [-1,1]){
 const a=side>0?f.arm:f.left,angle=rad*(a+(f.action==='挥手'&&side===1?138+20*Math.sin(7*t):0))-swing*side*.47
 limb(neck.clone().add(vec(side*.215,-.065,0)),vec(side*(.075+f.palm),-.61*Math.cos(angle),.61*Math.sin(angle)+(run?.2:0)),.33,vec(0,0,-1))
 const phase=swing*side,reach=phase*(run?.52:.34)+side*f.step
 limb(hip.clone().add(vec(side*.116,0,0)),vec(side*.025,-.816+Math.max(0,phase)*.16+Math.abs(reach)*.17,reach),.437,vec(0,0,1))
 }
 const q=new T.Quaternion().setFromEuler(new T.Euler(f.tilt*rad,f.r*rad,f.roll*rad,'YXZ'))
 return p.map(v=>v.multiplyScalar(f.scale).applyQuaternion(q).add(vec(f.x,f.y,f.z)))
}
const pairs=[[0,1],[1,2],[2,3],[1,4],[4,5],[5,6],[0,7],[7,8],[8,9],[1,10],[10,11],[11,12],[0,13],[13,14],[14,15]]
const colors=['#ff8f57','#65cdc7','#b698fa','#ffca57','#f26c9c']
function Body({f,t,color}){
 const p=rig(f,t)
 return <>{pairs.map(([a,b],i)=>{
 const v=p[b].clone().sub(p[a]),q=new T.Quaternion().setFromUnitVectors(vec(0,1,0),v.clone().normalize()),r=(i===0?.175:i===2?.036:.069)*f.scale
 return <mesh key={i} castShadow position={p[a].clone().lerp(p[b],.5)} quaternion={q}><cylinderGeometry args={[r,r,v.length(),12]}/><meshStandardMaterial color={i===2?'#192137':color}/></mesh>})}
 {p.map((v,i)=><mesh key={i} castShadow position={v}><sphereGeometry args={[(i===2?.173:i===0?.14:i===3?.042:.081)*f.scale,16,12]}/><meshStandardMaterial color={i===3?'#192137':i===2||i===6||i===12?'#fff0dc':color}/></mesh>)}</>
}
function Box({p=[0,0,0],s=[1,1,1],c='#648091'}:any){return <mesh position={p} castShadow receiveShadow><boxGeometry args={s}/><meshStandardMaterial color={c}/></mesh>}
function Model({src}){const g=useGLTF('/media/'+src);return <primitive object={g.scene.clone()}/>}
function Prop({type,src=''}){
 if(src)return <Suspense fallback={<Box/>}><Model src={src}/></Suspense>
 if(type==='灯光')return <><pointLight position={[0,2,0]} intensity={14} color="#ffba73"/><Box p={[0,2,0]} s={[.35,.35,.35]} c="#ffd693"/></>
 if(type==='摄影机')return <><Box s={[.5,.32,.42]} c="#1c2334"/><Box p={[0,0,-.29]} s={[.23,.23,.2]} c="#adb5c8"/></>
 if(['墙壁','门','窗'].includes(type))return <Box p={[0,1.25,0]} s={[type==='门'?1:2,2.5,.1]} c={type==='窗'?'#99dcff':'#7d8999'}/>
 if(type==='道具')return <Box p={[0,.17,0]} s={[.34,.34,.34]} c="#f6bc5e"/>
 const seat=type==='椅子',y=seat?.46:.8,w=seat?.55:1.62
 return <><Box p={[0,y,0]} s={[w,.1,.72]} c="#e7b183"/>{seat&&<Box p={[0,.81,-.3]} s={[w,.63,.1]} c="#cd9270"/>}
 {[-1,1].flatMap(x=>[-1,1].map(z=><Box key={x+','+z} p={[x*w*.4,y/2,z*.28]} s={[.075,y,.075]} c="#414559"/>))}</>
}
function Room({name}){
 if(name==='摄影棚')return null
 const out=['天台','街道'].includes(name)
 return <><Box p={[0,out?.46:1.6,-3.3]} s={[10,out?.92:3.2,.15]} c="#405061"/>
 {out?Array.from({length:13},(_,i)=><Box key={i} p={[i*1.6-10,0,-6-i%3]} s={[1.4,2+(i*7)%6,1.6]} c="#53647b"/>):<>
 <Box p={[-4,1.6,0]} s={[.12,3.2,6.6]}/>{[-2.6,0,2.6].map(x=><Box key={x} p={[x,1.95,-3.2]} s={[2,1.6,.08]} c={name==='教室'&&!x?'#164b4b':'#97cceb'}/>)}</>}
 {name==='卧室'?<Box p={[-2,.33,-1.5]} s={[2,.66,2.7]} c="#98bcae"/>:name==='客厅'?<Box p={[0,.4,-1.8]} s={[3,.8,1]} c="#b47957"/>:name==='教室'?[ -2.5,0,2.5].map(x=><group key={x} position={[x,0,-1.6]}><Prop type="桌子"/></group>):null}</>
}
function camFrame(f,aspect){
 const c=new T.PerspectiveCamera(2*Math.atan(18/aspect/f.lens)/rad,aspect,.03,150)
 c.position.set(f.x,f.y,f.z);c.lookAt(f.lookX,f.lookY,f.lookZ);c.rotateZ(f.roll*rad);c.updateMatrixWorld();return c
}
function World({scene,t,view,selected,drag,preview=false,aspect=16/9}:any){
 const {camera,gl}=useThree(),control=R<any>(null)
 const cam=at(scene.items.find(o=>o.id===scene.camera),t)
 E(()=>{if(view==='摄影机'){const c=camFrame(cam,aspect);camera.position.copy(c.position);camera.quaternion.copy(c.quaternion);(camera as T.PerspectiveCamera).fov=c.fov}
 else{camera.position.set(...({俯视:[0,10,.01],正视:[0,1.5,9],侧视:[9,1.5,0]}[view]||[5,4.7,7.8]) as [number,number,number]);camera.lookAt(0,.85,0);(camera as T.PerspectiveCamera).fov=41}
 camera.updateProjectionMatrix()},[view,view==='摄影机'?JSON.stringify(cam):'',aspect])
 return <><color attach="background" args={['#232c3c']}/><hemisphereLight intensity={1.8} groundColor="#9294ae"/><directionalLight position={[4,8,4]} intensity={2.4} castShadow shadow-mapSize-width={1024} shadow-mapSize-height={1024}/><directionalLight position={[-4,4,-5]} intensity={2} color="#a5d7ff"/>
 <Box p={[0,-.055,0]} s={[13,.1,10]} c="#334155"/>{view!=='摄影机'&&<Grid args={[13,10]} cellSize={.5} sectionSize={2} cellColor="#526079" sectionColor="#788298" fadeDistance={22}/>}
 <Room name={scene.room}/>
 {scene.items.map((o,i)=>{
 const f=at(o,t),color=colors[i%5],pos=vec(f.x,f.y,f.z)
 if(view==='摄影机'&&o.type==='摄影机')return null
 if(o.bind){const receive=t>=o.when&&o.receive,target=scene.items.find(a=>a.id===(receive||o.bind));if(target)pos.copy(rig(at(target,t),t)[receive?6:12]).add(vec(0,-.1,0))}
 return <group key={o.id}>
 <group onPointerDown={e=>{
 if(preview||e.button!==0)return;e.stopPropagation();const c=control.current;if(c)c.enabled=false
 const plane=new T.Plane(vec(0,1,0),-e.point.y),start=e.point,ray=new T.Raycaster(),rect=gl.domElement.getBoundingClientRect()
 drag(o.id,null)
 function move(ev){ray.setFromCamera(new T.Vector2((ev.clientX-rect.left)*2/rect.width-1,1-(ev.clientY-rect.top)*2/rect.height),camera);const v=ray.ray.intersectPlane(plane,vec());if(v)drag(o.id,{x:f.x+v.x-start.x,z:f.z+v.z-start.z})}
 function up(){if(c)c.enabled=true;window.removeEventListener('pointermove',move);drag(o.id,'end')}
 window.addEventListener('pointermove',move);window.addEventListener('pointerup',up,{once:true})}}>
 {o.type==='人偶'?<Body f={f} t={t} color={color}/>:<group position={pos} rotation={[rad*f.tilt,rad*f.r,rad*f.roll]} scale={f.scale}><Prop type={o.type} src={o.src}/></group>}</group>
 {view!=='摄影机'&&o.id===selected&&<>
 <mesh position={[f.x,.015,f.z]} rotation={[-Math.PI/2,0,0]}><ringGeometry args={[.42,.46,48]}/><meshBasicMaterial color="#ffb574"/></mesh>
 {o.keys.length>1&&<Line points={o.keys.map(k=>[k.x,k.y+.04,k.z])} color="#ffc091" dashed dashSize={.09} gapSize={.07} lineWidth={2}/>}
 {o.keys.map(k=><mesh key={k.t} position={[k.x,k.y+.05,k.z]}><sphereGeometry args={[.065]}/><meshBasicMaterial color="#ffba78"/></mesh>)}</>}
 </group>})}
 {view!=='摄影机'&&<OrbitControls ref={control} target={[0,.85,0]} makeDefault maxPolarAngle={Math.PI*.49}/>}</>
}
export function poseData(scene,duration,aspect){
 const frames=[]
 for(let i=0;i<=Math.round(duration*16);i++){
 const t=i/16,cam=camFrame(at(scene.items.find(o=>o.id===scene.camera),t),aspect)
 frames.push(scene.items.filter(o=>o.type==='人偶').map(o=>rig(at(o,t),t).map(v=>{v.project(cam);return [(v.x+1)/2,(1-v.y)/2,v.z]})))
 }
 return {frames,pairs,aspect}
}
export function Stage({s,update,upload,api,busy,notify,ratio,file}){
 const [local,set]=S(()=>s.scene3||draft(s)),ref=R(local),[sel,select]=S(local.items[0].id),[view,Vw]=S('自由'),[time,Tm]=S(0),[play,P]=S(false),[rec,Rec]=S(false),[rate,Rate]=S(1),[snap,Snap]=S(true),[loop,Loop]=S(false),[compare,Cmp]=S(false)
 const stack=R<any[]>([]),future=R<any[]>([]),now=R(0),recording=R(false),vid=R<HTMLVideoElement>(null),start=R(0),dragging=R(false)
 const monitor=R<HTMLDivElement>(null)
 const o=local.items.find(a=>a.id===sel)||local.items[0],f=at(o,time),duration=s.seconds,aspect=ratio==='9:16'?9/16:ratio==='1:1'?1:16/9
 const remember=()=>{stack.current=[...stack.current.slice(-40),ref.current];future.current=[]}
 function change(d,hist=true){if(s.lock){notify('先解锁镜头再调整片场');return};if(hist)remember();const sc={...ref.current,...d};ref.current=sc;set(sc);update({scene3:sc,pose:null,mask:null,dirty:true})}
 function obj(id,d,h=true){change({items:ref.current.items.map(a=>a.id===id?{...a,...d}:a)},h)}
 function kf(d={},id=o.id,h=true,tm=now.current){
 const a=ref.current.items.find(a=>a.id===id),t=+tm.toFixed(2),v={...at(a,t),...d,t};delete v.speed
 obj(id,{keys:[...a.keys.filter(k=>Math.abs(k.t-t)>.005),v].sort((a,b)=>a.t-b.t)},h)
 }
 function seek(t){now.current=t;Tm(t);if(vid.current&&Math.abs(vid.current.currentTime-t)>.07)vid.current.currentTime=t}
 function stop(){P(false);Rec(false);recording.current=false}
 function run(r=false){if(time>=duration)seek(0);if(r){remember();recording.current=true;Rec(true)}start.current=performance.now()-now.current*1000/rate;P(true)}
 E(()=>{if(!play)return;let raf;const tick=()=>{
 let t=(performance.now()-start.current)*rate/1000
 if(t>=duration){if(loop&&!rec){start.current=performance.now();t=0}else{seek(duration);stop();return}}
 seek(t);raf=requestAnimationFrame(tick)}
 raf=requestAnimationFrame(tick);return ()=>cancelAnimationFrame(raf)},[play,loop,rec,rate])
 const drag=(id,pt)=>{
 if(!pt){select(id);dragging.current=false;return}
 if(pt==='end'){if(recording.current&&dragging.current)kf({},id,false);return}
 if(!dragging.current){if(!recording.current)remember();else kf({},id,false);dragging.current=true}
 const quant=n=>snap?Math.round(n*5)/5:+n.toFixed(3),x=quant(Math.max(-6,Math.min(6,pt.x))),z=quant(Math.max(-4.8,Math.min(4.8,pt.z)))
 const a=ref.current.items.find(v=>v.id===id)
 if(a.type==='人偶'&&ref.current.items.some(v=>{if(v.id===id||!['人偶','桌子','椅子','墙壁'].includes(v.type))return false;let g=at(v,now.current);return Math.abs(g.x-x)<(v.type==='桌子'?1:.4)&&Math.abs(g.z-z)<.5}))return
 kf({x,z},id,false,recording.current?Math.round(now.current*10)/10:now.current)}
 function add(type,src=''){const a=item(type+' '+(local.items.length+1),type,0,0);if(type==='摄影机')Object.assign(a.keys[0],{z:5,y:2});change({items:[...local.items,{...a,src}]});select(a.id)}
 const nums=(arr)=>arr.map(([n,l,min,max,step=1])=><label key={n}>{l}<input type="range" min={min} max={max} step={step} value={f[n]} onChange={e=>kf({[n]:+e.target.value})}/><input type="number" min={min} max={max} step={step} value={+f[n].toFixed(2)} onChange={e=>kf({[n]:Math.max(min,Math.min(max,+e.target.value))})}/></label>)
 const [joint,Joint]=S('arm')
 const parts:any={arm:['右手',-90,175],left:['左手',-90,175],head:['转头',-100,100],waist:['弯腰',-40,75],r:['转身',-180,180],step:['迈步',-.5,.5],palm:['手距',-.15,.5]}
 const [label,lo,hi]=parts[joint],unit=hi<=1?' m':'°',delta=hi<=1?.01:5
 const tweak=v=>{stop();kf({[joint]:Math.max(lo,Math.min(hi,v))})}
 const actor=o.type==='人偶',camera=o.type==='摄影机'
 return <div className="studio"><div className="coach"><b>{s.lesson?'双人递物 · 任选一步试改':'选人 → 选时刻 → 拖动或微调'}</b>
 {s.lesson&&[['起点',0],['绕桌',1.6],['停步',3.6],['伸手',4.6],['交接',5],['收手',6]].map(([v,t])=><button key={v} className={time===t?'active':''} onClick={()=>{stop();seek(t);select(local.items[0].id)}}>{v} {t}s</button>)}
 <button onClick={()=>play?stop():run()}>{play?'暂停':'播放'}</button>
 {s.lesson&&<button onClick={()=>{stop();seek(0);const a=rehearsal();change(a);select(a.items[0].id)}}>还原练习</button>}</div><div className="panes"><aside>
 <strong>片场资源</strong><small>{s.scene3?'手动布景':'近似布景 · 待校准'}</small>
 <select value={local.room} onChange={e=>change({room:e.target.value})}>{['教室','卧室','客厅','走廊','街道','天台','摄影棚'].map(v=><option key={v}>{v}</option>)}</select>
 {local.items.map((a,i)=><button className={a===o?'active wide':'wide'} key={a.id} onClick={()=>select(a.id)}><i style={{background:colors[i%5]}}/>{a.name}</button>)}
 <hr/><b>添加到片场</b><div className="wrap">{['人偶','摄影机','桌子','椅子','窗','门','墙壁','道具','灯光'].map(v=><button key={v} onClick={()=>add(v)}>+ {v}</button>)}
 <label className="button">导入 GLB / GLTF<input hidden type="file" accept=".glb,.gltf" onChange={async e=>{let file=e.target.files?.[0];if(file)add('模型',await upload(file))}}/></label></div>
 <hr/><button onClick={()=>busy('输出动作素材',async()=>{const result=await api('/api/pose',poseData(local,duration,aspect));update({...result,scene3:local});notify('姿态与遮罩已绑定本镜')})}>导出姿态与遮罩</button>
 <button onClick={()=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({scene:local,...poseData(local,duration,aspect)})],{type:'application/json'}));a.download='motion.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}}>动作时间表 JSON</button>{s.pose&&<div><a href={'/media/'+s.pose}>姿态</a> · <a href={'/media/'+s.mask}>遮罩</a></div>}</aside>
 <div className="viewport"><div className="row tools">{['自由','俯视','正视','侧视','摄影机'].map(v=><button key={v} className={v===view?'active':''} onClick={()=>Vw(v)}>{v}</button>)}<span className="spacer"/>
 {[[stack,future,Undo2],[future,stack,Redo2]].map(([a,b,I]:any,i)=><button key={i} disabled={!a.current.length} onClick={()=>{b.current.push(local);change(a.current.pop(),false)}}><I/></button>)}
 {file?.endsWith('mp4')&&<button onClick={()=>Cmp(!compare)}>对比</button>}</div>
 <div className="canvas"><div style={{flex:1,minWidth:0}}><Canvas shadows gl={{preserveDrawingBuffer:true}} dpr={[1,1.5]}><World {...{scene:local,t:time,view,drag,selected:o.id,aspect}}/></Canvas></div>{compare&&<video ref={vid} width="48%" src={'/media/'+file}/>}</div>
 <small className="hint">{rec?'录制中 · 直接拖动人偶':'拖动人物调整站位 · 拖动空白旋转视角 · 滚轮缩放'}</small></div>
 <aside className="inspector"><div className="row"><input key={o.id} defaultValue={o.name} onBlur={e=>obj(o.id,{name:e.target.value})}/><button title="复制" onClick={()=>{let n={...o,id:crypto.randomUUID(),name:o.name+' 副本',keys:o.keys.map(k=>({...k,x:k.x+1}))};change({items:[...local.items,n]});select(n.id)}}><Copy/></button><button disabled={o.id===local.camera} onClick={()=>change({items:local.items.filter(a=>a!==o)})}><Trash2/></button></div>
 {actor&&<div className="fine"><strong>动作微调 · {time.toFixed(2)}s</strong><div className="wrap">{Object.entries(parts).map(([n,v]:any)=><button key={n} onClick={()=>{stop();Joint(n)}} className={joint===n?'active':''}>{v[0]}</button>)}</div>
 <div className="row"><button onClick={()=>tweak(f[joint]-delta)}>−{delta}{unit}</button><b>{(+f[joint].toFixed(2))}{unit}</b><button onClick={()=>tweak(f[joint]+delta)}>+{delta}{unit}</button></div>
 <input aria-label={label} type="range" min={lo} max={hi} step={hi<=1?.01:1} value={f[joint]} onChange={e=>tweak(+e.target.value)}/><small>自动记录当前姿势 · 拖时间轴看过渡</small></div>}
 <div ref={monitor} style={{width:'100%',aspectRatio:aspect,maxWidth:148*aspect,margin:'10px auto'}}><Canvas dpr={1} gl={{preserveDrawingBuffer:true}}><World scene={local} t={time} preview view="摄影机" aspect={aspect}/></Canvas></div>
 <button onClick={()=>{const a=document.createElement('a');a.href=monitor.current.querySelector('canvas').toDataURL('image/png');a.download='Camera-'+time.toFixed(2)+'.png';a.click()}}><Video/>导出取景</button><small>摄影机监看 · {ratio}　{(f.speed||0).toFixed(1)} m/s</small>
 {nums([['x','横向 X',-6,6,.05],['y','高度 Y',0,7,.05],['z','纵深 Z',-6,10,.05],['roll','滚转',-180,180]])}
 {camera?<><button onClick={()=>change({camera:o.id})}>设为主机位</button>{nums([['lens','焦距 mm',15,135],['lookX','目标 X',-6,6,.1],['lookY','目标 Y',0,5,.1],['lookZ','目标 Z',-6,6,.1]])}</>:nums([['r','朝向',-180,180],['tilt','俯仰',-90,90],['scale','缩放',.2,3,.05]])}
 {actor?<><hr/><div className="row"><select value={f.action} onChange={e=>kf({action:e.target.value})}>{['站立','行走','跑步','挥手'].map(v=><option key={v}>{v}</option>)}</select><button title="镜像姿势" onClick={()=>kf({arm:f.left,left:f.arm,r:-f.r})}><FlipHorizontal/></button></div>
 {nums([['head','视线',-100,100],['waist','腰部',-40,75],['left','左手',-90,175],['arm','右手',-90,175],['palm','手部 IK',-.15,.5,.01],['step','脚步 IK',-.5,.5,.01]])}
 <button onClick={()=>{localStorage.h3move=JSON.stringify(o.keys);notify('动作已保存')}}>存动作</button><button onClick={()=>{if(localStorage.h3move)obj(o.id,{keys:JSON.parse(localStorage.h3move).filter(k=>k.t<=duration)})}}>套用</button></>:!camera&&<select value={o.bind||''} onChange={e=>obj(o.id,{bind:e.target.value,receive:null})}><option value="">独立道具</option>{local.items.filter(a=>a.type==='人偶').map(a=><option key={a.id} value={a.id}>绑定至 {a.name} 右手</option>)}</select>}
 </aside></div>
 <div className="time"><div className="row"><button onClick={()=>play?stop():run()}>{play?<Pause/>:<Play/>}</button><button className={rec?'red':''} onClick={()=>rec?stop():run(true)}><Circle fill="#fe6858"/>录制</button>
 <b>{time.toFixed(2)} / {duration}s</b><select disabled={play} value={rate} onChange={e=>Rate(+e.target.value)}>{[.25,.5,1,2].map(v=><option key={v} value={v}>{v}×</option>)}</select>
 <button className={snap?'active':''} onClick={()=>Snap(!snap)}>吸附</button><button className={loop?'active':''} onClick={()=>Loop(!loop)}>循环</button>
 <span className="spacer"/><button onClick={()=>kf()}><Diamond/>关键帧</button><button disabled={!time} onClick={()=>obj(o.id,{keys:o.keys.filter(k=>Math.abs(k.t-time)>.005)})}>移除当前帧</button></div>
 <div className="track"><span>时间轴</span><input type="range" step=".01" min={0} max={duration} value={time} onChange={e=>{stop();seek(+e.target.value)}}/></div>
 {local.items.map(a=><div key={a.id} className="track"><span onClick={()=>select(a.id)}>{a.name}</span><div className={a===o?'chosen':''} onClick={e=>{select(a.id);let r=e.currentTarget.getBoundingClientRect();seek(+((e.clientX-r.left)/r.width*duration).toFixed(2))}}>{at(a,time).action}{a.keys.map(k=><em key={k.t} style={{left:k.t/duration*100+'%'}} onClick={e=>{e.stopPropagation();select(a.id);seek(k.t)}}>◆</em>)}<u style={{left:time/duration*100+'%'}}/></div></div>)}
 <div className="track"><span>对白</span><div>{s.storyboard?.台词与语气}</div></div></div></div>
}
