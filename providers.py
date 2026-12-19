"""Stateless HTTPS adapters. Never write keys or provider responses to disk."""
import json,os,re,urllib.request,urllib.error,math
ENV={'DeepSeek':'DEEPSEEK_API_KEY','Claude':'ANTHROPIC_API_KEY','Gemini':'GEMINI_API_KEY'}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def call(d,text,schema):
    name=d['provider']
    if name not in ENV:raise ValueError('未知编剧服务')
    key=d.get('key','').strip() or os.getenv(ENV[name],'')
    model=d.get('model','').strip()
    if not key:raise ValueError('请在编剧设置输入 API Key 或设置 '+ENV[name])
    if not re.fullmatch(r'[\w.-]{1,100}',model):raise ValueError('请输入有效的模型 ID')
    text+='\nReturn only JSON matching this JSON Schema: '+json.dumps(schema,ensure_ascii=False)
    headers={'Content-Type':'application/json'}
    messages=[{'role':'user','content':text}]
    if name=='DeepSeek':
        url='https://api.deepseek.com/chat/completions'
        headers['Authorization']='Bearer '+key
        body=dict(model=model,messages=messages,response_format={'type':'json_object'},max_tokens=8192)
    elif name=='Claude':
        url='https://api.anthropic.com/v1/messages'
        headers.update({'x-api-key':key,'anthropic-version':'2023-06-01'})
        body=dict(model=model,messages=messages,max_tokens=8192)
    else:
        url='https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent'
        headers['x-goog-api-key']=key
        body=dict(contents=[dict(role='user',parts=[dict(text=text)])],generationConfig={'responseMimeType':'application/json'})
    try:
        req=urllib.request.Request(url,json.dumps(body).encode(),headers)
        with urllib.request.build_opener(NoRedirect).open(req,timeout=240) as res:
            obj=json.loads(res.read(8000000))
        if name=='Claude':raw=''.join(x.get('text','') for x in obj['content'])
        elif name=='Gemini':raw=''.join(x.get('text','') for x in obj['candidates'][0]['content']['parts'] if not x.get('thought'))
        else:raw=obj['choices'][0]['message']['content']
        result=json.loads(re.sub(r'^'+'```'+r'(?:json)?\s*|\s*```$','',raw.strip(),flags=re.I))
    except urllib.error.HTTPError as e:raise ValueError(f'{name} HTTP {e.code}，检查密钥、模型、地区和额度') from None
    except Exception:raise ValueError(name+' 请求失败或 JSON 不完整，请检查网络、缩短时长重试') from None
    def valid(v,s):
        t=s['type']
        if t=='object':return isinstance(v,dict) and set(v)==set(s['properties']) and all(valid(v[k],p) for k,p in s['properties'].items())
        if t=='array':return isinstance(v,list) and all(valid(x,s['items']) for x in v)
        if t=='boolean':return type(v)==bool
        if t=='number':return type(v) in (float,int) and math.isfinite(v)
        return isinstance(v,str)
    if not valid(result,schema):raise ValueError('返回结构不合格，原稿已保留，请重试')
    return result
