"""Adapters for the local publisher. All paths are absolute. Raw tool output stays private."""
import json, os, re, shutil, subprocess as sp, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SAU = ROOT/'vendor/sau'
WS = ROOT/'vendor/ws/packages'
DATA = ROOT/'data'
PROFILE = DATA/'article-browser'
CONFIG = DATA/'ws'
EXT = WS/'extension/dist'
CHROME = ROOT/'browsers/chromium-1208/chrome-win64/chrome.exe'
NODE = shutil.which('node') or r'C:\Program Files\nodejs\node.exe'
PY = ROOT/'.venv/Scripts/python.exe'
CLI = [NODE, str(WS/'cli/dist/index.js'), '--timeout','75000']
HIDE = sp.CREATE_NO_WINDOW
VIDEO = ['douyin','xiaohongshu','bilibili','kuaishou','tencent']
NOTES = ['douyin','xiaohongshu','kuaishou']
SITES = {'weixin':'https://mp.weixin.qq.com/', 'zhihu':'https://www.zhihu.com/creator',
         'juejin':'https://juejin.cn/creator','csdn':'https://mp.csdn.net/',
         'bilibili':'https://member.bilibili.com/'}
TYPES = {'video':VIDEO,'note':NOTES,'article':list(SITES)}
NAMES = dict(douyin='抖音',xiaohongshu='小红书',kuaishou='快手',tencent='微信视频号',
             bilibili='哔哩哔哩',weixin='微信公众号',zhihu='知乎',juejin='掘金',csdn='CSDN')
IMG = {'.jpg','.jpeg','.png','.webp'}
FORMATS = {'video':{'.mp4','.mov','.m4v','.webm','.mkv'},'article':{'.md','.markdown','.html','.htm'},
           'note':IMG,'cover':IMG}
class Problem(Exception): pass

def require(test, message):
    if not test: raise Problem(message)

def env():
    for d in (DATA, DATA/'home', ROOT/'work/tmp'):
        d.mkdir(parents=True, exist_ok=True)
    e = os.environ.copy()
    for k in ('WECHATSYNC_TOKEN','MCP_TOKEN','SYNC_WS_PORT','PYTHONPATH','NODE_OPTIONS'):
        e.pop(k,None)
    e.update(PYTHONUTF8='1',PYTHONIOENCODING='utf-8',PYTHONDONTWRITEBYTECODE='1',
             TEMP=str(ROOT/'work/tmp'),TMP=str(ROOT/'work/tmp'),WECHATSYNC_CONFIG_DIR=str(CONFIG),
             PLAYWRIGHT_BROWSERS_PATH=str(ROOT/'browsers'),USERPROFILE=str(DATA/'home'),
             HOME=str(DATA/'home'),XDG_CACHE_HOME=str(ROOT/'work'))
    return e

def call(cmd, seconds=150, interactive=False):
    opts = dict(env=env(),cwd=DATA,timeout=seconds)
    if interactive:
        return sp.run(cmd,creationflags=sp.CREATE_NEW_CONSOLE,**opts).returncode,''
    r=sp.run(cmd,stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL,
             creationflags=HIDE,encoding='utf8',errors='replace',**opts)
    return r.returncode,r.stdout.strip()

def ws(args,seconds=150):
    code,out=call(CLI+args+['--json'],seconds)
    try: return json.loads(out)
    except ValueError: raise Problem('同步助手未返回有效回执，请在创作后台检查。')

def cookie(p,a):
    require(p in VIDEO and isinstance(a,str) and re.fullmatch(r'[\w-]{1,32}',a),'账号别名限 1–32 位汉字、字母、数字、短横线或下划线。')
    return SAU/'cookies'/f'{p}_{a}.json'

def aliases(p):
    return sorted([f.stem[len(p)+1:] for f in (SAU/'cookies').glob(p+'_*.json')
                   if f.is_file() and f.stat().st_size and re.fullmatch(r'[\w-]{1,32}',f.stem[len(p)+1:])])

