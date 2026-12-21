"""Actual API + application acceptance for exact IDs and per-proposal restoration.

No provider call: seed a persisted ready task with deterministic proposals. UI
application, receipts, history restoration, table requests and clipboard are real.
"""
import argparse
import os
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item
from browser_runtime import local_api
ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='prism-application-review-') as directory:
        os.environ.update(DATA_VIZ_MODE='local',DATA_VIZ_DATA_DIR=directory,PRISM_AI_BASE_URL='https://provider.invalid/v1',PRISM_AI_API_KEY='synthetic-test',PRISM_AI_MODEL='test-model',PRISM_STATIC_DIR=str(ROOT/'frontend/dist'))
        import pandas as pd
        from app import storage,agent_runs as runs
        storage.DB_PATH=Path(directory)/'workspace.sqlite3'
        dataset=storage.save('Exact identity acceptance',pd.DataFrame({'identity':pd.Series([9007199254740992,9007199254740993],dtype='int64'),'amount':[1.5,2.5]}))
        original=runs.advance;runs.advance=lambda *_:None
        try:row=runs.start(runs.Start(request_id='browser-pair',request={'message':'Two chart acceptance','context':{'page':'builder','dataset_id':dataset['id']}}))
        finally:runs.advance=original
        proposals=[{'type':'chart','title':f'Proposal {i}','reason':'Synthetic acceptance','dataset_id':dataset['id'],'application_id':f'{row["id"]}-{i}','charts':[{'kind':'bar','x':'identity','y':'amount','aggregation':'sum','title':f'Applied chart {i}'}]} for i in [1,2]]
        runs.update(row['id'],row['revision'],state='ready',reply={'message':'Choose either proposal','proposals':proposals,'tools':[],'model':'test-model'})
        with (args.output/'api.log').open('w') as log:
            with local_api(os.environ, log, readiness='/api/me') as base:
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or pw.chromium.executable_path,args=['--no-sandbox'])
                    context=browser.new_context(viewport={'width':1600,'height':1050},permissions=['clipboard-read','clipboard-write']);page=context.new_page()
                    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
                    profile=page.request.get(base+'/api/me').json();profile['preferences'].update(language='ko',auto_recommend=False,theme='light',navigation_position='top')
                    assert page.request.patch(base+'/api/me',data={k:profile[k] for k in ['display_name','preferences','revision']}).ok
                    page.route('**/api/agent/prompts',lambda r:r.fulfill(json={'prompts':[]}))
                    page.goto(base+'/?view=work');page.locator('#library-data-tab').click();page.locator('.dataset-list button').filter(has_text=dataset['name']).click()
                    navigation_item(page,'데이터 탐색').click();page.locator('#main-content').get_by_role("tab", name="데이터", exact=True).click()
                    cell=page.locator('[role=gridcell][data-cell-row="1"][data-cell-column="0"]');expect(cell).to_have_text('9007199254740993',timeout=20000)
                    cell.click(button='right');page.get_by_role('menuitem',name='셀 값 복사',exact=True).click();assert page.evaluate('navigator.clipboard.readText()')=='9007199254740993'
                    cell.click(button='right')
                    with page.expect_response(lambda r:r.url.endswith('/query') and r.request.method=='POST') as response:page.get_by_role('menuitem',name='이 값으로 필터',exact=True).click()
                    result=response.value.json();assert result['total_rows']==1 and result['rows'][0]['identity']=='9007199254740993'
                    assert response.value.request.post_data_json['table_filters'][0]['value']=='9007199254740993'
                    expect(page.locator('.dataset-viewport')).to_have_attribute('aria-busy','false')
                    page.screenshot(path=str(args.output/'exact-identity.png'))
                    navigation_item(page,'차트 빌더').click();page.get_by_role('button',name='AI 에이전트',exact=True).click();panel=page.locator('.agent-panel')
                    panel.locator('.agent-task-history>summary').click();history=panel.locator(f'[data-run-id="{row["id"]}"]');history.get_by_role('button',name='작업 열기',exact=True).click()
                    buttons=panel.get_by_role('button',name='차트 빌더에서 열기',exact=True);expect(buttons).to_have_count(2)
                    run_url = base + '/api/agent/runs/' + row['id']

                    def apply_and_verify(button, index, expected_state):
                        # Local chart state can change while its receipt is still in flight.
                        with page.expect_response(
                            lambda response: response.url == run_url + '/complete'
                            and response.request.method == 'POST', timeout=20000
                        ) as receipt:
                            button.click()
                        response = receipt.value
                        assert response.ok, response.status
                        assert response.request.post_data_json['application_ids'] == [proposals[index]['application_id']]
                        assert response.json()['state'] == expected_state
                        persisted = page.request.get(run_url)
                        assert persisted.ok, persisted.status
                        saved = persisted.json()
                        assert saved['state'] == expected_state, saved['state']
                        assert [bool(item.get('applied')) for item in saved['reply']['proposals']] == [True, index == 1]

                    apply_and_verify(buttons.nth(0), 0, 'ready')
                    expect(page.get_by_label('차트 제목',exact=True)).to_have_value('Applied chart 1')
                    page.get_by_role('button',name='AI 에이전트',exact=True).click()
                    expect(buttons).to_have_count(1)
                    panel.locator('.agent-task-history>summary').click();history.get_by_role('button',name='작업 열기',exact=True).click();expect(buttons).to_have_count(1);buttons.click()
                    draft = page.get_by_role('alertdialog', name='저장되지 않은 차트 변경', exact=True)
                    apply_and_verify(draft.get_by_role('button', name='변경사항 버리기', exact=True), 1, 'completed')
                    expect(page.get_by_label('차트 제목',exact=True)).to_have_value('Applied chart 2')
                    page.get_by_role('button',name='AI 에이전트',exact=True).click();expect(buttons).to_have_count(0)
                    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
                    page.screenshot(path=str(args.output/'proposal-acknowledgments.png'));assert not errors,errors
                    context.close();browser.close()
                print('PASS: actual clipboard and exact filter; actual AgentPanel partial apply, reopen, second apply and durable completion.')


if __name__=='__main__':main()
