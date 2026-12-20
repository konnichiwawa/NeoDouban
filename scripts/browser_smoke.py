"""Optional browser acceptance test against a disposable local demo DB only."""
import os,sys
if os.getenv("ALLOW_BROWSER_DEMO")!="1":
    raise SystemExit("Run only against a disposable demo database; set ALLOW_BROWSER_DEMO=1 explicitly.")
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'results/screenshots';out.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or None,headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1280,'height':900})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    base='http://127.0.0.1:5000'
    page.goto(base);page.get_by_role('heading',name='电影',exact=True).wait_for()
    page.get_by_text('肖申克的救赎',exact=True).wait_for()
    page.screenshot(path=str(out/'01_movie_list.png'),full_page=True)
    page.get_by_role('link',name='注册',exact=True).click()
    page.locator('input[name=username]').fill('browser_demo')
    page.locator('input[name=nickname]').fill('浏览器测试账号')
    page.locator('input[name=password]').fill('DemoBrowser123!')
    page.get_by_role('button',name='注册账号').click()
    page.get_by_role('heading',name='登录',exact=True).wait_for()
    page.locator('input[name=username]').fill('browser_demo')
    page.locator('input[name=password]').fill('DemoBrowser123!')
    page.get_by_role('button',name='登录',exact=True).click()
    page.get_by_text('你好，浏览器测试账号').wait_for()
    page.get_by_text('肖申克的救赎',exact=True).click()
    page.locator('select[name=stars]').select_option('5')
    page.get_by_role('button',name='保存评分').click()
    page.get_by_text('站内评分 5.00 / 5（1 人）',exact=True).wait_for()
    page.locator('textarea[name=content]').fill('本地浏览器功能验证用短评，不是豆瓣采集内容。')
    page.get_by_role('button',name='保存短评').click()
    page.get_by_text('本地浏览器功能验证用短评，不是豆瓣采集内容。',exact=True).first.wait_for()
    page.screenshot(path=str(out/'02_movie_detail.png'),full_page=True)
    page.get_by_role('link',name='榜单').click()
    page.get_by_role('heading',name='高分榜单').wait_for()
    page.screenshot(path=str(out/'03_ranking.png'),full_page=True)
    assert not errors,errors
    print('PASS: browser movie list, register, login, rating, review, ranking; no JS page errors')
    browser.close()
