"""A populated, reproducible report example built from synthetic observations."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import io
import math
from pathlib import Path
import random
import time
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

from .runtime import ROOT, Review, chromium


def example_data(rows):
    rng = random.Random(605)
    output, candles = io.StringIO(), io.StringIO()
    records, bars = csv.writer(output), csv.writer(candles)
    records.writerow(['시각', '설비', '비교기간', '상태', '압력_A', '압력_B', '온도'])
    bars.writerow(['시각', '시가', '종가', '저가', '고가'])
    origin = datetime(2026, 11, 7, tzinfo=timezone.utc) - timedelta(seconds=15 * rows)
    buckets = {}
    for index in range(rows):
        stamp = origin + timedelta(seconds=index * 15)
        site, later = index % 3, index >= rows // 2
        first = 98 + site * 2 + .25 * later + rng.gauss(0, .65)
        second = first + .15 + rng.gauss(0, .18)
        temperature = 32 + site * 1.4 + .15 * later + rng.gauss(0, .45)
        status = '주의' if rng.random() < .03 + .07 * (site == 2) else '정상'
        records.writerow([stamp.isoformat(), f'설비 {"ABC"[site]}', '이후' if later else '이전',
                          status, first, second, temperature])
        if site == 0:
            bucket = stamp.replace(minute=stamp.minute // 5 * 5, second=0, microsecond=0)
            buckets.setdefault(bucket, []).append(first)
    for stamp, values in sorted(buckets.items()):
        bars.writerow([stamp.isoformat(), values[0], values[-1], min(values), max(values)])
    return output.getvalue().encode(), candles.getvalue().encode(), origin


def analysis(client, dataset, config):
    reply = client.post(f'/api/datasets/{dataset}/analysis?background=true', json=config)
    reply.raise_for_status()
    assert reply.status_code == 202, reply.text
    identifier = reply.json()['id']
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier)
        job.raise_for_status()
        value = job.json()
        assert value['status'] not in {'failed', 'cancelled'}, value
        if value['status'] == 'succeeded':
            return identifier, value['result']['analysis']
        time.sleep(.1)
    raise AssertionError('Synthetic report analysis did not finish')


def report_widgets(dataset, candles, runs, rows, statistics):
    def widget(identifier, title, x, y, kind='chart', source=None, **fields):
        return {'id': identifier, 'kind': kind, 'datasetId': source or dataset,
                'placed': True, 'wide': False, 'showTitle': True,
                'layout': {'x': 24 + (x * 456), 'y': y, 'w': 440, 'h': 320, 'z': len(identifier)},
                'config': {'kind': 'bar', 'title': title, 'color': '#6c5ce7'}, **fields}

    def chart(identifier, title, column, top, config, source=None):
        item = widget(identifier, title, column, top, source=source)
        item['config'].update(config)
        return item

    heading = widget('report-context', '', 0, 24, kind='markdown')
    heading.update(showTitle=False,
                   content=f'**관측 {rows:,}건 · 설비 3대 · 두 센서의 동시 측정**\n\n'
                           '합성 데이터 예시입니다. 분포·측정 일치도·운전 상태를 함께 확인하세요.',
                   layout={'x': 24, 'y': 24, 'w': 1352, 'h': 100, 'z': 1})
    numeric = statistics['tables'][0]['rows'][0]
    assert numeric['count'] == rows
    mean, spread = float(numeric['mean']), float(numeric['std'])
    assert math.isfinite(mean) and math.isfinite(spread)
    population = widget('population', '전체 관측 요약', 1, 812, kind='markdown',
                        content=f'## {mean:,.2f} kPa\n평균 압력\n\n'
                                f'**표준편차 {spread:,.2f} kPa** · 유효 관측 **{rows:,}건**\n\n'
                                '전체 등록 데이터의 저장 실행에서 계산한 요약입니다.')
    result = [heading,
              chart('distribution', '설비별 압력 분포', 0, 140,
                    {'kind': 'ecdf', 'y': '압력_A', 'group': '설비', 'bins': 30}),
              chart('paired-means', '두 센서의 평균 비교 (kPa)', 1, 140,
                    {'kind': 'dumbbell', 'x': '설비', 'y': '압력_A', 'secondary_y': '압력_B', 'aggregation': 'mean'}),
              chart('composition', '설비별 주의 상태 구성', 2, 140,
                    {'kind': 'mosaic', 'x': '설비', 'group': '상태'}),
              chart('time-range', '설비 A · 5분 운전 범위 (kPa)', 0, 476,
                    {'kind': 'candlestick', 'x': '시각', 'y': '시가', 'secondary_y': '종가',
                     'lower': '저가', 'upper': '고가', 'max_points': 96, 'time_zone': 'Asia/Seoul'}, source=candles),
              chart('agreement', '두 센서의 측정 일치도', 1, 476,
                    {'kind': 'bland_altman', 'x': '압력_A', 'y': '압력_B', 'max_points': 5000}),
              widget('mixture', '압력·온도의 운전 상태', 2, 476, kind='analysis',
                     runId=runs['mixture'], view='plot'),
              widget('distribution-test', '기간별 압력 분포 비교', 0, 812, kind='analysis',
                     runId=runs['ks'], view='summary'),
              population,
              chart('daily', '일별 전체 압력 평균 (kPa)', 2, 812,
                    {'kind': 'line', 'x': '시각', 'y': '압력_A', 'aggregation': 'mean',
                     'time_unit': 'day', 'time_zone': 'Asia/Seoul'})]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/images/chart-analysis-showcase')
    parser.add_argument('--rows', type=int, default=20000)
    args = parser.parse_args()
    if args.rows < 2000 or not (args.dist / 'index.html').is_file():
        parser.error('Provide at least 2,000 rows and a current frontend build.')
    review = Review(0, args.dist.resolve(), args.output.resolve())
    review.report.update(kind='populated report example, not an extra improvement cycle',
                         viewport={'width': 1920, 'height': 1700}, language='ko', rows=args.rows)
    try:
        with review.server() as url, review.client(url) as client:
            raw, supplied_ohlc, origin = example_data(args.rows)
            dataset = review.upload(client, '센서 동시 측정.csv', raw)
            candles = review.upload(client, '설비 A 사전 집계 5분 OHLC.csv', supplied_ohlc)
            configs = {'mixture': {'method': 'gaussian_mixture', 'features': ['압력_A', '온도'],
                                   'hyperparameters': {'mixture_components': 3, 'covariance_type': 'diag'}},
                       'ks': {'method': 'ks_2samp', 'features': ['압력_A'], 'group': '비교기간'},
                       'descriptive': {'method': 'descriptive', 'features': ['압력_A']}}
            runs, results = {}, {}
            for name, config in configs.items():
                runs[name], results[name] = analysis(client, dataset, config)
                assert results[name]['method'] == config['method']
            widgets = report_widgets(dataset, candles, runs, args.rows, results['descriptive'])
            for item in widgets:
                if item['kind'] == 'chart':
                    checked = client.post(f'/api/datasets/{item["datasetId"]}/chart', json=item['config'])
                    checked.raise_for_status()
                    assert checked.json().get('data'), item['id']
            review.check('Every authored chart mapping executes against its actual source before report rendering')
            board = uuid4().hex
            saved = client.put('/api/dashboards/' + board,
                               json={'name': '센서 품질 · 운전 상태 진단', 'widgets': widgets})
            saved.raise_for_status()
            review.report.update(objects=len(widgets), source_period_start=origin.isoformat(),
                                 dataset_count=2, analyses=list(configs), surfaces={})
            with sync_playwright() as playwright:
                browser, page = chromium(playwright, review)
                for theme in ['light', 'dark']:
                    profile = client.get('/api/me').json()
                    profile['preferences'].update(language='ko', theme=theme, timezone='Asia/Seoul',
                                                  navigation_position='top', show_library=False, auto_recommend=False)
                    changed = client.patch('/api/me', json={key: profile[key] for key in
                                                           ['display_name', 'preferences', 'revision']})
                    changed.raise_for_status()
                    page.goto(url + '/?view=work&board=' + board)
                    page.locator('[data-report-action="present"]').click(timeout=30000)
                    try:
                        export = page.locator('#dashboard-export:visible')
                        expect(export).to_have_count(1)
                        for identifier in ['mixture', 'distribution-test']:
                            expect(export.locator(f'[data-widget-id="{identifier}"] .analysis-widget')).to_be_visible(timeout=60000)
                        expect(export.locator('.loading')).to_have_count(0, timeout=60000)
                        page.wait_for_function('''() => document.querySelector('.inline-error,[role="alert"]') ||
                            (document.querySelectorAll('.chart-canvas').length === 7 &&
                            [...document.querySelectorAll('.chart-canvas')].every(node =>
                                node.querySelector('canvas,svg') && node.getBoundingClientRect().width > 100))''', timeout=60000)
                        expect(page.locator('.inline-error,[role="alert"]')).to_have_count(0)
                        expect(export.locator('.chart-canvas')).to_have_count(7)
                        page.wait_for_load_state('networkidle', timeout=60000)
                        page.wait_for_timeout(500)
                        expect(export.locator('.analysis-widget')).to_have_count(2)
                        expect(export.locator('.loading')).to_have_count(0)
                    except BaseException:
                        review.report['visible_alerts'] = page.locator('.inline-error,[role="alert"]').all_text_contents()
                        review.capture(page, f'failed-{theme}.png')
                        browser.close()
                        raise
                    page.wait_for_timeout(700)
                    review.report.setdefault('loaded_widgets', {})[theme] = page.locator(
                        '#dashboard-export:visible [data-widget-id]').evaluate_all('''nodes => nodes.map(node => ({
                            id: node.getAttribute('data-widget-id'),
                            loading: !!node.querySelector('.loading'),
                            chart: !!node.querySelector('.chart-canvas'),
                            analysis: !!node.querySelector('.analysis-widget')
                        }))''')
                    review.capture(page, f'report-{theme}.png')
                    expect(export.locator('.loading')).to_have_count(0)
                    review.report['surfaces'][theme] = review.report['actual_surface']
                    review.check(f'Populated {theme} Korean report: ten objects, seven chart views, actual stored analysis results')
                browser.close()
        assert not review.report['page_errors'], review.report['page_errors']
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()


if __name__ == '__main__':
    main()
