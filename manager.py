"""Single-user local web UI and CLI for the project Skill."""
import argparse, json, os, secrets, subprocess as sp, sys, threading, time, webbrowser, http.client
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import engine as e
from engine import ROOT,DATA,Problem,require

PORT=19276
HOST=f'127.0.0.1:{PORT}'
ORIGIN='http://'+HOST
SESSION=secrets.token_hex(24)
lock=threading.RLock()
work_lock=threading.Lock()
HISTORY=DATA/'activity.json'
DRAFT=DATA/'draft.json'
CHECKS=DATA/'checked.json'
tickets={}
stop_after=threading.Event()
busy=None
closing=False
def read(path,default):
    return json.loads(path.read_text('utf-8-sig')) if path.exists() else default
def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf-8')
    temp.replace(path)
def now(): return time.strftime('%m-%d %H:%M')
def recover():
    with lock:
        rows=read(HISTORY,[])
        for row in rows:
            if row.get('running'):
                row['running']=False
                for r in row['items']:
                    if r['result']=='进行中': r['result']='意外中断，请先查平台'
                    elif r['result']=='排队中': r['result']='未执行'
        if rows: write(HISTORY,rows)

def state():
    with lock:
        return dict(names=e.NAMES,types=e.TYPES,accounts={p:e.aliases(p) for p in e.VIDEO},
                    paired=(e.CONFIG/'config.json').is_file(),checks=read(CHECKS,{}),
                    history=read(HISTORY,[]),busy=busy,draft=DRAFT.exists(),
                    installed=e.CHROME.exists() and (e.EXT/'manifest.json').exists() and Path(e.CLI[1]).exists() and e.PY.exists())
def label(t):
    return e.NAMES[t['platform']]+' · '+(t.get('identity') or ('文章浏览器' if t['account']=='article' else t['account']))
def prepare(raw):
    plan=e.normalize(raw)
    e.local_check(plan)
    problems=[]
    with lock:
        statuses=read(CHECKS,{})
        for t in plan['targets']:
            p=t['platform']; a=t['account']
            if plan['kind']=='article':
                cached=statuses.get('article/'+p,{})
                if (e.CONFIG/'config.json').exists() and time.time()-cached.get('ts',0)<3600 and cached.get('ok') and cached.get('binding'):
                    t['identity']=cached['user']
                    t['binding']=cached['binding']
                else: problems.append(e.NAMES[p]+' 尚未检查，请在账号管理登录并检查。')
            else:
                f=e.cookie(p,a)
                if f.is_file() and f.stat().st_size:
                    t['session']=f.stat().st_mtime_ns
                else: problems.append(label(t)+' 尚未登录。')
        key=secrets.token_hex(10)
        prior=[row for row in read(HISTORY,[]) if row['kind']==plan['kind'] and any(
          i['label']==label(t) and i.get('title')==t['title'] for i in row['items'] for t in plan['targets'])]
        res=dict(ticket=key,kind=plan['kind'],files=[x['path'] for x in plan['files']],
                 inline=[x['path'] for x in plan['inline']],
                 cover=(plan['cover'] or {}).get('path',''),targets=[dict(label=label(t),title=t['title'],
                 platform=t['platform'],account=t['account'],body=t['body'],tags=t['tags'],tid=t['tid']) for t in plan['targets']],
                 issues=problems,repeat=bool(prior))
        for k in list(tickets):
            if tickets[k][0]<time.time(): tickets.pop(k)
        if len(tickets)>40: tickets.pop(next(iter(tickets)))
        tickets[key]=(time.time()+900,plan,res)
        return res

def get_ticket(id):
    require(id in tickets and tickets[id][0]>time.time(),'确认单已过期或已使用，请重新预检。')
    return tickets[id]

def record_check(key,ok,user='',binding=None):
    with lock:
        allchecks=read(CHECKS,{})
        allchecks[key]=dict(ok=ok,user=user,ts=time.time(),at=now(),binding=binding)
        write(CHECKS,allchecks)
