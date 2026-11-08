"""Actual PNG export scope changes; shared with the full report audit runner."""
import json
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect, sync_playwright

from audit36_visual_fixture import ROOT


def run(url, out, n, probe=False):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1600, 'height': 1050}, locale='ko-KR')
        errors, downloads = [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('download', lambda download: downloads.append(download))
        try:
            profile = page.request.get(url + '/api/me').json()
            profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
            assert page.request.patch(url + '/api/me', data={key: profile[key] for key in ['display_name', 'preferences', 'revision']}).ok
            csv = 'time,category,value,cost\n' + ''.join(
                f'2026-{i % 12 + 1:02d}-01,{["A", "B", "C", "D"][i % 4]},{100 + i % 200},{40 + i % 80}\n'
                for i in range(2400)
            )
            response = page.request.post(url + '/api/datasets', multipart={'file': {
                'name': f'Export scope round {n}.csv', 'mimeType': 'text/csv', 'buffer': csv.encode(),
            }})
            assert response.ok, response.text()
            dataset = response.json()['id']
            definitions = [
                ('line', 'time', 'value'), ('bar', 'category', 'value'), ('donut', 'category', 'value'),
                ('area', 'time', 'cost'), ('scatter', 'cost', 'value'), ('horizontal', 'category', 'value'),
                ('bar', 'category', 'cost'), ('line', 'time', 'cost'), ('table', 'category', 'value'),
            ]
            widgets = []
            for index, (kind, x, y) in enumerate(definitions):
                widgets.append({
                    'id': f'scope-{index}', 'kind': 'table' if kind == 'table' else 'chart',
                    'datasetId': dataset, 'placed': True,
                    'config': {'kind': 'bar' if kind == 'table' else kind, 'x': x, 'y': y,
                               'aggregation': 'sum', 'time_unit': 'month' if x == 'time' else 'raw',
                               'title': f'Export scope {index + 1}'},
                    'tableColumns': ['time', 'category', 'value', 'cost'],
                    'layout': {'x': index % 3 * 404, 'y': index // 3 * 350, 'w': 390, 'h': 335, 'z': index + 1},
                })
            board = f'export-scope-{n}'
            assert page.request.put(url + '/api/dashboards/' + board, data={'name': 'PNG export scope', 'widgets': widgets}).ok
            page.goto(url + '/?board=' + board)
            expect(page.locator('#dashboard-export .chart-canvas')).to_have_count(8, timeout=30000)
            expect(page.locator('#dashboard-export .loading')).to_have_count(0, timeout=30000)
            page.screenshot(path=str(out / 'png-stable-before.png'))

            page.get_by_role('button', name='보고 보기', exact=True).click()
            # Keep real filtered queries pending while changing only the report layout.
            held, blocking = [], [True]
            def hold(route):
                if blocking[0]:
                    held.append(route)
                else:
                    route.continue_()
            page.route('**/chart', hold)
            source = page.locator('[data-widget-id=scope-0]')
            source.hover()
            source.get_by_role('button', name='항목 선택', exact=True).click()
            source.locator('select').select_option(index=1)
            for _ in range(240):
                if held:
                    break
                page.wait_for_timeout(50)
            assert held, 'No chart request was intercepted'
            expect(page.locator('#dashboard-export .loading')).not_to_have_count(0)
            page.get_by_role('button', name='내보내기', exact=True).click()
            page.get_by_role('button', name='대시보드 PNG', exact=True).click()
            expect(page.locator('[data-png-export]')).to_have_count(1)
            page.wait_for_timeout(250)
            assert not downloads, 'PNG completed before the chart requests'
            initial = page.locator('#dashboard-export').evaluate('(node)=>({width:node.clientWidth,height:node.scrollHeight,canvas:!!node.querySelector(".canvas-world"),reading:!!node.querySelector(".report-reading"),filters:[...node.querySelectorAll(".filter-chip")].map(item=>item.textContent)})')
            page.screenshot(path=str(out / 'png-pending-before-layout.png'))
            page.get_by_role('button', name='읽기 보기', exact=True).click()
            expect(page.locator('#dashboard-export .report-reading')).to_have_count(1)
            expect(page.locator('#dashboard-export .canvas-world')).to_have_count(0)
            page.screenshot(path=str(out / 'png-pending-reading.png'))
            blocking[0] = False
            aborted = 0
            for route in list(held):
                try:
                    route.fulfill(response=route.fetch())
                except Exception:
                    # Old CanvasBoard requests may have been aborted on projection unmount.
                    aborted += 1
            page.unroute('**/chart', hold)
            page.wait_for_function('!document.querySelector("[data-png-export]")', timeout=60000)
            expect(page.locator('#dashboard-export .loading')).to_have_count(0, timeout=30000)
            expect(page.locator('#dashboard-export .chart-canvas')).to_have_count(8, timeout=30000)
            page.wait_for_timeout(250)
            final = page.locator('#dashboard-export').evaluate('(node)=>({width:node.clientWidth,height:node.scrollHeight,canvas:!!node.querySelector(".canvas-world"),reading:!!node.querySelector(".report-reading"),inlineWidth:node.style.width,filters:[...node.querySelectorAll(".filter-chip")].map(item=>item.textContent)})')
            assert initial['filters'] == final['filters'], (initial, final)
            count_after_switch = len(downloads)
            if probe:
                assert count_after_switch == 1, count_after_switch
                downloads[-1].save_as(out / 'png-changed-layout.png')
            else:
                assert count_after_switch == 0, 'A PNG was downloaded after its layout scope changed'
                labels = json.loads((ROOT / 'frontend/src/locales/ko.json').read_text())
                message = 'The dashboard changed while exporting. Try again.'
                expect(page.locator('.toast')).to_contain_text(labels.get(message, message))
            assert final['reading'] and not final['canvas'] and final['inlineWidth'] == '', final
            expect(page.locator('.exporting')).to_have_count(0)
            page.mouse.move(0, 0)
            page.screenshot(path=str(out / 'png-layout-result.png'))

            # Cancellation must release its export lock and leave the new reading view usable.
            page.get_by_role('button', name='내보내기', exact=True).click()
            with page.expect_download(timeout=60000) as recovered:
                page.get_by_role('button', name='대시보드 PNG', exact=True).click()
            recovered.value.save_as(out / 'png-reading-recovered.png')
            with Image.open(out / 'png-reading-recovered.png') as png:
                size = png.size
                assert size[0] > 500 and size[1] > 1000, size
            assert len(downloads) == count_after_switch + 1
            assert not errors, errors
            (out / 'png-layout-scope.json').write_text(json.dumps({
                'round': n, 'probe': probe, 'widgets': 9, 'rows': 2400,
                'initial': initial, 'final': final, 'downloads_after_layout_switch': count_after_switch,
                'aborted_previous_requests': aborted, 'recovery_png_size': size, 'page_errors': errors,
            }, ensure_ascii=False, indent=2) + '\n')
        finally:
            browser.close()
    print('PASS PNG export layout scope and reading-view recovery', flush=True)
