"""Offline local pairing smoke test. Only use before adding accounts."""
import sys,subprocess as sp,json,os,time
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(root/'browsers'))
import engine as e
from patchright.sync_api import sync_playwright
assert (e.CONFIG/'config.json').is_file()
with sync_playwright() as p:
    c=p.chromium.launch_persistent_context(str(e.PROFILE),executable_path=str(e.CHROME),
        headless=True,args=['--disable-extensions-except='+str(e.EXT),'--load-extension='+str(e.EXT),
        '--disable-background-networking','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1'])
    try:
        worker=c.service_workers[0] if c.service_workers else c.wait_for_event('serviceworker',timeout=15000)
        assert worker.url.startswith('chrome-extension://')
        result=e.ws(['auth','juejin','--refresh'])
        print('Reconnected, unauthenticated adapter replied:',result.get('isAuthenticated') is False)
        assert result.get('isAuthenticated') is False
    finally: c.close()
