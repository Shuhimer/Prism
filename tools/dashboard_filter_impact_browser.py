"""Exercise a regional sales review with returns in a separate dataset and a fixed benchmark."""
import argparse
import csv
import xml.etree.ElementTree as ET
from pathlib import Path

from chart_analysis_review.runtime import Review, chromium
from playwright.sync_api import expect, sync_playwright


def chart(key, dataset, title, x, y, index, **settings):
    return {
        'id': key, 'datasetId': dataset, 'kind': 'chart', 'placed': True, 'wide': False,
        'config': {'kind': 'bar', 'x': x, 'y': y, 'title': title, 'aggregation': 'sum'},
        'layout': {'x': (index % 2) * 500, 'y': (index // 2) * 320, 'w': 490, 'h': 310, 'z': index + 1},
        **settings,
    }


def check(dist, output):
    review = Review(0, dist.resolve(), output.resolve())
    with review.server() as url, review.client(url) as api, sync_playwright() as pw:
        profile = api.get('/api/me').json()
        profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
        api.patch('/api/me', json={k: profile[k] for k in ('display_name', 'preferences', 'revision')}).raise_for_status()
        sales = review.upload(api, '지역매출.csv', 'region,product,amount\nEast,A,100\nEast,B,200\nWest,A,400\n')
        returns = review.upload(api, '반품.csv', 'region,reason,units\nEast,Damaged,2\nWest,Damaged,5\nWest,Other,1\n')
        graph = api.get('/api/relationships').json()
        graph['relationships'] = [{'id': 'region', 'source': sales, 'target': returns,
                                   'direction': 'forward', 'cardinality': 'many_to_many',
                                   'keys': [{'source': 'region', 'target': 'region'}]}]
        api.put('/api/relationships', json=graph).raise_for_status()
        widgets = [
            chart('region', sales, '지역별 매출', 'region', 'amount', 0),
            chart('product', sales, '제품별 매출', 'product', 'amount', 1),
            chart('returns', returns, '반품 사유', 'reason', 'units', 2),
            chart('benchmark', sales, '전체 매출 기준', 'region', 'amount', 3),
        ]
        api.put('/api/dashboards/sales-review', json={'name': '매출 및 반품 분석', 'widgets': widgets}).raise_for_status()
        browser, page = chromium(pw, review)
        requests = []
        page.on('request', lambda r: requests.append(r.post_data_json) if r.method == 'POST' and r.url.endswith('/chart') else None)
        page.goto(url + '/?board=sales-review')
        expect(page.locator('.chart-canvas')).to_have_count(4, timeout=30_000)
        page.get_by_role('heading', name='전체 매출 기준', exact=True).click()
        receive = page.get_by_role('checkbox', name='대시보드 필터 받기')
        expect(receive).to_be_checked()
        with page.expect_response(lambda r: '/dashboards/sales-review' in r.url and r.request.method == 'PUT') as saved:
            receive.uncheck()
        assert saved.value.ok
        page.reload()
        expect(page.locator('.chart-canvas')).to_have_count(4, timeout=30_000)
        source = page.locator('[data-widget-id="region"]')
        source.hover()
        source.get_by_role('button', name='항목 선택', exact=True).click()
        with page.expect_response(lambda r: r.url.endswith(f'/datasets/{returns}/chart') and
                                  r.request.method == 'POST' and r.request.post_data_json.get('related_filters')) as filtered:
            source.get_by_role('combobox').select_option(label='region: East')
        assert filtered.value.json()['source_rows'] == 1, filtered.value.json()
        page.get_by_role('button', name='필터 일시 중지 · 지역별 매출').click()
        expect(page.locator('.filter-source.paused .filter-chip')).to_have_count(1)
        expect(page.get_by_role('button', name='적용 대상 (0)')).to_be_visible()
        page.locator('.dashboard-links.filtering').screenshot(path=str(output / 'paused-filter.png'))
        page.get_by_role('button', name='필터 다시 적용 · 지역별 매출').click()
        expect(page.locator('.filter-source.paused')).to_have_count(0)
        expect(page.get_by_role('button', name='적용 대상 (2)')).to_be_visible()
        page.get_by_role('button', name='적용 대상 (2)').click()
        dialog = page.get_by_role('dialog', name='필터 적용 범위')
        for title, basis in [('제품별 매출', '같은 데이터셋'), ('반품 사유', '데이터 관계로 연결됨'),
                             ('전체 매출 기준', '연동 필터 받기 꺼짐'), ('지역별 매출', '선택한 위젯')]:
            expect(dialog.get_by_role('listitem').filter(has_text=title).filter(has_text=basis).first).to_be_visible()
        page.screenshot(path=str(output / 'filter-impact.png'))
        page.keyboard.press('Escape')
        expect(dialog).to_have_count(0)
        expect(page.get_by_role('button', name='적용 대상 (2)')).to_be_focused()
        assert not any(r.get('x') == 'region' and (r.get('related_filters') or r.get('cross_filters')) for r in requests)
        page.get_by_role('button', name='전체 초기화', exact=True).click()
        expect(page.locator('.filter-chip')).to_have_count(0)
        product = page.locator('[data-widget-id="product"]')
        product.hover()
        product.get_by_role('button', name='차트 편집', exact=True).click()
        editor = page.get_by_role('dialog')
        with page.expect_response(lambda r: r.url.endswith('/chart') and r.request.method == 'POST'
                                  and r.request.post_data_json.get('sort_by') == 'value' and r.request.post_data_json.get('sort_desc')) as ranking:
            editor.get_by_role('button', name='값 내림차순 정렬').click()
        ranked = ranking.value.json()['data']
        assert [row['value'] for row in ranked] == [500, 200], ranked
        with page.expect_response(lambda r: r.url.endswith('/chart') and r.request.method == 'POST'
                                  and r.request.post_data_json.get('kind') == 'horizontal') as rotation:
            editor.get_by_role('button', name='가로 막대로 전환').click()
        assert rotation.value.json()['data'] == ranked
        expect(editor.locator('.chart-canvas[data-chart-ready="true"]')).to_be_visible()
        reads_before_return = len(requests)
        editor.get_by_role('button', name='세로 막대로 전환').click()
        expect(editor.get_by_role('button', name='가로 막대로 전환')).to_be_visible()
        expect(editor.locator('.chart-canvas[data-chart-ready="true"]')).to_be_visible()
        editor.locator('details.advanced-settings > summary').click()
        editor.get_by_role('checkbox', name='평균 기준선 표시').check()
        editor.get_by_role('button', name='차트 내보내기', exact=True).click()
        with page.expect_download() as file:
            page.get_by_role('menuitem', name='SVG 벡터 이미지', exact=True).click()
        labels = list(ET.parse(file.value.path()).getroot().itertext())
        assert any('평균' in label and '350' in label for label in labels), labels
        page.mouse.move(0,0)
        editor.locator('.chart-preview').screenshot(path=str(output / 'average-line.png'))
        page.wait_for_timeout(400)  # Include the builder debounce window.
        assert len(requests) == reads_before_return, 'Returning to a cached chart or adding a guide requeried data'
        # Deliver a real, already-computed response after the user has returned
        # to the cached descending order. The obsolete result must not win.
        page.evaluate("""() => {
          const fetchOriginal=window.fetch;
          window.fetch=async (...args)=>{
            const response=await fetchOriginal(...args);
            if(String(args[0]).endsWith('/chart') && args[1]?.body &&
               JSON.parse(args[1].body).sort_desc===false){
              const buffered=new Response(await response.arrayBuffer(), {status:response.status,headers:response.headers});
              window.fetch=fetchOriginal;
              await new Promise(resolve=>{window.releaseChartResponse=resolve;});
              return buffered;
            }
            return response;
          };
        }""")
        editor.get_by_role('button', name='값 오름차순 정렬').click()
        page.wait_for_function("typeof window.releaseChartResponse === 'function'")
        editor.get_by_role('button', name='값 내림차순 정렬').click()
        expect(editor.locator('.chart-canvas[data-chart-ready="true"]')).to_be_visible()
        page.evaluate('window.releaseChartResponse()')
        editor.get_by_role('button', name='차트 내보내기', exact=True).click()
        with page.expect_download() as exported:
            page.get_by_role('menuitem', name='차트 결과 행 (CSV)', exact=True).click()
        with exported.value.path().open(encoding='utf-8-sig',newline='') as stream:
            assert [float(row['value']) for row in csv.DictReader(stream)]==[500,200]
        with page.expect_response(lambda r: '/dashboards/sales-review' in r.url and r.request.method == 'PUT') as saved:
            editor.get_by_role('button', name='저장', exact=True).click()
        assert saved.value.ok
        saved_board = next(b for b in api.get('/api/dashboards').json() if b['id'] == 'sales-review')
        assert next(w for w in saved_board['widgets'] if w['id']=='product')['config']['presentation']['bar_average_line']
        assert not review.report['page_errors'], review.report['page_errors']
        browser.close()
        print('PASS: linked filters, cached orientation changes, mean line SVG, and stale-response protection')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dist', type=Path, default=Path('frontend/dist'))
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-filter-impact'))
    args = parser.parse_args()
    check(args.dist, args.output)
