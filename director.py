import shutil
import json
import os
import pathlib
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser


ROOT = pathlib.Path(__file__).resolve().parent
CODEX = pathlib.Path(os.getenv('H3_CODEX') or shutil.which('codex.exe') or 'codex.exe')
SKILLS = pathlib.Path(os.getenv('H3_SKILLS') or ROOT/'references')

FIELDS = ['景别与焦段', '光圈', '景深与焦点锁', '机位', '构图', '运镜', '主体动作与表情', '台词与语气', '光影', '限制', '下一段衔接']
def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8-sig'))

def generate(data):
    idea = str(data['idea']).strip()
    count = int(data['count'])
    seconds = float(data['seconds'])
    if not idea or len(idea) > 85000 or not 1 <= count <= 60 or not 1 <= seconds <= 6.6:
        raise ValueError('请检查灵感、镜数和每镜秒数')
    schema = {'type':'object','additionalProperties':False,'required':['title','logline','shots'],'properties':{
        'title':{'type':'string'},'logline':{'type':'string'},'shots':{'type':'array','items':{'type':'object','additionalProperties':False,'required':['title','storyboard','prompt','sound','anchor'],'properties':{
            'title':{'type':'string'},'storyboard':{'type':'object','additionalProperties':False,'required':FIELDS,'properties':{f:{'type':'string'} for f in FIELDS}},'prompt':{'type':'string'},'sound':{'type':'string'},'anchor':{'type':'string'}}}}}}
    def obj(props):
        return dict(type='object',additionalProperties=False,required=list(props),properties=props)
    num=dict(type='number')
    txt=dict(type='string')
    plan=schema['properties']['shots']['items']
    plan['properties']['blocking']=obj(dict(room=txt,actors=dict(type='array',items=obj(dict(name=txt,x=num,z=num,endX=num,endZ=num,turn=num,arm=num))),cameraX=num,cameraY=num,cameraZ=num,lens=num))
    plan['required'].append('blocking')
    plan['properties']['changed']=dict(type='boolean')
    plan['required'].append('changed')
    schema['properties'].update(script=txt,characters=txt,locations=txt)
    schema['required'].extend(['script','characters','locations'])
    refs = []
    for name in ('01-script-creation.md','04-core-workflow.md','06-adapter-minimax-h3.md'):
        p = SKILLS / name
        if data.get('provider','Codex')=='Codex' and p.exists(): refs.append(p.read_text(encoding='utf-8-sig')[:12000])
    instruction = f'''你是中文剧本导演及本地 MiniMax H3 提示词作者。只输出指定 JSON，禁止调用工具或修改文件。将以下灵感拆成恰好 {count} 镜，每镜 {seconds} 秒。中文标题、分镜及声音字段，prompt 用英文描述画面，中文对白保持原文。单镜单主体主要动作；精确动作靠特写，固定摄影机明确禁止漂移。光影、空间、连续性具体化。提示词采用历史 H3 格式：integrated_multimodal_description: [Shot 1]、overall_soundscape:、non_diegetic_music: None. 用秒级时间块，明确结束画面；不额外加 BGM 或字幕；禁止虚构未提供的参考图或图像占位符。每镜 1900 字符以内。先给一句话故事，再完整填写11个分镜字段，anchor 说明下一镜衔接或定妆图需求。
风格：{data.get('style','')}；声音：{data.get('audio','原生声音')}；类型：{data.get('kind','漫剧')}；画幅：{data.get('ratio','')}。
另附中文完整剧本 script、人物定妆描述 characters、布景描述 locations。blocking 为片场结构，room 从教室、卧室、客厅、走廊、街道、天台、摄影棚中选。actors 最多4人，包含名字、起点终点（x在-4到4，z在-3到3，米）、朝向和右手抬起角度（度），摄影机xyz以(0,2,6)为例，lens单位mm。修改时按原顺序逐镜返回，只有需要改动的镜头 changed=true，原样保留的标 false，新创作均 true。
用户灵感：{idea}
参考创作规范（实际执行仅限本地 H3、以上约束优先）：\n''' + '\n'.join(refs)
    if data.get('provider','Codex')!='Codex':
        from providers import call
        result=call(data,instruction,schema)
        if len(result['shots'])!=count:raise ValueError('镜数不匹配，请缩短时长重试')
        return result
    if not CODEX.exists(): raise ValueError('未找到本机 Codex CLI')
    with tempfile.TemporaryDirectory(prefix='h3-studio-') as temp:
        p = pathlib.Path(temp) / 'schema.json'; p.write_text(json.dumps(schema,ensure_ascii=False),encoding='utf-8')
        out = pathlib.Path(temp) / 'result.json'
        run = subprocess.run([str(CODEX),'exec','--sandbox','read-only','--skip-git-repo-check','--ephemeral','--output-schema',str(p),'-o',str(out),'-'],input=instruction,encoding='utf-8',errors='replace',capture_output=True,cwd=temp,timeout=480,creationflags=subprocess.CREATE_NO_WINDOW)
        if run.returncode or not out.exists(): raise RuntimeError('Codex 调用失败（请检查本机 CLI 登录、网络或额度）: '+str(run.returncode))
        result = json.loads(out.read_text(encoding='utf-8-sig'))
    if len(result['shots']) != count: raise ValueError('Codex 返回镜数与设置不符，请重新生成')
    return result
