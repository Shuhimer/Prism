"""Sample/full scatter controls persist through the dashboard editor and backend."""
import argparse,os,shutil,time
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    rows='x,y\n'+''.join(f'{i},{i%59}\n' for i in range(6001))
    uploaded=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Scatter scope QA.csv','mimeType':'text/csv','buffer':rows.encode()}});assert uploaded.ok
    identifier=uploaded.json()['id'];config={'kind':'scatter','x':'x','y':'y','title':'Scatter full population','max_points':100}
    saved=page.request.put(args.url+'/api/dashboards/scatter-scope-qa',data={'name':'Scatter scope QA','widgets':[{'id':'scatter-scope','kind':'chart','datasetId':identifier,'config':config,'placed':True,'layout':{'x':0,'y':0,'w':900,'h':600,'z':1}}]});assert saved.ok,saved.text()
    page.goto(args.url+'/?board=scatter-scope-qa');page.get_by_role('button',name='차트 편집',exact=True).click()
    dialog=page.get_by_role('dialog')
    with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('max_points')==1000000) as response:
        dialog.get_by_label('최대 표시 관측 수',exact=True).fill('1000000')
    value=response.value.json();assert len(value['data'])==6001 and not value['truncated']
    with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.post_data_json.get('point_mode')=='full') as response:
        dialog.get_by_label('점 표시 범위',exact=True).select_option('full')
    value=response.value.json();assert len(value['data'])==6001 and not value['truncated']
    expect(dialog.get_by_label('최대 표시 관측 수',exact=True)).not_to_be_visible()
    page.screenshot(path='/tmp/scatter-full-editor.png')
    dialog.get_by_role('button',name='저장',exact=True).click()
    for _ in range(100):
        boards=page.request.get(args.url+'/api/dashboards').json();board=next(b for b in boards if b['id']=='scatter-scope-qa')
        if board['widgets'][0]['config'].get('point_mode')=='full':break
        time.sleep(.1)
    else:raise AssertionError('Full-point setting not saved')
    page.reload();page.get_by_role('button',name='차트 편집',exact=True).click();expect(page.get_by_role('dialog').get_by_label('점 표시 범위',exact=True)).to_have_value('full')
    assert not errors,errors
    browser.close();print('PASS: oversized sample shows all 6,001 rows; explicit full scatter render, dashboard persistence and reload')
