"""Actual WebGL points retain hit-testing, crossfilter and Canvas brush editing."""
import shutil
import os
from playwright.sync_api import sync_playwright,expect
expect.set_options(timeout=45000)
BASE='http://127.0.0.1:18080'
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100},color_scheme='dark')
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+os.environ['PRISM_TEST_TOKEN']}))
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.add_init_script("window.gpuUploads={full:0,partial:0};for(const [method,key] of [['bufferData','full'],['bufferSubData','partial']]){const original=WebGLRenderingContext.prototype[method];WebGLRenderingContext.prototype[method]=function(...args){window.gpuUploads[key]++;return original.apply(this,args);};}")
    page.goto(BASE+'/?board='+os.environ['PRISM_TEST_BOARD'],wait_until='networkidle')
    widgets=page.locator('.dashboard-widget');expect(widgets).to_have_count(2)
    first=widgets.nth(0);second=widgets.nth(1)
    chart=first.locator('.chart-canvas');other=second.locator('.chart-canvas')
    first.get_by_role('combobox',name='차트 렌더러',exact=True).select_option('webgl')
    second.get_by_role('combobox',name='차트 렌더러',exact=True).select_option('webgl')
    expect(chart).to_have_attribute('data-renderer','webgl');expect(other).to_have_attribute('data-renderer','webgl')
    page.wait_for_timeout(350)
    chart.scroll_into_view_if_needed()
    def plot_bounds():
        return chart.evaluate('''node=>{const r=node.getBoundingClientRect(),sx=r.width/node.clientWidth,sy=r.height/node.clientHeight;return {left:r.x+75*sx,top:r.y+35*sy,width:(node.clientWidth-105)*sx,height:(node.clientHeight-115)*sy};}''')
    rect=plot_bounds();x=rect['left']+rect['width']/2;y=rect['top']+rect['height']/2
    uploads=page.evaluate('window.gpuUploads.full')
    page.mouse.move(x,y);page.wait_for_timeout(150)
    assert page.evaluate('window.gpuUploads.full')==uploads,'Hover must not upload full geometry'
    assert page.evaluate('window.gpuUploads.partial')>0,'Hover uses a small point-size buffer update'
    page.mouse.click(x,y)
    expect(page.get_by_role('button',name='전체 초기화',exact=True)).to_be_visible()
    expect(chart).to_have_attribute('data-renderer','canvas')
    expect(second.locator('.chart-caption')).to_contain_text('1 / 5,000행')
    page.get_by_role('button',name='전체 초기화',exact=True).click()
    expect(chart).to_have_attribute('data-renderer','webgl');expect(other).to_have_attribute('data-renderer','webgl')
    first.get_by_role('button',name='산점도 범위 선택',exact=True).click()
    expect(chart).to_have_attribute('data-renderer','canvas')
    chart.scroll_into_view_if_needed()
    rect=plot_bounds();left=rect['left'];top=rect['top'];width=rect['width'];height=rect['height']
    page.mouse.move(left+width*.2,top+height*.2);page.mouse.down();page.mouse.move(left+width*.8,top+height*.8,steps=10);page.mouse.up()
    expect(page.get_by_role('button',name='전체 초기화',exact=True)).to_be_visible()
    expect(second.locator('.chart-caption')).to_contain_text('연동 필터 적용')
    expect(second.locator('.chart-caption')).not_to_contain_text('5,000 / 5,000행')
    page.get_by_role('button',name='전체 초기화',exact=True).click()
    first.get_by_role('button',name='산점도 범위 선택',exact=True).click()
    expect(chart).to_have_attribute('data-renderer','webgl');expect(other).to_have_attribute('data-renderer','webgl')
    expect(second.locator('.chart-caption')).to_contain_text('5,000 / 5,000행')
    assert not errors,errors
    browser.close()
    print('WebGL scatter/bubble dark theme click→crossfilter→reset and Canvas brush→range filter→reset passed.')
