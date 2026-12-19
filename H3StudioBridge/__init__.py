import time, json, shutil, os
from pathlib import Path
from importlib.util import find_spec

# This package is also discovered by unittest in a standalone Studio checkout.
# Only register routes inside a ComfyUI installation.
if find_spec("folder_paths") is not None:
    from server import PromptServer
    import folder_paths
    from aiohttp import web
    NODE_CLASS_MAPPINGS={}
    WEB_DIRECTORY='./web'
    base=Path(os.getenv('H3_BRIDGE') or Path.home()/'H3StudioBridge')
    routes=PromptServer.instance.routes
    def read(file):
        p=base/file
        return json.loads(p.read_text(encoding='utf8')) if p.exists() else {}
    def local(req):
        if req.remote not in ['127.0.0.1','::1'] or req.host.split(':')[0] not in ('localhost','127.0.0.1'):
            raise web.HTTPForbidden()
    @routes.get('/h3studio/pull')
    async def pull(req):
        local(req)
        msg=read('sync.json')
        if not msg or read('ack.json').get('id')==msg['id'] or time.time()-msg['time']>300: return web.json_response({})
        for name in msg['files']:
            if Path(name).name!=name or ':' in name: raise web.HTTPBadRequest()
            dest=Path(folder_paths.get_input_directory())/name
            if not dest.exists(): shutil.copyfile(base/name,dest)
        return web.json_response(msg,headers={'Cache-Control':'no-store'})
    @routes.post('/h3studio/ack')
    async def ack(req):
        local(req)
        if req.headers.get('Origin') not in [None,'http://'+req.host,'https://'+req.host]: raise web.HTTPForbidden()
        d=await req.json()
        if d['id']!=read('sync.json').get('id'): raise web.HTTPConflict()
        p=base/'ack.tmp'
        p.write_text(json.dumps(dict(id=d['id'],state=d['state'][:300])),encoding='utf8')
        os.replace(p,base/'ack.json')
        return web.json_response(True)