def open_article(p=None,link=None):
    require(p is None or p in SITES,'文章平台不存在')
    url=link or SITES.get(p,'about:blank')
    sp.Popen([str(CHROME),'--user-data-dir='+str(PROFILE),'--disable-extensions-except='+str(EXT),
              '--load-extension='+str(EXT),'--no-first-run','--no-default-browser-check',
              '--disable-background-networking',url],env=env(),cwd=DATA,stdin=sp.DEVNULL,
             stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=HIDE)

def pair():
    proc=sp.Popen([NODE,str(ROOT/'pair.mjs')],env=env(),cwd=ROOT,stdout=sp.PIPE,
                  stderr=sp.DEVNULL,creationflags=HIDE,text=True)
    try:
        url=proc.stdout.readline().strip()
        require(re.fullmatch(r'http://127\.0\.0\.1:\d+/pair\?nonce=[\w-]+',url),'无法打开配对页')
        open_article(link=url)
        require(proc.wait(140)==0,'配对未完成，请重试。')
        return '已配对'
    finally:
        if proc.poll() is None: proc.terminate()

def verify_article(p):
    require((CONFIG/'config.json').exists(),'请先配对文章浏览器。')
    d=ws(['auth',p,'--refresh'])
    require('isAuthenticated' in d,'扩展连接失败，请打开专用浏览器，必要时重新配对。')
    require(d.get('isAuthenticated') is True,'未确认登录，请在专用浏览器登录后重试。')
    name=str(d.get('username') or d.get('userId') or '')[:80]
    require(name,'未能识别平台身份，请到专用浏览器确认账号。')
    return name,hashlib.sha256(str(d.get('userId') or name).encode()).hexdigest()

def sau(p,action,a):
    cookie(p,a)
    return [str(PY),'-m','sau_cli',p,action,'--account',a]+(['--headed'] if p!='bilibili' and action!='check' else [])

def account(p,a,action):
    f=cookie(p,a)
    if action=='check': require(f.is_file(),'尚未保存登录，请先登录。')
    code,_=call(sau(p,action,a),450,p=='bilibili' and action=='login')
    require(code==0 and f.is_file(),'未确认登录，请完成验证后重新检查。')
    return '登录已保存' if action=='login' else '登录有效'

def fileinfo(raw,kind):
    require(isinstance(raw,str) and re.match(r'^[a-zA-Z]:[\\/]',raw) and ':' not in raw[2:],'请选择本机文件或粘贴盘符开头的完整路径。')
    path=Path(raw).resolve()
    require(path.is_file() and path.suffix.lower() in FORMATS[kind],f'文件不存在或类型不符 · {path.name}')
    require(not any(path.is_relative_to(x.resolve()) for x in [PROFILE, CONFIG,SAU/'cookies',DATA/'home']),'不能使用浏览器或账号数据。')
    st=path.stat()
    require(st.st_size>0,'文件为空')
    return dict(path=str(path),size=st.st_size,mtime=st.st_mtime_ns)

def field(x,n):
    require(isinstance(x,str) and len(x)<=n and '\0' not in x,'文案过长或格式不正确')
    return x.strip()

def article_images(path):
    src=Path(path)
    doc=src.read_text('utf-8-sig')
    refs = re.findall(r'!\[[^\]]*\]\(([^)]+)\)',doc)
    refs.extend(re.findall(r"""<img[^>]+src=["']([^"']+)["'][^>]*>""",doc,re.I))
    files=[]
    for ref in dict.fromkeys(r.strip() for r in refs):
        if ref.startswith(('https://','http://','data:')): continue
        require(not ref.startswith(('\\\\','//')),'文章引用了网络共享文件，请改成本地图片。')
        files.append(fileinfo(str(src.parent/ref),'inline'))
    return files

FORMATS['inline']=IMG|{'.gif','.bmp','.svg'}

