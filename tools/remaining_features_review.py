"""Sequential remaining-feature review against a disposable built local API."""
import argparse,json,sqlite3,subprocess,sys,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
import agent_questions_browser as harness
from browser_navigation import navigation_item
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(add_help=False);parser.add_argument('--stage',default='capture',choices=['capture','modeling-capture','modeling','management','home','library','metrics','settings','loaded']);options,remaining=parser.parse_known_args();sys.argv=[sys.argv[0],*remaining]

def seed(url,out):
 import httpx
 with httpx.Client(base_url=url,trust_env=False,timeout=60) as api:
  me=api.get('/api/me').json();me['preferences'].update(language='ko',theme='light',auto_recommend=False,navigation_position='top')
  api.patch('/api/me',json={key:me[key] for key in ['display_name','preferences','revision']}).raise_for_status()
  datasets=[]
  for name,raw in [('Orders','id,region,amount\n'+''.join(f'{i},{["East","West"][i%2]},{i*3}\n' for i in range(1,81))),('Customers','id,segment\n'+''.join(f'{i},Group {i%3}\n' for i in range(1,81))),('Long metrics','region,metric,value\nEast,sales,100\nEast,cost,40\nWest,sales,200\nWest,cost,90\n')]:
   response=api.post('/api/datasets',files={'file':(name+'.csv',raw.encode())});response.raise_for_status();datasets.append(response.json())
  with sqlite3.connect(':memory:') as db:
   db.execute('CREATE TABLE sales(id INTEGER,amount DOUBLE)');db.executemany('INSERT INTO sales VALUES(?,?)',[(i,i*2) for i in range(100)]);raw=db.serialize()
  response=api.post('/api/admin/connections/files',files={'file':('review.sqlite',raw)},data={'alias':'review_source','kind':'sqlite'});response.raise_for_status()
  return datasets

def capture(url,out):
 seed(url,out)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1100},locale='ko-KR');errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
  page.goto(url+'/?view=work',wait_until='networkidle')
  for label,name in [('데이터 전처리','01-preparation'),('데이터 관리','02-management')]:
   navigation_item(page,label).click();page.screenshot(path=str(out/(name+'.png')))
  page.get_by_role('button',name='설정 열기',exact=True).click();dialog=page.get_by_role('dialog',name='설정',exact=True)
  labels=['내 프로필','화면·분석 설정','AI 모델 설정','대시보드 복구','내 보고서 예약','데이터 빌드 현황','실행 환경','계정 관리','언어·시간대','SMTP·보고서 운영','운영 상태','사용자 수행 이력','관리 변경 기록','자산 보존·복구','로그 보존 정책']
  for index,label in enumerate(labels,3):
   dialog.locator('nav').get_by_role('button',name=label,exact=True).click()
   page.wait_for_timeout(300)
   page.screenshot(path=str(out/f'{index:02}-settings.png'))
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  assert not errors,errors
  (out/'capture-index.json').write_text(json.dumps(dict(enumerate(labels,3)),ensure_ascii=False,indent=2)+'\n');browser.close()

def run(url,provider,out,rows):
 if options.stage=='capture':capture(url,out);return
 if options.stage=='settings':
  from remaining_settings_browser import run_settings
  run_settings(url,out,seed(url,out));return
 if options.stage=='library':
  from remaining_library_browser import run_library
  run_library(url,out,seed(url,out));return
 if options.stage=='modeling':
  from remaining_modeling_browser import run_modeling
  run_modeling(url,out,seed(url,out));return
 if options.stage=='modeling-capture':
  seed(url,out)
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1600,'height':1100})
   page.goto(url+'/?view=work',wait_until='networkidle');navigation_item(page,'데이터 전처리').click()
   for tab,name in [('결합 (Join)','01-join'),('가상 피벗','02-pivot')]:
    page.get_by_role('button',name=tab,exact=True).click();page.wait_for_timeout(300);page.screenshot(path=str(out/(name+'.png')))
   browser.close()
  return
 seed(url,out)
 scripts={'management':[('data_management_design_browser',['--output',str(out)]),('dataset_delete_browser',[])], 'home':[('home_browser',[])], 'metrics':[('service_ux_acceptance',['--output',str(out)])], 'loaded':[('loaded_ux_acceptance',['--output',str(out)])]}
 for name,extra in scripts[options.stage]:
  print('START '+name,flush=True);subprocess.run([sys.executable,str(ROOT/f'tools/{name}.py'),'--url',url,*extra],check=True,env={**__import__('os').environ,'PRISM_CHROMIUM_PATH':'/usr/bin/chromium'})
 for name in (['dataset-disconnect','dashboard-delete'] if options.stage=='management' else ['prism-home-light','prism-home-dark','prism-home-report-light','prism-home-report-dark'] if options.stage=='home' else []):
  source=Path('/tmp')/(name+'.png')
  if source.exists():shutil.copyfile(source,out/source.name)
 print('PASS stage '+options.stage,flush=True)

if __name__=='__main__':harness.run_browser=run;harness.main()
