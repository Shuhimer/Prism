"""Missing native randomUUID: real HTTP workbench persists CSPRNG UUIDs."""
import os,re,shutil
from playwright.sync_api import sync_playwright,expect
from browser_support import navigation_item
BASE='http://127.0.0.1:18080';TOKEN=os.environ['PRISM_TEST_TOKEN']
UUID4=re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
expect.set_options(timeout=30000)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(locale='ko-KR',viewport={'width':1600,'height':1100})
    context.route(BASE+'/**',lambda route:route.continue_(headers={**route.request.headers,'authorization':'Bearer '+TOKEN}))
    context.add_init_script('''Object.defineProperty(crypto,'randomUUID',{value:undefined,configurable:true});
      const secure=crypto.getRandomValues.bind(crypto);window.__uuidSecureCalls=0;
      Object.defineProperty(crypto,'getRandomValues',{configurable:true,value:bytes=>{window.__uuidSecureCalls++;return secure(bytes);}});''')
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(BASE+'/?view=work',wait_until='networkidle')
    assert page.evaluate('typeof crypto.randomUUID')=='undefined'
    navigation_item(page,'차트 빌더').click()
    page.locator('.chart-preview canvas').first.wait_for()
    page.get_by_role('tab',name=re.compile(r'^대시보드 \d+$')).click()
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as created:
        page.get_by_role('button',name='새 대시보드',exact=True).click()
    assert created.value.status==200
    assert UUID4.fullmatch(created.value.json()['id'])
    navigation_item(page,'차트 빌더').click()
    page.locator('.chart-preview canvas').first.wait_for()
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='대시보드로 보내기',exact=True).click()
    assert saved.value.status==200
    board=saved.value.json()
    assert UUID4.fullmatch(board['id'])
    assert board['widgets'] and all(UUID4.fullmatch(w['id']) for w in board['widgets'])
    assert page.evaluate('window.__uuidSecureCalls')>=2
    navigation_item(page,'대시보드 빌더').click()
    page.reload(wait_until='networkidle')
    headers={'Authorization':'Bearer '+TOKEN}
    persisted=next(b for b in context.request.get(BASE+'/api/dashboards',headers=headers).json() if b['id']==board['id'])
    assert persisted['widgets'][0]['id']==board['widgets'][0]['id']
    assert not errors,errors
    browser.close()
