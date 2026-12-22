"""CLI to browser handoff without publishing, local browser only."""
import os,sys,json,subprocess,unittest.mock as mock
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(root/'browsers'))
from patchright.sync_api import sync_playwright
import manager as m
import engine as e

with mock.patch.object(m.webbrowser,'open') as browser, mock.patch.object(sys,'argv',['manager.py','open']):
    m.main()
    browser.assert_called_once_with(m.ORIGIN)
code,out=e.call([str(e.PY),str(root/'manager.py'),'plan',str(root/'work/plan.json')])
assert code==0
info=json.loads(out)
assert info['issues'] and info['review'].startswith(m.ORIGIN+'/#review/')
with sync_playwright() as p:
    b=p.chromium.launch(channel='chromium',headless=True)
    page=b.new_page(viewport={'width':1240,'height':900})
    page.set_default_timeout(10000)
    page.goto(info['review'])
    page.locator('dialog').wait_for()
    assert '不同的标题' in page.locator('#details').inner_text()
    page.locator('#back').click()
    assert page.locator('#title').input_value()=='演示文稿'
    assert page.locator('.target input:checked').count()==2
    assert page.locator('[data-key="1"][data-field="title"]').input_value()=='不同的标题'
    page.locator('#preview').click()
    page.locator('dialog').wait_for()
    assert '不同的标题' in page.locator('#details').inner_text()
    assert page.locator('#send').inner_text()=='前往账号管理'
    page.locator('#send').click()
    assert page.locator('#accounts').is_visible()
    b.close()
print('Launcher target, ticket, per-site edits, recheck, no-login guard passed')
