"""Browser regression for axis exploration and two ways to overlay points and lines."""
import argparse
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import expect, sync_playwright

from chart_analysis_review.runtime import Review, chromium


def run(dist, output):
    review = Review(0, dist.resolve(), output.resolve())
    with review.server() as url, review.client(url) as api, sync_playwright() as pw:
        profile = api.get('/api/me').json()
        profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
        api.patch('/api/me', json={key: profile[key] for key in ('preferences','display_name','revision')}).raise_for_status()
        data = 'day,sales,cost,returns,region\n' + ''.join(
            f'{i % 12},{20+i % 17},{4+(i % 12)*2+i % 5},{1+i % 4},East\n' for i in range(180))
        dataset = review.upload(api,'sales.csv',data)
        widgets = []
        for pos,kind in enumerate(('scatter','combo')):
            config = {'kind':kind,'x':'day','y':'sales','title':kind,'aggregation':'mean'}
            if kind=='combo':
                config['secondary_y']='returns'
            widgets.append({'id':kind,'kind':'chart','datasetId':dataset,'config':config,'placed':True,'wide':False,
                            'layout':{'x':pos*560,'y':0,'w':540,'h':350,'z':pos+1}})
        board = '/api/dashboards/axis-overlay'
        api.put(board,json={'name':'축과 측정값 비교','widgets':widgets}).raise_for_status()
        browser,page=chromium(pw,review)
        requests=[]
        page.on('request',lambda r:requests.append(r.post_data_json) if r.method=='POST' and r.url.endswith('/chart') else None)
        page.goto(url+'/?board=axis-overlay')
        expect(page.locator('.chart-canvas[data-chart-ready="true"]')).to_have_count(2,timeout=30000)
        for kind,key,label in [('scatter','scatter_line','X별 평균 Y를 선으로 연결'),('combo','combo_points','주 측정값을 점으로 표시')]:
            widget=page.locator(f'[data-widget-id="{kind}"]')
            widget.hover()
            widget.get_by_role('button',name='차트 편집',exact=True).click()
            editor=page.get_by_role('dialog')
            preview=editor.locator('.chart-canvas[data-chart-ready="true"]')
            expect(preview).to_be_visible(timeout=30000)
            if kind=='scatter':
                with page.expect_response(lambda r:r.url.endswith('/chart') and r.request.method=='POST' and r.request.post_data_json.get('y')=='cost'):
                    editor.get_by_role('group',name='Y축 빠른 선택').get_by_role('button',name='# cost',exact=True).click()
                expect(preview).to_be_visible(timeout=30000)
            initial_count=len(requests)
            initial=Image.open(BytesIO(preview.screenshot())).convert('RGB')
            editor.get_by_role('checkbox',name=label).check()
            page.mouse.move(0,0)
            expect(preview).to_be_visible()
            page.wait_for_timeout(500)
            updated=Image.open(BytesIO(preview.screenshot())).convert('RGB')
            assert ImageChops.difference(initial,updated).getbbox(),kind
            assert len(requests)==initial_count, 'Display change triggered a chart query'
            page.screenshot(path=str(output/f'{kind}.png'))
            with page.expect_response(lambda r:board in r.url and r.request.method=='PUT'):
                editor.get_by_role('button',name='저장',exact=True).click()
            stored=next(b for b in api.get('/api/dashboards').json() if b['id']=='axis-overlay')
            saved=next(w['config'] for w in stored['widgets'] if w['id']==kind)
            assert saved['presentation'][key]==('x_mean' if kind=='scatter' else True),saved
            if kind=='scatter':
                assert saved['y']=='cost'
            else:
                assert saved['secondary_y']=='returns'
            expect(editor).to_have_count(0)
        page.reload()
        expect(page.locator('.chart-canvas[data-chart-ready="true"]')).to_have_count(2,timeout=30000)
        assert not review.report['page_errors'],review.report['page_errors']
        browser.close()
        print('PASS: one-click Y change, both visible overlays, no display-only query, saved board reload')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dist',type=Path,default=Path('frontend/dist'))
    parser.add_argument('--output',type=Path,default=Path('/tmp/prism-axes-overlay'))
    args=parser.parse_args()
    run(args.dist,args.output)
