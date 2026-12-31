"""Theme preference, keyboard interaction, screenshots and themed PNG export."""
from browser_support import navigation_item,seed_demo
import shutil
import os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
expect.set_options(timeout=30000)
BASE='http://127.0.0.1:18080'
TOKEN=os.environ['PRISM_TEST_TOKEN']
ARTIFACTS=Path(os.environ['PRISM_TEST_ARTIFACTS'])
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium') or shutil.which('chromium-browser'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100},color_scheme='dark',accept_downloads=True)
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+TOKEN}))
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    seed_demo(context,BASE)
    page.goto(BASE+'/?view=work',wait_until='networkidle')
    expect(page.locator('html')).to_have_attribute('data-theme','dark')
    # Light, dark and system are separate pressed buttons; no saved choice follows the OS.
    buttons={'light':page.get_by_role('button',name='라이트',exact=True),'dark':page.get_by_role('button',name='다크 테마',exact=True)}
    expect(page.get_by_role('button',name='시스템 테마 사용',exact=True)).to_have_attribute('aria-pressed','true')
    buttons['light'].focus();buttons['light'].press('Space')
    expect(page.locator('html')).to_have_attribute('data-theme','light')
    expect(buttons['light']).to_have_attribute('aria-pressed','true')
    assert buttons['light'].evaluate('(element)=>getComputedStyle(element).outlineStyle')!='none'
    assert page.evaluate("localStorage.getItem('prism.theme.v1')")=='light'
    page.reload(wait_until='networkidle');expect(page.locator('html')).to_have_attribute('data-theme','light')
    # A reload can interrupt the save. The choice must survive and reach the server.
    def saved_theme(): return context.request.get(BASE+'/api/me',headers={'authorization':'Bearer '+TOKEN}).json()['preferences']['theme']
    def wait_saved(theme):
        for _ in range(100):
            if saved_theme()==theme: return
            page.wait_for_timeout(100)
        raise AssertionError((theme,saved_theme()))
    wait_saved('light')
    lose_save=lambda route:route.abort() if route.request.method=='PATCH' else route.fallback()
    page.route('**/api/me',lose_save)
    with page.expect_event('requestfailed',lambda request:request.method=='PATCH'): buttons['dark'].click()
    page.unroute('**/api/me',lose_save)
    assert saved_theme()=='light'
    page.reload(wait_until='networkidle');expect(page.locator('html')).to_have_attribute('data-theme','dark')
    wait_saved('dark')
    buttons['light'].click();expect(page.locator('html')).to_have_attribute('data-theme','light');wait_saved('light')
    navigation_item(page,'차트 빌더').click()
    page.locator('.chart-preview canvas').first.wait_for(timeout=45000)
    page.locator('.data-preview').get_by_role('button',name='펼치기',exact=True).click()
    expect(page.locator('.dataset-viewport [role=gridcell]').first).not_to_have_text('…')
    for theme in ('light','dark'):
        if page.locator('html').get_attribute('data-theme')!=theme: buttons[theme].click()
        expect(page.locator('html')).to_have_attribute('data-theme',theme)
        page.wait_for_timeout(350)
        # Compare actual CSS output, including helper text and selected controls.
        pairs=page.evaluate('''() => {
          const root=getComputedStyle(document.documentElement);
          return {surface:root.getPropertyValue('--surface').trim(),text:root.getPropertyValue('--text').trim(),muted:root.getPropertyValue('--text-muted').trim()};
        }''')
        assert pairs['surface'] and pairs['text'] and pairs['muted']
        page.screenshot(path=str(ARTIFACTS/f'prism-theme-{theme}.png'),full_page=True)
        page.get_by_role('button',name='사용 가이드',exact=True).click()
        expect(page.get_by_role('dialog')).to_be_visible()
        page.screenshot(path=str(ARTIFACTS/f'prism-theme-{theme}-modal.png'),full_page=True)
        page.get_by_role('button',name='가이드 닫기',exact=True).click()
        page.get_by_role('button',name='내보내기',exact=True).click()
        with page.expect_download() as download:
            page.get_by_role('button',name='PNG 이미지',exact=True).click()
        target=ARTIFACTS/f'prism-chart-{theme}.png';download.value.save_as(target)
        from PIL import Image,ImageColor
        actual=Image.open(target).convert('RGB').getpixel((0,0))
        assert actual==ImageColor.getrgb(pairs['surface']), (theme,actual,pairs['surface'])
    page.reload(wait_until='networkidle');expect(page.locator('html')).to_have_attribute('data-theme','dark')
    page.get_by_role('button',name='시스템 테마 사용',exact=True).click()
    assert page.evaluate("localStorage.getItem('prism.theme.v1')") is None
    page.emulate_media(color_scheme='light');expect(page.locator('html')).to_have_attribute('data-theme','light')
    page.emulate_media(color_scheme='dark');expect(page.locator('html')).to_have_attribute('data-theme','dark')
    assert not errors,errors
    browser.close()
    print('Theme system/preference/reload/keyboard/modal/table/chart/PNG checks passed.')
