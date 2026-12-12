"""Compact dashboard controls with real data, charts, menu actions and keyboard use."""
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':1600,'height':1050});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
 assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 rows='month,region,revenue,cost,orders\n'+''.join(f'2026-{i%12+1:02d}-01,{["서울","부산","도쿄","베를린"][i%4]},{300+i%700},{120+i%350},{5+i%40}\n' for i in range(2400))
 result=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'운영 실적.csv','mimeType':'text/csv','buffer':rows.encode()}});assert result.ok;dataset=result.json()['id']
 widgets=[]
 for i,(kind,x,y,title) in enumerate([('line','month','revenue','월별 매출 추이'),('bar','region','revenue','지역별 매출'),('donut','region','orders','지역별 주문 비중'),('area','month','cost','월별 비용'),('scatter','cost','revenue','비용과 매출'),('horizontal','region','orders','지역별 주문 수'),('bar','region','cost','지역별 비용'),('line','month','orders','월별 주문 추이'),('table','region','revenue','실적 상세')]):
  widgets.append({'id':f'w{i}','kind':'table' if kind=='table' else 'chart','datasetId':dataset,'config':{'kind':'bar' if kind=='table' else kind,'x':x,'y':y,'title':title,'aggregation':'sum','time_unit':'month' if x=='month' else 'raw'},'tableColumns':['month','region','revenue','cost','orders'],'placed':True,'wide':False,'layout':{'x':i%3*404,'y':i//3*360,'w':390,'h':345,'z':i+1}})
 result=page.request.put(args.url+'/api/dashboards/toolbar-qa',data={'name':'2026 운영 실적 대시보드','widgets':widgets});assert result.ok,result.text()
 page.goto(args.url+'?board=toolbar-qa');expect(page.locator('.canvas-item')).to_have_count(9)
 expect(page.locator('.chart-canvas').first).to_be_visible(timeout=20000)
 toolbar=page.locator('.dashboard-toolbar-compact')
 expect(page.locator('.page-heading')).to_have_count(0)
 expect(page.locator('.dashboard-links')).to_have_count(1)
 assert toolbar.locator('button').count()==6
 expect(toolbar.get_by_role('button',name='위젯 연동 ON',exact=True)).to_have_attribute('aria-pressed','true')
 toolbar.get_by_role('button',name='위젯 연동 ON',exact=True).click()
 expect(toolbar.get_by_role('button',name='위젯 연동 OFF',exact=True)).to_have_attribute('aria-pressed','false')
 toolbar.get_by_role('button',name='위젯 연동 OFF',exact=True).click()
 add=toolbar.get_by_role('button',name='객체 추가',exact=True);add.click()
 for label in ['차트 만들기','테이블','✦ AI 인사이트','텍스트','Markdown','이미지','배경 이미지']:
  expect(page.get_by_role('menuitem',name=label,exact=True)).to_be_enabled()
 page.keyboard.press('Escape');expect(add).to_be_focused()
 toolbar.get_by_role('button',name='내보내기',exact=True).click();expect(page.get_by_role('button',name='대시보드 PNG',exact=True)).to_be_enabled()
 page.get_by_role('button',name='내보내기 메뉴 닫기',exact=True).click()
 more=toolbar.get_by_role('button',name='대시보드 더보기',exact=True);more.click()
 expect(page.get_by_role('menuitem',name='새 대시보드',exact=True)).to_be_enabled()
 page.get_by_role('menuitem',name='대시보드 삭제',exact=True).click()
 dialog=page.get_by_role('dialog',name='대시보드 삭제',exact=True);expect(dialog).to_be_visible();dialog.get_by_role('button',name='취소',exact=True).click()
 writes=[];page.on('request',lambda request:writes.append(request.url) if request.method=='PUT' and '/api/dashboards/' in request.url else None)
 page.set_viewport_size({'width':1280,'height':720})
 page.get_by_role('button',name='확대',exact=True).click()
 transform=page.locator('.canvas-world').evaluate('(node)=>node.style.transform')
 toolbar.get_by_role('button',name='보고 보기',exact=True).click();expect(toolbar).to_have_count(0)
 expect(page.get_by_role('button',name='가로폭 맞춤',exact=True)).to_have_attribute('aria-pressed','true')
 page.get_by_role('button',name='한 화면 맞춤',exact=True).click()
 assert page.locator('.canvas-stage').evaluate("""stage=>{
  const view=stage.getBoundingClientRect();
  return view.top>=0 && view.bottom<=innerHeight && [...stage.querySelectorAll('.canvas-item')].every(widget=>{
   const box=widget.getBoundingClientRect();
   return box.left>=view.left-1 && box.right<=view.right+1 && box.top>=view.top-1 && box.bottom<=view.bottom+1;
  });
 }""")
 page.set_viewport_size({'width':390,'height':844})
 expect(page.locator('.report-reading [data-reading-widget-id]')).to_have_count(9)
 page.get_by_role('button',name='캔버스',exact=True).click()
 expect(page.get_by_role('combobox',name='캔버스 맞춤')).to_have_value('all')
 page.set_viewport_size({'width':1280,'height':720})
 page.keyboard.press('Escape');expect(toolbar.get_by_role('button',name='보고 보기',exact=True)).to_be_focused()
 assert page.locator('.canvas-world').evaluate('(node)=>node.style.transform')==transform
 assert not writes,writes
 for width in [1600,1024,390]:
  page.set_viewport_size({'width':width,'height':1050});page.evaluate('window.scrollTo(0,0)')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),width
  for button in toolbar.locator('button').all():
   box=button.bounding_box();assert box['x']>=0 and box['x']+box['width']<=width+1,(width,box)
  more.click();box=page.get_by_role('menu').bounding_box();assert box['x']>=0 and box['x']+box['width']<=width+1;page.keyboard.press('Escape')
  if width==1600:
   page.get_by_role('button',name='가로폭 맞춤',exact=True).click()
   page.wait_for_timeout(1200)
   for theme in ['light','dark']:
    page.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme);page.wait_for_timeout(300)
    page.screenshot(path=f'/tmp/dashboard-toolbar-{theme}.png')
 assert not errors,errors
 browser.close();print('PASS: 2400 rows, 9 widgets, compact toolbar, add/export/delete menus, linking state, keyboard focus, presentation and 3 viewport widths')