def normalize(raw):
    kind=raw.get('kind')
    require(kind in TYPES,'请选择作品类型')
    names=raw.get('files',[])
    require(isinstance(names,list) and 1<=len(names)<=50 and (kind=='note' or len(names)==1),'请选择素材文件。视频或文章每次仅选一个。')
    files=[fileinfo(x,kind) for x in names]
    require(len(set(f['path'].lower() for f in files))==len(files),'同一张图片不能重复选择。')
    cover=fileinfo(raw['cover'],'cover') if raw.get('cover') and kind!='note' else None
    targets=raw.get('targets',[])
    require(isinstance(targets,list) and 1<=len(targets)<=20,'请至少选择一个目标。')
    checked=[]; seen=set()
    for item in targets:
        p=item.get('platform')
        require(p in TYPES[kind],'平台不支持该作品类型。')
        a=item.get('account','main') if kind!='article' else 'article'
        if kind!='article': cookie(p,a)
        require((p,a.casefold()) not in seen,'目标重复，请检查账号。')
        seen.add((p,a.casefold()))
        title=field(item.get('title',raw.get('title','')),240)
        body=field(item.get('body',raw.get('body','')),6000) if kind!='article' else ''
        tags=field(item.get('tags',raw.get('tags','')),500) if kind!='article' else ''
        tags=','.join(dict.fromkeys(t.lstrip('#') for t in re.split(r'[,，\s]+',tags) if t.strip('#')))
        require(title and '\n' not in title and '\r' not in title,'请填写单行标题。')
        limit={'weixin':64,'zhihu':100,'juejin':80,'xiaohongshu':20}.get(p,240)
        require(len(title)<=limit,f'{NAMES[p]}标题最多 {limit} 字，可单独改写。')
        if p=='xiaohongshu': require(len(tags.split(','))<=10,'小红书标签最多 10 个。')
        tid=str(raw.get('tid','')).strip() if kind=='video' and p=='bilibili' else ''
        if p=='bilibili' and kind=='video':
            require(re.fullmatch('[1-9][0-9]{0,5}',tid),'B 站视频需要填写分区编号 tid。')
            require(body and tags,'B 站视频请填写简介和标签。')
        checked.append(dict(platform=p,account=a,title=title,body=body,tags=tags,tid=tid))
    inline=article_images(files[0]['path']) if kind=='article' else []
    return dict(kind=kind,files=files,cover=cover,targets=checked,inline=inline)

def command(plan,t):
    p=t['platform']; kind=plan['kind']
    files=[f['path'] for f in plan['files']]
    cover=plan['cover']
    if kind=='article':
        args=['sync',files[0],'-p',p,'--title='+t['title']]
        if cover: args+=['--cover',cover['path']]
        return args
    cmd=sau(p,'upload-'+kind,t['account'])+['--title='+t['title'],'--tags='+t['tags']]
    if kind=='video':
        cmd+=['--file',files[0],'--desc='+t['body']]
        if cover: cmd+=['--thumbnail',cover['path']]
        if t['tid']: cmd+=['--tid',t['tid']]
    else: cmd+=['--note='+t['body'],'--images',*files]
    require(len(sp.list2cmdline(cmd))<31500,'参数过长，请精简文案或路径。')
    return cmd

def unchanged(plan):
    for f in plan['files']+plan['inline']+([plan['cover']] if plan['cover'] else []):
        s=Path(f['path']).stat()
        require((s.st_size,s.st_mtime_ns)==(f['size'],f['mtime']),'素材已变化，请重新核对。')

def local_check(plan):
    for t in plan['targets']:
        cmd=command(plan,t)
        if plan['kind']=='article':
            r=ws(cmd+['--dry-run'],20)
            require(r.get('dryRun') and r.get('validPlatforms')==[t['platform']], '文章本地预检未通过，请核对标题、正文与图片路径。')

def submit(plan,t):
    unchanged(plan)
    cmd=command(plan,t)
    p=t['platform']
    if plan['kind']=='article':
        identity,binding=verify_article(p)
        require(t.get('binding') and binding==t['binding'] and identity==t['identity'],'当前文章账号与预检不一致，请重新核对。')
        unchanged(plan)
        r=ws(cmd,600)
        matches=[i for i in r.get('results',[]) if i.get('platform')==p]
        if len(matches)==1 and matches[0].get('success') and matches[0].get('draftOnly'):
            return '已存草稿'
        return '草稿待核实，请查看平台后台'
    f=cookie(p,t['account'])
    require(f.exists() and t.get('session')==f.stat().st_mtime_ns,'登录状态已变，请重新检查。')
    code,out=call(cmd,3600)
    if code==0 and 'upload submitted:' in out: return '已提交，待平台确认'
    return '未确认提交，请查后台，勿重复发送'
