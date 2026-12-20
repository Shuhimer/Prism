"""Exercise actual trash/delete/restore APIs from visible dataset actions."""
import argparse,os,shutil
from playwright.sync_api import sync_playwright,expect
parser=argparse.ArgumentParser();parser.add_argument('--url',required=True);args=parser.parse_args()
with sync_playwright() as pw:
    browser=pw.chromium.launch(ignore_default_args=['--hide-scrollbars'],executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    profile=page.request.get(args.url+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False)
    assert page.request.patch(args.url+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
    result=page.request.post(args.url+'/api/datasets',multipart={'file':{'name':'Delete QA dataset.csv','mimeType':'text/csv','buffer':b'x,y\n1,2\n2,4\n'}})
    assert result.ok,result.text();dataset=result.json();identifier=dataset['id']
    page.goto(args.url.rstrip('/')+'/?view=work');page.locator('#library-data-tab').click()
    page.locator('.library-search input').fill('Delete QA dataset')
    page.locator('.dataset-list button').filter(has_text='Delete QA dataset').click()
    page.locator('.dataset-list button').filter(has_text='Delete QA dataset').click(button='right')
    menu=page.get_by_role('menu',name='객체 작업',exact=True)
    expect(menu).to_be_visible()
    menu.get_by_role('menuitem',name='데이터셋 삭제',exact=True).click()
    page.get_by_role('dialog',name='데이터셋 삭제',exact=True).get_by_role('button',name='취소',exact=True).click()
    def delete():
        page.locator('.dataset-list button').filter(has_text='Delete QA dataset').click(button='right')
        page.get_by_role('menuitem',name='데이터셋 삭제',exact=True).click()
    delete()
    dialog=page.get_by_role('dialog',name='데이터셋 삭제',exact=True)
    expect(dialog).to_contain_text('Delete QA dataset')
    # No dependency checkbox is needed, but a blocking job must have a visible reason.
    dialog.get_by_role('button',name='취소',exact=True).click()
    def no_dependencies_blocked(route):
        response=route.fetch();value=response.json();value.update(blocked=True,blocking_reasons=['active_job'])
        route.fulfill(response=response,json=value)
    page.route('**/deletion-preview?cascade=true',no_dependencies_blocked)
    delete()
    expect(dialog.get_by_role('checkbox')).to_have_count(0)
    expect(dialog.get_by_role('alert')).to_contain_text('삭제 대상 데이터셋을 사용하는 작업이 실행 중입니다.')
    expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_disabled()
    page.unroute('**/deletion-preview?cascade=true',no_dependencies_blocked)
    dialog.get_by_role('button',name='삭제 상태 다시 확인',exact=True).click()
    expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_enabled()
    dialog.get_by_role('button',name='취소',exact=True).click();expect(dialog).not_to_be_visible()
    assert any(d['id']==identifier for d in page.request.get(args.url+'/api/datasets').json())
    delete();dialog.get_by_role('button',name='휴지통으로 이동',exact=True).click()
    expect(dialog).not_to_be_visible();expect(page.locator('.dataset-list button')).to_have_count(0)
    assert not any(d['id']==identifier for d in page.request.get(args.url+'/api/datasets').json())
    assert any(d['asset_id']==identifier for d in page.request.get(args.url+'/api/assets/trash').json())
    assert page.request.post(args.url+f'/api/assets/dataset/{identifier}/restore').ok
    board=page.request.put(args.url+'/api/dashboards/delete-reference-qa',data={'name':'Delete protection QA','widgets':[{'id':'delete-reference-widget','datasetId':identifier,'kind':'table','tableColumns':['x','y'],'config':{'title':'Linked table'}}]})
    assert board.ok,board.text()
    page.reload();page.locator('#library-data-tab').click();page.locator('.library-search input').fill('Delete QA dataset');page.locator('.dataset-list button').filter(has_text='Delete QA dataset').click()
    # A blocked preview must not disable consent; only actual deletion is blocked.
    def blocked_preview(route):
        response=route.fetch();value=response.json();value['blocked']=True
        route.fulfill(response=response,json=value)
    page.route('**/deletion-preview?cascade=true',blocked_preview)
    delete()
    consent=dialog.get_by_role('checkbox',name='하위 데이터셋과 학습 모델 삭제 및 연결된 대시보드 객체 제거에 동의합니다.',exact=True)
    expect(consent).to_be_enabled()
    dialog.locator('.dataset-detach-option').click();expect(consent).to_be_checked()
    consent.focus();consent.press('Space');expect(consent).not_to_be_checked()
    consent.press('Space');expect(consent).to_be_checked()
    expect(dialog.get_by_role('alert')).to_be_visible()
    expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_disabled()
    page.unroute('**/deletion-preview?cascade=true',blocked_preview)
    dialog.get_by_role('button',name='삭제 상태 다시 확인',exact=True).click()
    expect(dialog.get_by_role('alert')).not_to_be_visible()
    expect(consent).not_to_be_checked()
    consent.check();expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_enabled()

    assert any(d['id']==identifier for d in page.request.get(args.url+'/api/datasets').json())
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    expect(dialog.get_by_role('button',name='취소',exact=True)).to_be_in_viewport()
    dialog.get_by_role('button',name='취소',exact=True).click()
    page.set_viewport_size({'width':1440,'height':1050})
    child=page.request.post(args.url+'/api/datasets/join',data={'name':'Delete impact child','left_id':identifier,'right_id':identifier,'keys':[{'left':'x','right':'x'}]})
    assert child.ok,child.text()
    child_id=child.json()['id']
    delete()
    expect(dialog).to_contain_text('Delete protection QA')
    expect(dialog).to_contain_text('Delete impact child')
    dialog.get_by_role('checkbox',name='하위 데이터셋과 학습 모델 삭제 및 연결된 대시보드 객체 제거에 동의합니다.',exact=True).check()
    expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_enabled()
    page.screenshot(path='/tmp/dataset-disconnect.png')
    dialog.get_by_role('button',name='휴지통으로 이동',exact=True).click()
    expect(dialog).not_to_be_visible(timeout=15000)
    boards=page.request.get(args.url+'/api/dashboards').json()
    assert next(b for b in boards if b['id']=='delete-reference-qa')['widgets']==[]
    assert page.request.get(args.url+f'/api/datasets/{child_id}').status==410
    assert page.request.post(args.url+f'/api/assets/dataset/{identifier}/restore').ok
    assert page.request.get(args.url+f'/api/datasets/{child_id}').status==410
    assert page.request.post(args.url+f'/api/assets/dataset/{child_id}/restore').ok
    assert page.request.get(args.url+f'/api/datasets/{child_id}').ok
    assert next(b for b in page.request.get(args.url+'/api/dashboards').json() if b['id']=='delete-reference-qa')['widgets']==[]
    page.get_by_role('button',name='설정 열기',exact=True).click()
    settings=page.get_by_role('dialog',name='설정',exact=True)
    settings.get_by_role('button',name='자산 보존·복구',exact=True).click()
    asset=settings.locator('.audit-event').filter(has=page.get_by_text('Delete QA dataset.csv',exact=True))
    asset.get_by_role('button',name='휴지통으로 이동',exact=True).click()
    expect(dialog).to_contain_text('Delete impact child')
    expect(dialog.get_by_role('button',name='휴지통으로 이동',exact=True)).to_be_disabled()
    dialog.press('Escape');expect(dialog).not_to_be_visible();expect(settings).to_be_visible()
    settings.get_by_role('button',name='설정 닫기',exact=True).click()
    assert page.request.put(args.url+'/api/dashboards/delete-board-qa',data={'name':'Board deletion QA','widgets':[{'id':'keep-data','datasetId':identifier,'kind':'table','tableColumns':['x'],'config':{'title':'Source stays'}}]}).ok
    page.reload()
    expect(page.get_by_role('button',name='샘플 데이터',exact=True)).to_have_count(0)
    expect(page.get_by_role('button',name='샘플로 시작하기',exact=True)).to_have_count(0)
    page.locator('#library-boards-tab').click();page.locator('.library-search input').fill('Board deletion QA')
    item=page.locator('.board-list button').filter(has_text='Board deletion QA')
    expect(item).to_have_count(1,timeout=20000)
    page.wait_for_load_state('networkidle')
    # A late library refresh can re-render the list and close the context menu; reopen it.
    for attempt in range(3):
        item.click(button='right')
        try:
            page.get_by_role('menuitem',name='대시보드 삭제',exact=True).click(timeout=5000);break
        except Exception:
            if attempt==2:raise
    board_dialog=page.get_by_role('dialog',name='대시보드 삭제',exact=True)
    expect(board_dialog).to_contain_text('원본 데이터셋은 유지됩니다.')
    board_dialog.get_by_role('button',name='취소',exact=True).click()
    item.click()
    page.get_by_role('button',name='대시보드 더보기',exact=True).click()
    page.get_by_role('menuitem',name='대시보드 삭제',exact=True).click()
    page.screenshot(path='/tmp/dashboard-delete.png')
    board_dialog.get_by_role('button',name='휴지통으로 이동',exact=True).click()
    expect(board_dialog).not_to_be_visible(timeout=15000)
    expect(item).to_have_count(0)
    page.reload();expect(page.locator('#library-boards-tab')).to_be_visible(timeout=15000)
    assert not any(b['id']=='delete-board-qa' for b in page.request.get(args.url+'/api/dashboards').json())
    assert page.request.get(args.url+f'/api/datasets/{identifier}').ok
    assert page.request.post(args.url+'/api/assets/dashboard/delete-board-qa/restore').ok
    restored=next(b for b in page.request.get(args.url+'/api/dashboards').json() if b['id']=='delete-board-qa')
    assert len(restored['widgets'])==1
    assert not errors,errors
    browser.close()
    print('PASS: visible dataset delete, cancel, trash, list refresh, restoration, reference protection, explicit detach deletion, retained disconnection on restore and mobile dialog')