def start(kind,items,execute):
    global busy
    require(not closing,'正在退出。')
    require(work_lock.acquire(False),'任务正在执行，请稍后再试。')
    stop_after.clear()
    job=dict(id=secrets.token_hex(6),at=now(),kind=kind,items=items,running=True)
    busy=job['id']
    def save():
        with lock:
            rows=[r for r in read(HISTORY,[]) if r['id']!=job['id']]
            write(HISTORY,[job]+rows[:149])
    def process():
        global busy
        try:
            for i,x in enumerate(items):
                if stop_after.is_set():
                    x['result']='未执行'
                    continue
                x['result']='进行中';save()
                try: x['result']=execute(i)
                except Problem as err: x['result']=str(err)
                except sp.TimeoutExpired: x['result']='已超时，请在平台核实'
                except Exception: x['result']='执行中断，请核对文件和平台后台'
                save()
            job['running']=False
            save()
        finally:
            busy=None
            work_lock.release()
    try:
        for x in items: x['result']='排队中'
        save()
        threading.Thread(target=process,daemon=True).start()
    except Exception:
        busy=None
        work_lock.release()
        raise
    return dict(job=job['id'])
def dispatch(key,confirm,repeat=False):
    with lock:
        _,plan,res=get_ticket(key)
        require(confirm==('draft' if plan['kind']=='article' else 'publish'),'操作不匹配')
        require(not res['issues'],'请先配置所有目标账号，再重新预检。')
        duplicate=any(row['kind']==plan['kind'] and any(
          i['label']==label(t) and i.get('title')==t['title'] for i in row['items'] for t in plan['targets'])
          for row in read(HISTORY,[]))
        require(not duplicate or (repeat is True and res['repeat']),'有同名历史，请核对后台后重新预检并确认。')
        e.unchanged(plan)
        result=start(plan['kind'],[dict(label=label(t),title=t['title']) for t in plan['targets']],
                     lambda i:e.submit(plan,plan['targets'][i]))
        tickets.pop(key)
        return result
def account_task(q):
    p=q.get('platform'); a=q.get('account','main'); action=q.get('action'); art=q.get('article') is True
    require(action in ('login','check','pair','open'),'无效操作')
    if action=='pair':
        return start('account',[dict(label='文章浏览器',title='配对扩展')],lambda _:e.pair())
    if action=='open':
        e.open_article()
        return dict(opened=True)
    require(p in (e.SITES if art else e.VIDEO),'平台不支持')
    if art and action=='login':
        e.open_article(p)
        record_check('article/'+p,False)
        return dict(opened=True)
    if not art:
        f=e.cookie(p,a)
        if action=='login' and f.exists(): raise Problem('此别名已有会话。请先检查，过期时可使用新别名登录。')
    key='article/'+p if art else p+'/'+a
    def execute(i):
        record_check(key,False)
        identity,binding=e.verify_article(p) if art else (e.account(p,a,action),None)
        record_check(key,True,identity,binding)
        return '登录有效 · '+identity if art else identity
    return start('account',[dict(label=e.NAMES[p]+(' · 文章' if art else ' · '+a),
                 title=('登录' if action=='login' else '检查登录'))],execute)

def choose(kind):
    require(kind in e.FORMATS,'未知文件类型')
    code,out=e.call([str(e.PY),str(ROOT/'picker.py'),kind],600)
    require(code==0,'系统选取窗口启动失败，请粘贴完整文件路径。')
    return dict(files=json.loads(out))
