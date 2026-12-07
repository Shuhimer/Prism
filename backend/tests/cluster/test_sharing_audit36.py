"""Full sharing rounds with real ACLs and delayed real API responses."""
import os
import sys
from pathlib import Path
from uuid import uuid4
import pytest

ROUNDS=[1] if os.environ.get('PRISM_SHARING_BASELINE')=='1' else [int(value) for value in os.environ.get('PRISM_SHARING_ROUNDS','5,6,7').split(',')]


def account_field(panel):
    """The share picker searches the directory first; typing a subject needs manual entry."""
    field=panel.get_by_label('계정 ID (로그인 subject)',exact=True)
    if not field.count():panel.get_by_role('button',name='계정 ID 직접 입력',exact=True).click()
    return field


@pytest.mark.parametrize('round_number',ROUNDS)
def test_sharing_full_round(cluster,round_number):
    if os.environ.get('PRISM_BROWSER_TESTS')!='1':pytest.skip('Opt in to actual sharing browser')
    from playwright.sync_api import sync_playwright,expect
    from ..support.sharing_scenarios import exercise_board_authorization, exercise_external_sharing
    exercise_board_authorization(cluster)
    exercise_external_sharing(cluster)
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools'))
    from browser_inputs import select_value
    workspace='sharing-audit-'+uuid4().hex
    with cluster['client'](workspace) as owner:
        profile=owner.get('/api/me').json();profile['preferences'].update(language='ko',theme='dark' if round_number%2 else 'light',auto_recommend=False,navigation_position='top')
        assert owner.patch('/api/me',json={k:profile[k] for k in ['display_name','preferences','revision']}).status_code==200
        a,b=uuid4().hex,uuid4().hex
        for identifier,title in [(a,'Audit sharing A'),(b,'Audit sharing B')]:
            assert owner.put('/api/dashboards/'+identifier,json={'name':title,'widgets':[]}).status_code==200
        assert owner.put('/api/dashboards/'+a+'/members',json={'subject':'marker-a','role':'viewer'}).status_code==200
        assert owner.put('/api/dashboards/'+b+'/members',json={'subject':'marker-b','role':'viewer'}).status_code==200
        directory=Path(os.environ.get('PRISM_AUDIT36_ARTIFACTS',str(cluster['directory'])))/f'26-r{round_number}';directory.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page(viewport={'width':1500,'height':1050},extra_http_headers={'Authorization':'Bearer '+cluster['token'](workspace)})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('http://127.0.0.1:18080/?view=work&board='+a)
            trigger=page.get_by_role('button',name='공유 설정',exact=True);trigger.click();panel=page.get_by_role('region',name='대시보드 공유 설정',exact=True)
            expect(panel).to_contain_text('marker-a');held=[]
            page.route('**/api/dashboards/'+a+'/members',lambda route:held.append(route) if route.request.method=='PUT' else route.continue_())
            account=account_field(panel);account.fill('double-member')
            panel.locator('form').first.evaluate('(form)=>{form.requestSubmit();form.requestSubmit()}')
            page.wait_for_timeout(200);assert len(held)==(2 if round_number==1 else 1),len(held)
            if round_number>=2:expect(account).to_be_disabled()
            for route in held:
                response=owner.put('/api/dashboards/'+a+'/members',json=route.request.post_data_json);assert response.status_code==200;route.fulfill(status=response.status_code,json=response.json())
            expect(panel.get_by_role('button',name='초대 / 권한 변경',exact=True)).to_be_enabled();held.clear()
            account.fill('late-member');panel.get_by_role('button',name='초대 / 권한 변경',exact=True).click();page.wait_for_timeout(100);assert len(held)==1
            page.get_by_role('button',name='Audit sharing B 위젯 0개',exact=True).click();trigger.click();expect(panel).to_contain_text('marker-b')
            response=owner.put('/api/dashboards/'+a+'/members',json=held[0].request.post_data_json);assert response.status_code==200
            held[0].fulfill(status=200,json=response.json());page.wait_for_timeout(200)
            if round_number==1:expect(panel).to_contain_text('marker-a')
            else:
                expect(panel).to_contain_text('marker-b');expect(panel).not_to_contain_text('late-member');expect(panel.get_by_role('combobox',name='공유 범위',exact=True)).to_be_enabled()
            page.screenshot(path=str(directory/'sharing-switch.png'))
            panel.get_by_role('button',name='닫기',exact=True).click();expect(panel).to_have_count(0)
            if round_number>=3:
                trigger.click();expect(panel).to_contain_text('marker-b');writes=[];reads=[]
                page.route('**/api/dashboards/'+b+'/members',lambda route:writes.append(route) if route.request.method=='PUT' else route.continue_())
                account_field(panel).fill('epoch-member');panel.get_by_role('button',name='초대 / 권한 변경',exact=True).click();page.wait_for_timeout(100);assert len(writes)==1
                panel.get_by_role('button',name='닫기',exact=True).click()
                old=owner.get('/api/dashboards/'+b+'/sharing');assert old.status_code==200
                page.route('**/api/dashboards/'+b+'/sharing',lambda route:reads.append(route) if route.request.method=='GET' else route.continue_())
                trigger.click();page.wait_for_timeout(100);assert len(reads)==1
                changed=owner.put('/api/dashboards/'+b+'/members',json=writes[0].request.post_data_json);assert changed.status_code==200;writes[0].fulfill(status=200,json=changed.json());expect(panel).to_contain_text('epoch-member')
                reads[0].fulfill(status=200,json=old.json());page.wait_for_timeout(100);expect(panel).to_contain_text('epoch-member')
                page.unroute('**/api/dashboards/'+b+'/sharing');page.unroute('**/api/dashboards/'+b+'/members');panel.get_by_role('button',name='닫기',exact=True).click()
                page.route('**/api/dashboards/'+b+'/sharing',lambda route:route.fulfill(status=503,json={'detail':'Expected policy read failure'}) if route.request.method=='GET' else route.continue_())
                trigger.click();expect(panel.get_by_role('alert')).to_be_visible();page.unroute('**/api/dashboards/'+b+'/sharing');panel.get_by_role('button',name='다시 조회',exact=True).click();expect(panel).to_contain_text('marker-b');panel.press('Escape');expect(panel).to_have_count(0);expect(trigger).to_be_focused()
            if round_number>=4:
                page.set_viewport_size({'width':390,'height':900});trigger.click();expect(panel).to_contain_text('marker-b');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');box=panel.bounding_box();assert box and box['x']>=0 and box['x']+box['width']<=390 and box['y']>=0,box;page.screenshot(path=str(directory/'sharing-mobile.png'))
            import json
            (directory/'result.json').write_text(json.dumps({'round':round_number,'real_cluster_acl':True,'duplicate_requests':2 if round_number==1 else 1,'stale_policy_blocked':round_number!=1,'late_read_checked':round_number>=3,'browser_errors':errors},indent=2)+'\n')
            assert not errors,errors;browser.close()
