"""Pinned Studio model packs. No remote code and no change to ComfyUI's global settings."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import http.client
import json
import os
import re
import shutil
import threading
import time
import urllib.parse
import urllib.request
import uuid
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
CAT = json.loads((ROOT / 'models.json').read_text(encoding='utf-8'))
FILES, PACKS = CAT['files'], CAT['packs']
GIB = 1024**3
CHUNK = 2**20
HOSTS = {'hf': 'huggingface.co', 'mirror': 'hf-mirror.com'}
ALIASES = {'diffusion_models': ['unet'], 'text_encoders': ['clip']}
CATEGORIES = sorted({e['path'].split('/')[0] for e in FILES.values()})
SPLIT = 'ComfyUI-H3Split'


def destinations(core):
    choices = {'comfy': core / 'models'}
    if os.name == 'nt':
        for letter in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
            drive = Path(letter + ':\\')
            if ctypes.windll.kernel32.GetDriveTypeW(str(drive)) == 3:
                choices[letter] = drive / 'H3-Studio-Models'
    return choices


def path_config(home):
    return home / 'studio-model-paths.yaml'


def registered(home):
    f = path_config(home)
    if not f.exists():
        return []
    return [Path(x['base_path']) for x in json.loads(f.read_text('utf-8')).values()]


def register(home, dest):
    paths = [dest] + [p for p in registered(home) if p != dest]
    obj = {f'h3_library_{i}': {'base_path': str(p), **{c: c for c in CATEGORIES}}
           for i, p in enumerate(paths)}
    tmp = path_config(home).with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')
    tmp.replace(path_config(home))


def extra_args(home):
    f = path_config(home)
    return ['--extra-model-paths-config', str(f)] if f.is_file() else []


def candidates(core, home, entry, dest=None):
    category, sub = entry['path'].split('/', 1)
    for cat in [category, *ALIASES.get(category, [])]:
        yield core / 'models' / cat / sub
    for root in registered(home):
        yield root / entry['path']
    if dest is not None:
        yield dest / entry['path']


def locate(core, home, entry, dest=None):
    return next((p for p in candidates(core, home, entry, dest) if p.is_file()), None)


def installed(core, home, name):
    e = next((e for e in FILES.values() if e['path'].split('/', 1)[1] == name), None)
    if not e:
        return False
    p = locate(core, home, e)
    return bool(p and p.stat().st_size == e['size'])


def disk_info(core, home):
    rows = []
    for key, path in destinations(core).items():
        try:
            ancestor = next(p for p in (path, *path.parents) if p.exists())
            if not ancestor.is_dir():
                continue
            free = shutil.disk_usage(ancestor).free
        except (StopIteration, OSError):
            continue
        rows.append(dict(key=key, path=str(path), free=free))
    rows.sort(key=lambda d: d['free'], reverse=True)
    roots = registered(home)
    previous = next((d for d in rows if roots and Path(d['path']) == roots[0]), None)
    system = os.getenv('SystemDrive', 'C:').upper()
    best = previous or next((d for d in rows if d['key']!='comfy' and d['key']+':' != system), rows[0])
    return dict(drives=rows, default=best['key'], packs=PACKS, core=str(core),
                config=str(path_config(home)), configured=(core / 'main.py').is_file())


def part_file(target, entry):
    return target.with_name(target.name + '.' + entry['sha256'][:12] + '.part')


def plan(core, home, name, drive):
    if name not in PACKS or drive not in destinations(core):
        raise ValueError('请选择可用的盘符及模型组。')
    dest = destinations(core)[drive]
    items = []
    for k in PACKS[name]['files']:
        e = FILES[k]
        p = locate(core, home, e, dest)
        target = dest / e['path']
        if not target.resolve().is_relative_to(dest.resolve()):
            raise ValueError('模型子目录指向其他位置，请检查目录链接。')
        part = part_file(target, e)
        prev = part.stat().st_size if part.is_file() else 0
        conflict = bool(p and p.stat().st_size != e['size'])
        items.append(dict(key=k, path=str(p or target), size=e['size'], existing=bool(p),
                          conflict=conflict, partial=prev if not p else 0,
                          repo=e['repo'], sha256=e['sha256']))
    total = sum(i['size'] for i in items)
    need = sum(i['size']-min(i['size'],i['partial']) for i in items if not i['existing'])
    free = next(d['free'] for d in disk_info(core, home)['drives'] if d['key']==drive)
    return dict(items=items, total=total, need=need, free=free, path=str(dest),
                enough=not need or free >= need+5*GIB,
                split=(core/'custom_nodes'/SPLIT/'__init__.py').is_file(),
                needsSplit=name in ('h3', 'ref'))


class Paused(Exception):
    pass


def verify(p, entry, notify, stop):
    sha = hashlib.sha256()
    with p.open('rb') as f:
        while buf := f.read(4*CHUNK):
            if stop.is_set():
                raise Paused
            sha.update(buf)
            notify('校验', f.tell())
    return sha.hexdigest() == entry['sha256']


def stream(url, part, length, notify, stop):
    offset = part.stat().st_size if part.exists() else 0
    if offset == length:
        return
    if offset > length:
        raise ValueError('临时文件长度异常，请检查 ' + str(part))
    headers = {'Accept-Encoding':'identity','User-Agent':'H3-Studio/3.1'}
    if offset:
        headers['Range'] = f'bytes={offset}-'
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as r:
        if not r.geturl().startswith('https://'):
            raise ValueError('下载需要 HTTPS。')
        if r.status == 206:
            m = re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',r.headers.get('Content-Range',''))
            if not m or int(m[1])!=offset or int(m[3])!=length or int(m[2])!=length-1:
                raise ValueError('下载源的分段响应与模型大小不匹配。')
        elif r.status != 200 or offset:
            raise ValueError('该源不支持断点续传。请更换下载源后继续。')
        if 'Content-Length' in r.headers and int(r.headers['Content-Length']) != length-offset:
            raise ValueError('文件大小不匹配，请检查网络或更换下载源。')
        with part.open('ab' if offset else 'wb') as f:
            while offset < length:
                if stop.is_set():
                    raise Paused
                chunk = r.read(min(CHUNK, length-offset))
                if not chunk:
                    raise OSError('连接提前中断')
                f.write(chunk)
                offset += len(chunk)
                notify('下载', offset)


def fetch(entry, target, source, notify, stop):
    part = part_file(target, entry)
    target.parent.mkdir(parents=True, exist_ok=True)
    if part.is_symlink() or target.is_symlink():
        raise ValueError('目标文件是符号链接，请检查路径。')
    hosts = ['hf','mirror','hf'] if source=='auto' else [source]*3
    for i, key in enumerate(hosts):
        if stop.is_set():
            raise Paused
        url = ('https://' + HOSTS[key] + '/' + entry['repo'] + '/resolve/' +
               entry['revision'] + '/' + urllib.parse.quote(entry['file'], safe='/'))
        try:
            notify('连接 ' + HOSTS[key],part.stat().st_size if part.is_file() else 0)
            stream(url, part, entry['size'],notify,stop)
            break
        except (OSError, ValueError, EOFError, http.client.HTTPException) as exc:
            if i==len(hosts)-1:
                raise RuntimeError(f"下载失败，已保留断点。{type(exc).__name__} "
                                   f"{getattr(exc,'code','')}，请检查连接、磁盘或更换来源。") from exc
            if stop.wait(1+i):
                raise Paused
    if not verify(part, entry, notify, stop):
        bad = part.with_name(part.name+'.bad-'+uuid.uuid4().hex[:8])
        part.rename(bad)
        raise ValueError('SHA-256 不符，已隔离临时文件，请重新下载。' + str(bad))
    if target.exists():
        raise FileExistsError('下载期间出现同名文件，已保留两个版本。')
    if os.name == 'nt':
        part.rename(target)  # Windows rename refuses an existing destination
    else:
        os.link(part, target)
        part.unlink()

@contextmanager
def exclusive(directory):
    directory.mkdir(parents=True,exist_ok=True)
    with (directory/'.h3-download.lock').open('a+b') as lock:
        lock.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError('另一个窗口正在处理这个模型库，请稍后重试。') from e
        yield


def install_split(core):
    dest=core/'custom_nodes'/SPLIT
    if (dest/'__init__.py').is_file():
        return
    source=ROOT/'nodes'/SPLIT/'__init__.py'
    if not source.is_file():
        raise FileNotFoundError('缺少随软件分发的 H3Split，请重新解压。')
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/'__init__.py').open('xb') as f:
        f.write(source.read_bytes())


def run(core, home, name, drive, source, notify, stop):
    if source not in (*HOSTS, 'auto') or name not in PACKS or drive not in destinations(core):
        raise ValueError('未知的模型组、磁盘或下载源。')
    if not (core/'main.py').is_file():
        raise ValueError('先运行 Install-H3Studio.cmd 选择 ComfyUI 目录。')
    dest=destinations(core)[drive]
    with exclusive(home), exclusive(dest):
        todo=plan(core,home,name,drive)
        if not todo['enough']:
            raise ValueError('磁盘空间不足，请保留至少 5 GiB 余量或换盘。')
        for item in todo['items']:
            if item['conflict']:
                raise ValueError('已有文件大小不符，不会覆盖。请核对 '+item['path'])
        for i,item in enumerate(todo['items'],1):
            entry=FILES[item['key']]
            target=Path(item['path'])
            def report(phase,amount):
                notify(dict(phase=phase,index=i,count=len(todo['items']),file=target.name,
                            current=amount,size=entry['size']))
            if stop.is_set():
                raise Paused
            if item['existing']:
                if not verify(target,entry,report,stop):
                    raise ValueError('已有文件校验不符，原文件已保留。请检查 '+str(target))
            else:
                fetch(entry,target,source,report,stop)
        if todo['needsSplit']:
            install_split(core)
        if drive!='comfy':
            register(home,dest)
        return todo


def cli():
    from engine import CORE, HOME
    ap=argparse.ArgumentParser(description='H3 Studio 模型下载与校验')
    ap.add_argument('--pack',choices=list(PACKS),default='h3')
    ap.add_argument('--drive',help='例如 H、F 或 comfy')
    ap.add_argument('--source',choices=['auto','hf','mirror'],default='auto')
    ap.add_argument('--plan',action='store_true')
    ap.add_argument('--yes',action='store_true',help='已阅读模型许可并确认下载')
    args=ap.parse_args()
    info=disk_info(CORE,HOME)
    print('ComfyUI',CORE)
    for d in info['drives']:
        print(d['key'], d['path'],round(d['free']/GIB,1),'GiB 可用')
    drive=args.drive or info['default']
    if not args.drive and not args.yes and not args.plan:
        drive=input(f'请选择盘符，回车建议 {drive} 盘 > ').strip() or drive
    drive=drive.upper().rstrip(':') if drive.lower()!='comfy' else 'comfy'
    todo=plan(CORE,HOME,args.pack,drive)
    for e in todo['items']:
        print('有冲突' if e['conflict'] else '待校验' if e['existing'] else '待下载',e['path'])
    print(PACKS[args.pack]['title'],f"还需 {todo['need']/GIB:.2f} GiB")
    print('许可与来源见 docs/models.md。自动源先访问 Hugging Face，失败时尝试 hf-mirror.com。')
    if todo['needsSplit'] and not todo['split']:
        print('将把随包的 H3Split 节点装到 ComfyUI/custom_nodes。')
    if args.plan or (not args.yes and input('已确认许可和下载位置？输入 Y 开始 > ').strip().lower()!='y'):
        return
    last=0
    def report(e):
        nonlocal last
        if time.monotonic()-last>.5 or e['current']==e['size']:
            print(f"\r{e['index']}/{e['count']} {e['phase']} {e['file']}  {e['current']/e['size']:.1%}  ",end='',flush=True)
            last=time.monotonic()
    run(CORE, HOME,args.pack,drive,args.source,report,threading.Event())
    print('\n模型校验完成。请回到 Studio 点击「重新检查」。')


if __name__=='__main__':
    try:
        cli()
    except KeyboardInterrupt:
        print('\n暂停。下次选同一盘继续。')
        raise SystemExit(130)
    except Exception as e:
        print('\n',e)
        raise SystemExit(1)