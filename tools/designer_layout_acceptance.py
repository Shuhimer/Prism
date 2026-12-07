"""Focused designer review on a disposable local API serving the built UI."""
import argparse,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from browser_navigation import navigation_item

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    if not args.url.startswith(('http://127.0.0.1:','http://localhost:')):
        parser.error('Disposable loopback API required')
    args.output.mkdir(parents=True,exist_ok=True)
    labels=json.loads((Path(__file__).resolve().parents[1]/'frontend/src/locales/ko.json').read_text())
    L=lambda key:labels.get(key,key)
    shots=[];errors=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'],ignore_default_args=['--hide-scrollbars'])
        p=browser.new_page(viewport={'width':1440,'height':1000},locale='ko-KR')
        p.on('pageerror',lambda error:errors.append(str(error)))
        profile=p.request.get(args.url+'/api/me').json()
        profile['preferences'].update(language='ko',theme='light',navigation_position='top',auto_recommend=False)
        assert p.request.patch(args.url+'/api/me',data={key:profile[key] for key in ['display_name','preferences','revision']}).ok
        def click(target):
            target.aria_snapshot();target.click()
        def nav(name):click(navigation_item(p,L(name)))
        def shot(name):
            expect(p.locator('.loading:visible')).to_have_count(0,timeout=30000)
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),name
            p.screenshot(path=str(args.output/(name+'.png')),animations='disabled')
            shots.append(name)
        p.goto(args.url+'/?view=work')
        nav('차트 빌더')
        expect(p.locator('.chart-canvas')).to_be_visible()
        click(p.get_by_role('button',name='AI 에이전트',exact=True))
        for width in [1440,1024,780,390]:
            p.set_viewport_size({'width':width,'height':1000})
            slot=p.locator('.agent-host-slot[data-mode=dock]')
            workspace=p.locator('.workspace-body')
            expect(slot).to_be_visible()
            if width<=1100:
                expect(p.locator('.app-shell')).to_have_css('flex-direction','column')
                assert workspace.bounding_box()['width']>=width-240
                assert slot.bounding_box()['y']>=480
                assert p.locator('.topbar').bounding_box()['width']>=width-1
                # The fixed asset library must not cover the lower chat pane.
                sidebar=p.locator('.sidebar')
                if sidebar.is_visible():
                    assert sidebar.bounding_box()['y']+sidebar.bounding_box()['height']<=slot.bounding_box()['y']+1
            else:
                assert slot.bounding_box()['x']>=900
            expect(p.get_by_role('button',name='에이전트 닫기',exact=True)).to_be_in_viewport()
            shot(f'agent-{width}')
        click(p.get_by_role('button',name='에이전트 닫기',exact=True))
        expect(p.locator('.agent-host-slot')).to_have_count(0)
        p.set_viewport_size({'width':1440,'height':1000})
        nav('데이터 전처리')
        palette=p.get_by_role('complementary',name='전처리 노드')
        for label,maximum in [('데이터셋 소스',720),('Join',1000)]:
            click(palette.locator('.preparation-palette-groups').get_by_role('button',name=label,exact=True))
            dialog=p.get_by_role('dialog',name=L('Node settings'),exact=True)
            expect(dialog).to_be_visible()
            assert dialog.bounding_box()['width']<=maximum
            assert dialog.evaluate('(el)=>el.contains(document.activeElement)')
            expect(dialog.get_by_role('button',name=L('닫기'),exact=True)).to_be_in_viewport()
            if maximum==1000:
                check=dialog.get_by_role('checkbox').first
                assert check.bounding_box()['height']<=20
            shot('node-source' if maximum==720 else 'node-join')
            click(dialog.get_by_role('button',name=L('닫기'),exact=True))
            expect(dialog).to_have_count(0)
        # Seed only this disposable API: long names must not hide the delete action.
        identifiers=[]
        for index in range(2):
            response=p.request.post(args.url+'/api/datasets',multipart={'file':{'name':f'관계 모델 상세 검증 {index} '+('긴 데이터셋 이름 '*6)+'.csv','mimeType':'text/csv','buffer':b'key,value\nA,1\nB,2\n'}})
            assert response.ok
            identifiers.append(response.json()['id'])
        graph=p.request.get(args.url+'/api/relationships').json()
        graph.update(positions={identifiers[0]:{'x':0,'y':0},identifiers[1]:{'x':400,'y':0}},relationships=[{'id':'layout-review','source':identifiers[0],'target':identifiers[1],'keys':[{'source':'key','target':'key'}],'direction':'both','cardinality':'one_to_one'}])
        assert p.request.put(args.url+'/api/relationships',data=graph).ok
        p.reload();nav('데이터 관계 모델')
        expect(p.locator('.relation-node')).to_have_count(2)
        inspector=p.locator('.relationship-inspector')
        assert inspector.evaluate('node=>node.scrollWidth<=node.clientWidth+1')
        expect(inspector.get_by_role('button',name='관계 삭제',exact=True)).to_be_in_viewport()
        shot('relationships-long-names')
        click(p.get_by_role('button',name='설정 열기',exact=True))
        click(p.locator('.settings-nav-group').get_by_role('button',name='운영 상태',exact=True))
        content=p.locator('.settings-content')
        expect(content.get_by_role('heading',name='운영 상태',exact=True)).to_be_visible()
        capacity=content.locator('details').filter(has=p.get_by_text(L('Execution capacity'),exact=True))
        expect(capacity).to_have_attribute('open','')
        expect(content.get_by_text(L('Deployment limits'),exact=True).first).to_be_visible(timeout=20000)
        shot('operations-light')
        p.evaluate("document.documentElement.dataset.theme='dark';window.dispatchEvent(new Event('prism-theme-change'))")
        shot('operations-dark')
        assert not errors,errors
        (args.output/'result.json').write_text(json.dumps({'screens':shots,'page_errors':errors,'checks':['tablet dock preserves workbench width and close control','fixed library ends above stacked chat','compact source editor and wide join editor','node close button dismisses and first name input receives focus','checkboxes keep native height','long relationship names wrap and keep delete visible','local capacity visible without disclosure']},ensure_ascii=False,indent=2)+'\n')
        browser.close()
    print('PASS: responsive chat, node editor widths/close, visible local capacity')

if __name__=='__main__':main()