def route(cmd,q):
    if cmd=='state': return state()
    if cmd=='account': return account_task(q)
    if cmd=='pick': return choose(q.get('kind'))
    if cmd=='prepare': return prepare(q)
    if cmd=='ticket':
        with lock: return get_ticket(q['ticket'])[2]
    if cmd=='submit': return dispatch(q['ticket'],q.get('confirm'),q.get('repeat'))
    if cmd=='stop':
        with lock:
            require(busy and q.get('id')==busy,'任务已结束。')
            stop_after.set()
            return dict(stopped=True)
    if cmd=='save':
        with lock: write(DRAFT,q)
        return dict(saved=True)
    if cmd=='load':
        with lock: return read(DRAFT,{})
    raise Problem('无效请求')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def send(self,status,content,mime='application/json'):
        if isinstance(content,dict): content=json.dumps(content,ensure_ascii=False)
        if isinstance(content,str): content=content.encode('utf8')
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(content)))
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'; img-src 'self' data:")
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.end_headers()
        self.wfile.write(content)
    def do_GET(self):
        url=urlsplit(self.path).path
        if self.headers.get('Host')!=HOST: return self.send(403,{})
        if url=='/health':return self.send(200,dict(app='social-publish-local'))
        mime={'/':'text/html','/main.js':'application/javascript','/style.css':'text/css','/mark.svg':'image/svg+xml'}
        if url not in mime:return self.send(404,{})
        data=(ROOT/'web'/('index.html' if url=='/' else url[1:])).read_text('utf8')
        self.send(200,data.replace('__SESSION__',SESSION),mime[url])
    def do_POST(self):
        global closing
        if (self.headers.get('Host')!=HOST or self.headers.get('Origin')!=ORIGIN or
            self.headers.get('X-Publisher')!=SESSION or self.headers.get_content_type()!='application/json'):
            return self.send(403,dict(error='页面已失效，请刷新后重试。'))
        try:
            size=int(self.headers.get('Content-Length',-1))
            require(0<=size<=512000,'请求大小异常')
            payload=json.loads(self.rfile.read(size))
            require(isinstance(payload,dict),'请求格式错误')
            if self.path=='/api/exit':
                with lock:
                    require(not busy and work_lock.acquire(False),'任务正在执行，暂不能退出。')
                    closing=True
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                result={'stopped':True}
            else: result=route(self.path.removeprefix('/api/'),payload)
        except Problem as err: return self.send(400,dict(error=str(err)))
        except Exception: return self.send(400,dict(error='无法执行，请核对文件、参数及本地环境。'))
        self.send(200,result)

def request(cmd=None,q=None):
    h=http.client.HTTPConnection('127.0.0.1',PORT,timeout=120)
    try:
        h.request('GET','/')
        data=h.getresponse().read().decode()
        token=data.split('name="session" content="',1)[1].split('"',1)[0]
        if not cmd: return True
        h.request('POST','/api/'+cmd,json.dumps(q or {}).encode(),{'Origin':ORIGIN,'X-Publisher':token,'Content-Type':'application/json'})
        obj=json.loads(h.getresponse().read())
        if 'error' in obj:raise Problem(obj['error'])
        return obj
    finally: h.close()
def launch():
    try:
        if request():return
    except (OSError,http.client.HTTPException): pass
    sp.Popen([str(e.PY.with_name('pythonw.exe')),str(ROOT/'manager.py'),'serve'],env=e.env(),cwd=ROOT,
             creationflags=e.HIDE,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    for _ in range(60):
        time.sleep(.25)
        try:
            if request(): return
        except OSError: pass
    raise Problem('本地服务未能启动，请检查 19276 端口。')
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',nargs='?',default='open',choices=['open','serve','status','plan','send','show','history','stop'])
    parser.add_argument('value',nargs='?')
    parser.add_argument('--confirm',choices=['draft','publish'])
    parser.add_argument('--repeat',action='store_true')
    parser.add_argument('--open',action='store_true')
    opts=parser.parse_args()
    if opts.action=='serve':
        with ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as server:
            recover()
            server.serve_forever()
        return
    if opts.action=='stop':
        try: request('exit')
        except ConnectionRefusedError: pass
        return
    launch()
    if opts.action=='open':
        webbrowser.open(ORIGIN)
        return
    if opts.action=='plan':
        require(opts.value,'请提供 UTF-8 JSON 计划文件。')
        raw=json.loads(Path(opts.value).read_text('utf-8-sig'))
        obj=request('prepare',raw)
        obj['review']=ORIGIN+'/#review/'+obj['ticket']
        if opts.open:webbrowser.open(obj['review'])
    elif opts.action=='show':obj=request('ticket',dict(ticket=opts.value))
    elif opts.action=='send':obj=request('submit',dict(ticket=opts.value,confirm=opts.confirm,repeat=opts.repeat))
    else:
        obj=request('state')
        rows=obj.pop('history')
        if opts.action=='history':obj={'jobs':[i for i in rows if not opts.value or i['id']==opts.value][:6]}
    print(json.dumps(obj,ensure_ascii=False))
if __name__=='__main__':
    try:main()
    except Problem as ex:
        print(str(ex),file=sys.stderr)
        sys.exit(2)
