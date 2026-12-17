"""Software WebGL verifies rendering, context loss and original-point exports."""
import shutil
import json
import os
import time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from PIL import Image
from browser_support import navigation_item
expect.set_options(timeout=45000)
BASE='http://127.0.0.1:18080'
ARTIFACTS=Path(os.environ['PRISM_TEST_ARTIFACTS'])
def open_scatter(page, name, *, discard_draft=False):
    """Select a library dataset, open the chart builder (the workspace lands on data management) and pick scatter."""
    page.locator('.dataset-item').filter(has_text=name).click()
    if discard_draft:
        dialog = page.locator('.chart-draft-dialog')
        expect(dialog).to_be_visible()
        dialog.get_by_role('button', name='변경사항 버리기', exact=True).click()
        expect(dialog).to_have_count(0)
    navigation_item(page,'차트 빌더').click()
    gallery = page.locator('.chart-gallery-grid')
    if not gallery.is_visible():
        page.get_by_role('button', name='모든 유형', exact=True).click()
    gallery.locator('[data-chart-kind="scatter"]').click()


with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--enable-unsafe-swiftshader'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100},accept_downloads=True)
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+os.environ['PRISM_TEST_TOKEN']}))
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(BASE+'/?view=work',wait_until='networkidle')
    if not page.locator('.dataset-item').count():
        page.get_by_role('button',name='데이터셋·대시보드 목록 표시',exact=True).click()
    open_scatter(page,'scatter.csv')
    chart=page.locator('.chart-preview .chart-canvas')
    expect(chart).to_have_attribute('data-renderer','canvas')
    expect(chart).to_have_attribute('data-gpu-implementation','software')
    page.get_by_role('combobox',name='차트 렌더러',exact=True).select_option('webgl')
    expect(chart).to_have_attribute('data-renderer','webgl')
    expect(chart).to_have_attribute('data-chart-ready', 'true')
    timings={'large5000_webgl_ms':float(chart.get_attribute('data-render-ms'))}
    def rerender():
        # ChartView skips unchanged themes, so flip the document theme to force a real reapplication.
        previous=int(chart.get_attribute('data-render-sequence') or '0')
        page.evaluate("const root=document.documentElement;root.dataset.theme=root.dataset.theme==='dark'?'light':'dark'")
        page.wait_for_function("previous=>Number(document.querySelector('.chart-preview .chart-canvas').dataset.renderSequence)>previous",arg=previous)
        return float(chart.get_attribute('data-render-ms'))
    def warm_samples():
        values=[rerender() for _ in range(3)]
        rerender()  # Restore the original theme after an odd number of flips.
        return values
    timings['large5000_webgl_warm_ms']=warm_samples()
    pixels=chart.locator('canvas[aria-hidden=true]').evaluate('''canvas=>{const gl=canvas.getContext('webgl');const a=new Uint8Array(canvas.width*canvas.height*4);gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,a);let nonzero=0;for(let i=3;i<a.length;i+=4)if(a[i])nonzero++;return {nonzero,renderer:gl.getParameter(gl.RENDERER)};}''')
    assert pixels['nonzero']>1000,(pixels,chart.evaluate('(e)=>({...e.dataset})'),errors)
    for theme in ['dark','light']:
        page.evaluate("theme=>{document.documentElement.dataset.theme=theme;window.dispatchEvent(new Event('prism-theme-change'));}",theme)
        expect(chart).to_have_attribute('data-chart-ready', 'true')
        expect(chart).to_have_attribute('data-renderer','webgl')
    page.screenshot(path=str(ARTIFACTS/'prism-webgl-scatter.png'),full_page=True)
    for label,suffix in [('PNG 이미지','png'),('SVG 벡터 이미지','svg')]:
        page.get_by_role('button',name='내보내기',exact=True).click()
        with page.expect_download() as download: page.get_by_role('button',name=label,exact=True).click()
        destination=ARTIFACTS/f'prism-webgl-export.{suffix}';download.value.save_as(destination)
        if suffix=='svg':
            text=destination.read_text();assert text.count('<path')+text.count('<circle')>1000
        else:
            image=Image.open(destination).convert('RGB');assert sum(count for count,(r,g,b) in image.getcolors(image.width*image.height) if b>r+20 and b>g+20)>100
    chart.locator('canvas[aria-hidden=true]').evaluate("canvas=>canvas.getContext('webgl').getExtension('WEBGL_lose_context').loseContext()")
    expect(chart).to_have_attribute('data-renderer','canvas')
    expect(chart).to_have_attribute('data-chart-ready', 'true')
    timings['large5000_canvas_ms']=float(chart.get_attribute('data-render-ms'))
    timings['large5000_canvas_warm_ms']=warm_samples()
    page.screenshot(path=str(ARTIFACTS/'prism-webgl-fallback.png'),full_page=True)
    open_scatter(page, 'small.csv', discard_draft=True)
    page.get_by_role('combobox',name='차트 렌더러',exact=True).select_option('canvas')
    expect(chart).to_have_attribute('data-renderer','canvas')
    expect(chart).to_have_attribute('data-chart-ready', 'true')
    timings['small100_canvas_ms']=float(chart.get_attribute('data-render-ms'))
    # Explicit browser without a WebGL context must still render large scatter.
    page.add_init_script("const original=HTMLCanvasElement.prototype.getContext;HTMLCanvasElement.prototype.getContext=function(type,...args){return type==='webgl'?null:original.call(this,type,...args);};")
    page.evaluate("localStorage.setItem('prism.chartRenderer.v1','webgl')")
    page.reload(wait_until='networkidle')
    open_scatter(page,'scatter.csv')
    expect(chart).to_have_attribute('data-renderer','canvas')
    assert not errors,errors
    print(json.dumps({'software_webgl':pixels,'context_loss':'canvas fallback','exports':'PNG and SVG contain original points','render_timings_ms':timings,'timing_scope':'ECharts option-to-finished including GPU upload; 3 warm reapplications per renderer; SwiftShader, not a hardware speedup claim'}))
    browser.close()
