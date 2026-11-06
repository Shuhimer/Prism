"""Capture every workspace category and settings section at three viewport sizes."""
import argparse,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
parser=argparse.ArgumentParser(description='UI layout smoke audit; run only against a disposable local API.')
parser.add_argument('--url',required=True);parser.add_argument('--output',default='/tmp/prism-layout-audit');parser.add_argument('--settings-only',action='store_true');args=parser.parse_args()
URL=args.url.rstrip('/');out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
labels=json.loads(Path('frontend/src/locales/ko.json').read_text());L=lambda k:labels.get(k,k)
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
 p=b.new_page(viewport={'width':1440,'height':1000},locale='ko-KR');p.add_init_script("localStorage.setItem('prism.language',JSON.stringify({user:'ko',workspace:{language:'system',revision:0}}));");errors=[];p.on('pageerror',lambda e:errors.append(str(e)))
 profile=p.request.get(URL+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False,navigation_position='top',theme='dark')
 assert p.request.patch(URL+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
 csv='month,region,revenue,cost,orders\n'+''.join(f'2026-{i%12+1:02d}-01,{["서울","부산","도쿄","베를린"][i%4]},{300+i%700},{120+i%350},{5+i%40}\n' for i in range(2400))
 r=p.request.post(URL+'/api/datasets',multipart={'file':{'name':'UI 점검 영업 실적.csv','mimeType':'text/csv','buffer':csv.encode()}});assert r.ok;ds=r.json()['id']
 widgets=[]
 for i,(kind,x,y,title) in enumerate([('line','month','revenue','월별 매출 추이'),('bar','region','revenue','지역별 매출'),('donut','region','orders','지역별 주문 비중'),('area','month','cost','월별 비용'),('scatter','cost','revenue','비용과 매출'),('horizontal','region','orders','지역별 주문 수'),('bar','region','cost','지역별 비용'),('line','month','orders','월별 주문 추이'),('table','region','revenue','실적 상세')]):
  widgets.append({'id':f'audit{i}','kind':'table' if kind=='table' else 'chart','datasetId':ds,'config':{'kind':'bar' if kind=='table' else kind,'x':x,'y':y,'title':title,'aggregation':'sum','time_unit':'month' if x=='month' else 'raw'},'tableColumns':['month','region','revenue','cost','orders'],'placed':True,'wide':False,'layout':{'x':i%3*404,'y':i//3*350,'w':390,'h':335,'z':i+1}})
 boards=p.request.get(URL+'/api/dashboards').json()
 board=next((x for x in boards if x['id']=='design-audit'),None)
 body={'name':'2026 영업 성과 · UI 점검','widgets':widgets}
 if board:body['revision']=board.get('revision',0)
 r=p.request.put(URL+'/api/dashboards/design-audit',data=body);assert r.ok,r.text()
 results=[]
 def capture(name,theme,width):
  p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
  p.wait_for_timeout(300)
  # React may restore the profile theme during a navigation update. Apply the
  # requested capture theme only after that update and verify the saved state.
  p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
  p.wait_for_timeout(120)
  metrics=p.evaluate('''()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth,overflow:[...document.querySelectorAll('main *,[role=dialog] *')].filter(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.right>innerWidth+2&&s.position!=='absolute'&&!e.closest('.react-flow__viewport,.canvas-viewport,.virtual-table,.canvas-stage')}).slice(0,8).map(e=>({tag:e.tagName,cls:e.className,width:e.getBoundingClientRect().width}))})''')
  results.append({'screen':name,'theme':theme,**metrics});(out/'metrics.json').write_text(json.dumps({'results':results,'errors':errors},ensure_ascii=False,indent=2))
  p.screenshot(path=str(out/f'{name}-{theme}-{width}.png'))
  print(name,theme,width,metrics['scrollWidth'],flush=True)
 p.goto(URL);expect(p.get_by_role('heading',name='홈',exact=True)).to_be_visible();capture('00-home','dark',1440)
 p.goto(URL+'/?view=work&board=design-audit');expect(p.locator('.hierarchical-navigation')).to_be_visible()
 categories=p.request.get(URL+'/api/analysis-runs/catalog').json()['categories']
 routes=[('01-management','데이터 관리'),('02-explorer','데이터 탐색'),('03-preparation','데이터 전처리'),('04-relationships','데이터 관계 모델'),('05-builder','차트 빌더')]+[(f'06-analysis-{i}',L(c['label'])) for i,c in enumerate(categories)]+[('07-history',L('Analysis history & comparison')),('08-dashboard','대시보드 빌더')]
 for width in ([] if args.settings_only else [1440,780,390]):
  p.set_viewport_size({'width':width,'height':1000})
  for name,label in routes:
   navigation_item(p,label).click();p.wait_for_timeout(450)
   if name=='05-builder':
    expect(p.locator('.builder-layout > .config-panel')).to_have_css('overflow-y','visible')
   if name=='07-history':
    expect(p.get_by_role('heading',name=L('No saved analyses for this dataset yet.'),exact=True)).to_be_visible()
    assert p.get_by_role('button',name=L('이전'),exact=True).count()==0
   for theme in (['dark','light'] if width==1440 else ['light']):
    p.evaluate('(v)=>{document.documentElement.dataset.theme=v;window.dispatchEvent(new Event("prism-theme-change"));}',theme)
    capture(name,theme,width)
 p.set_viewport_size({'width':1440,'height':1000})
 p.get_by_role('button',name='설정 열기',exact=True).click();expect(p.locator('.settings-dialog')).to_be_visible()
 names=p.locator('.settings-nav-group button').all_text_contents()
 for width in [1440,780,390]:
  p.set_viewport_size({'width':width,'height':1000})
  for i,name in enumerate(names):
   if p.locator('.settings-nav-group button').first.is_visible():p.locator('.settings-nav-group').get_by_role('button',name=name,exact=True).click()
   else:
    from browser_inputs import select_value
    options=p.locator('.settings-mobile-navigation select option').all_text_contents()
    if options:p.locator('.settings-mobile-navigation select').select_option(label=name)
    else:
     combo=p.locator('.settings-mobile-navigation [role=combobox]');combo.click();combo.fill('');p.get_by_role('option',name=name,exact=True).click()
   capture(f'09-settings-{i}','light',width)
 p.get_by_role('button',name='설정 닫기',exact=True).click()
 p.set_viewport_size({'width':1440,'height':1000})
 p.get_by_role('button',name='AI 에이전트',exact=True).click();capture('10-agent','light',1440)
 (out/'metrics.json').write_text(json.dumps({'results':results,'errors':errors},ensure_ascii=False,indent=2))
 assert not errors,errors
 assert not [r for r in results if r['scrollWidth']>r['width']], 'Viewport overflow; see metrics.json'
 b.close()
