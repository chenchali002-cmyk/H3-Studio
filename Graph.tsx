import React from 'react'
import {ReactFlow,Controls,Background,useNodesState} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
export default function Graph({g,edit}){
 const edges=[],levels={},counts={}
 function depth(id){if(id in levels)return levels[id];let rank=0;for(const [k,a] of Object.entries(g[id].inputs)){if(Array.isArray(a)&&g[a[0]]){rank=Math.max(rank,depth(a[0])+1);edges.push({source:String(a[0]),target:id,id:id+k,label:k})}}return levels[id]=rank}
 const [nodes,,onNodesChange]=useNodesState(Object.keys(g).map(id=>{const x=depth(id);counts[x]=(counts[x]||0)+1;return {id,position:{x:x*295,y:counts[x]*114},data:{label:g[id].class_type},style:{background:'#232732',border:'1px solid #ba825c',color:'#fff',width:198}}}))
 return <div style={{height:'72vh'}}><p>拖动节点整理布局，双击调整镜头参数。连线由模型模板生成。</p><ReactFlow colorMode="dark" nodes={nodes} edges={edges} onNodesChange={onNodesChange} nodesConnectable={false} onNodeDoubleClick={edit} fitView><Background/><Controls/></ReactFlow></div>
}
