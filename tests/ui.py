"""Exercise the installed UI against loopback. Never log in or execute submission."""
import os
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH',str(root/'browsers'))
from patchright.sync_api import sync_playwright
errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel='chromium',headless=True)
    page=b.new_page(viewport={'width':1400,'height':980},device_scale_factor=1)
    page.set_default_timeout(5000)
    page.on('pageerror',lambda ex:errors.append(str(ex)))
    page.on('console',lambda msg:errors.append(msg.text) if msg.type=='error' else None)
    page.goto('http://127.0.0.1:19276/')
    page.locator('.target').first.wait_for()
    page.screenshot(path=str(root/'work/ui.png'),full_page=True)
    assert page.locator('.target').count()==5
    page.locator('[data-platform=douyin]').check()
    page.locator('[data-platform=bilibili]').check()
    assert page.locator('#tid').is_visible()
    page.locator('#manual').click()
    page.locator('#path').fill(str(root/'vendor/sau/videos/demo.mp4'))
    page.locator('#title').fill('本地验证')
    page.locator('#body').fill('不上传')
    page.locator('#tags').fill('本地,检查')
    page.locator('#tid').fill('1')
    page.locator('summary').first.click()
    page.locator('[data-field=title]').first.fill('只改这一份')
    page.locator('#preview').click()
    page.locator('dialog').wait_for()
    assert '只改这一份' in page.locator('#details').inner_text()
    assert '未登录' in page.locator('#details').inner_text()
    page.locator('#back').click()
    page.locator('[data-kind=note]').click()
    assert page.locator('.target').count()==3
    page.locator('[data-kind=article]').click()
    page.locator('#manual').click()
    page.locator('#path').fill(str(root/'work/sample.md'))
    page.locator('#title').fill('文章预检')
    page.locator('[data-platform=juejin]').check()
    page.locator('[data-platform=zhihu]').check()
    page.locator('#preview').click()
    page.locator('dialog').wait_for(timeout=18000)
    assert '草稿' in page.locator('#details').inner_text() and '待' not in page.locator('#send').inner_text()
    page.locator('#back').click()
    page.locator('[data-page=accounts]').click()
    assert page.locator('.account').count()==10
    page.screenshot(path=str(root/'work/accounts.png'),full_page=True)
    page.locator('[data-page=history]').click()
    assert page.locator('#jobs').is_visible()
    page.locator('[data-page=compose]').click()
    page.locator('[data-kind=video]').click()
    assert page.locator('#title').input_value()=='本地验证'
    for w in [368,760,1024,1440]:
        page.set_viewport_size(dict(width=w,height=900))
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    b.close()
print('UI checked, console errors:',errors)
assert not errors
