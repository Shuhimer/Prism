"""Capture the core user-guide screenshots in docs/images/{ko,en}-guide.

Runs a disposable local API with the language's sample sales CSV, drives the real
UI and writes WebP images referenced by the guides. Build the frontend first:
  npm run build --prefix frontend
  .venv/bin/python tools/capture_guide_screens.py --language ko
"""
import argparse, csv, io, json, os, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
import httpx
from PIL import Image
from playwright.sync_api import sync_playwright, expect
from browser_navigation import navigation_item
from browser_inputs import select_value

ROOT = Path(__file__).resolve().parents[1]
LOCALES = ROOT / 'frontend/src/locales'
SAMPLES = {
    'ko': dict(file='sales-demo.csv', name='월별 매출 현황.csv', date='날짜', region='지역', channel='채널', sales='매출', profit='이익',
               board='매출 실적', titles=['지역별 매출', '월별 매출', '채널별 매출', '월별 이익'], zone='Asia/Seoul', locale='ko-KR', extra=['수도권 영업 실적.csv', '온라인 채널 실적.csv'],
               kpis=['누적 매출', '누적 이익', '거래 건수'], detail='거래 상세', report='영업 성과 대시보드'),
    'en': dict(file='sales-demo-en.csv', name='Sales transactions.csv', date='Date', region='Region', channel='Channel', sales='Sales', profit='Profit',
               board='Sales performance', titles=['Sales by region', 'Monthly sales', 'Sales by channel', 'Monthly profit'], zone='UTC', locale='en-US', extra=['Capital region sales.csv', 'Direct channel sales.csv'],
               kpis=['Total sales', 'Total profit', 'Transactions'], detail='Transaction details', report='Sales performance dashboard'),
}
SCREENS = ['data-management', 'chart-builder', 'multiple-charts', 'dashboard-report', 'analysis', 'group-comparison-result', 'qq-result', 'workspace-navigation', 'home', 'data-exploration', 'settings', 'dashboard-builder', 'group-comparison-setup']


def labels(language):
    """Translate a Korean UI label, whether the catalog key is Korean or English."""
    catalog = json.loads((LOCALES / f'{language}.json').read_text())
    korean = json.loads((LOCALES / 'ko.json').read_text())
    def lookup(label):
        if label in catalog: return catalog[label]
        keys = [key for key, value in korean.items() if value == label and key in catalog]
        return catalog[keys[0]] if keys else label
    return lookup


def start_api(directory):
    listener = socket.socket(); listener.bind(('127.0.0.1', 0)); listener.listen()
    url = f'http://127.0.0.1:{listener.getsockname()[1]}'
    env = {**os.environ, 'DATA_VIZ_MODE': 'local', 'DATA_VIZ_DATA_DIR': directory, 'PRISM_STATIC_DIR': str(ROOT / 'frontend/dist'),
           'POLARS_MAX_THREADS': '2', 'OPENBLAS_NUM_THREADS': '1'}
    log = open(Path(directory) / 'api.log', 'w')
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--app-dir', str(ROOT / 'backend'), '--fd', str(listener.fileno())],
                               pass_fds=(listener.fileno(),), env=env, stdout=log, stderr=log)
    listener.close()
    with httpx.Client(trust_env=False) as client:
        for _ in range(150):
            if process.poll() is not None: raise RuntimeError('Disposable API exited during startup')
            try:
                if client.get(url + '/api/ready').status_code == 200: return process, url
            except httpx.HTTPError: pass
            time.sleep(.1)
    raise RuntimeError('API readiness timed out')


def seed(url, language, sample):
    with httpx.Client(base_url=url, trust_env=False, timeout=60) as client:
        profile = client.get('/api/me').json()
        profile['preferences'].update(language=language, theme='light', timezone=sample['zone'], auto_recommend=False)
        client.patch('/api/me', json={k: profile[k] for k in ['display_name', 'preferences', 'revision']}).raise_for_status()
        data = (ROOT / 'docs/product/examples' / sample['file']).read_bytes()
        response = client.post('/api/datasets', files={'file': (sample['name'], data, 'text/csv')}); response.raise_for_status()
        dataset = response.json()['id']
        base = dict(kind='bar', title='', x='', y=sample['sales'], group='', size='', aggregation='sum', bins=15, color='#6c5ce7',
                    filter_column='', filter_op='contains', filter_value='')
        specs = [('bar', sample['region'], sample['sales']), ('line', sample['date'], sample['sales']),
                 ('donut', sample['channel'], sample['sales']), ('area', sample['date'], sample['profit'])]
        widgets = []
        for index, ((kind, x, y), title) in enumerate(zip(specs, sample['titles'])):
            config = dict(base, kind=kind, x=x, y=y, title=title)
            if x == sample['date']: config.update(time_unit='month', time_zone=sample['zone'])
            widgets.append(dict(id=f'chart-{index}', kind='chart', datasetId=dataset, config=config, placed=True,
                                layout=dict(x=(index % 2) * 640, y=(index // 2) * 400, w=624, h=380, z=index + 1)))
        client.put('/api/dashboards/guide-report', json={'name': sample['board'], 'widgets': widgets}).raise_for_status()
        return dataset


def capture(url, language, sample, screens, out):
    L = labels(language)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('PRISM_CHROMIUM_PATH') or shutil.which('chromium'), args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 1440, 'height': 960}, locale=sample['locale'], timezone_id=sample['zone'])
        errors = []; page.on('pageerror', lambda error: errors.append(str(error)))

        def snap(name, blur=True):
            if blur: page.evaluate('document.activeElement?.blur()')
            page.wait_for_timeout(800); page.evaluate('document.fonts.ready')
            expect(page.locator('.loading:visible')).to_have_count(0, timeout=20000)
            image = Image.open(io.BytesIO(page.screenshot(full_page=False)))
            image.save(out / f'{name}.webp', 'WEBP', quality=88, method=6)
            print('Captured', out.name + '/' + name, flush=True)

        def open_dataset():
            page.locator('#library-data-tab').click()
            page.locator('.dataset-list button').filter(has_text=sample['name']).first.click()

        def analysis(category, method):
            navigation_item(page, category).click()
            search = page.locator('.method-picker:visible .picker-search input').first
            search.wait_for(timeout=20000); search.fill(L(method))
            option = page.locator('.method-picker:visible .picker-options button').filter(has=page.get_by_text(L(method), exact=True)).first
            option.wait_for(timeout=20000); option.click()

        def choose_measures(names):
            columns = [sample[key] for key in ('date', 'region', 'channel', 'sales', 'profit')]
            for column in columns:
                box = page.locator('main label').filter(has_text=column).locator('input[type=checkbox]')
                if not box.count(): continue
                wanted = column in names
                if box.first.is_checked() != wanted: box.first.set_checked(wanted)

        def run_analysis():
            run = page.get_by_role('button', name=L('분석 실행'), exact=True)
            expect(run).to_be_enabled(timeout=20000); run.click()
            expect(page.locator('.analysis-results:visible').first).to_be_visible(timeout=60000)
            page.locator('.analysis-results').scroll_into_view_if_needed()

        page.goto(url + '/?view=work'); open_dataset()
        if 'data-management' in screens:
            navigation_item(page, L('데이터 관리')).click()
            page.locator('.management-inventory, main').get_by_role('button').filter(has_text=sample['name']).first.click()
            snap('data-management')
        if 'chart-builder' in screens:
            navigation_item(page, L('차트 빌더')).click()
            page.locator('[data-chart-kind="bar"]').first.click()
            select_value(page.get_by_role('combobox', name=L('범주'), exact=True), sample['region'])
            select_value(page.get_by_role('combobox', name=L('Measure'), exact=True), sample['sales'])
            page.evaluate('window.scrollTo(0,0)')
            snap('chart-builder')
        if 'multiple-charts' in screens:
            navigation_item(page, L('차트 빌더')).click()
            page.locator('[data-chart-kind="line"]').first.click()
            page.get_by_role('button', name=L('Multiple charts'), exact=True).click()
            select_value(page.get_by_role('combobox', name=L('Ordered column'), exact=True), sample['date'])
            choose_measures([sample['sales'], sample['profit']])
            expect(page.locator('.chart-canvas canvas')).to_have_count(2, timeout=30000)
            page.get_by_text(L('Charts per row'), exact=True).first.scroll_into_view_if_needed()
            page.evaluate('window.scrollTo(0, 350)')
            snap('multiple-charts')
        if 'dashboard-report' in screens:
            page.goto(url + '/?view=work&board=guide-report')
            page.get_by_role('button', name=L('보고 보기'), exact=True).click()
            page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=4", timeout=30000)
            snap('dashboard-report')
            page.keyboard.press('Escape')
        if 'analysis' in screens:
            page.goto(url + '/?view=work'); open_dataset()
            navigation_item(page, L('기술통계·분포')).click()
            run_analysis(); snap('analysis')
        if 'group-comparison-setup' in screens:
            page.goto(url + '/?view=work'); open_dataset()
            analysis(L('통계적 추론·검정'), 'Welch ANOVA')
            select_value(page.get_by_role('combobox', name=L('집단 구분 열'), exact=True), sample['region'])
            choose_measures([sample['sales']])
            page.get_by_text(L('분석 설정'), exact=True).first.scroll_into_view_if_needed()
            page.evaluate('window.scrollBy(0, -170)'); snap('group-comparison-setup')
        if 'group-comparison-result' in screens:
            analysis(L('통계적 추론·검정'), 'Welch ANOVA')
            select_value(page.get_by_role('combobox', name=L('집단 구분 열'), exact=True), sample['region'])
            choose_measures([sample['sales']])
            run_analysis(); snap('group-comparison-result')
        if 'qq-result' in screens:
            analysis(L('기술통계·분포'), '정규 Q-Q 그림')
            choose_measures([sample['sales'], sample['profit']])
            run_analysis()
            option = page.locator('.column-result-option-name').filter(has_text=sample['profit']).first
            option.click(); option.scroll_into_view_if_needed(); page.mouse.wheel(0, 200)
            page.wait_for_timeout(1500); snap('qq-result')
        if 'workspace-navigation' in screens:
            rows = (ROOT / 'docs/product/examples' / sample['file']).read_text(encoding='utf-8').splitlines()
            header = rows[0].split(','); region, channel = header.index(sample['region']), header.index(sample['channel'])
            first_region, first_channel = rows[1].split(',')[region], rows[1].split(',')[channel]
            with httpx.Client(base_url=url, trust_env=False, timeout=60) as client:
                for name, keep in ((sample['extra'][0], lambda r: r[region] == first_region), (sample['extra'][1], lambda r: r[channel] == first_channel)):
                    body = '\n'.join([rows[0]] + [line for line in rows[1:] if keep(next(csv.reader([line])))]) + '\n'
                    client.post('/api/datasets', files={'file': (name, body.encode(), 'text/csv')}).raise_for_status()
            page.goto(url + '/?view=work'); open_dataset()
            navigation_item(page, L('데이터 관리')).click()
            page.locator('.management-inventory, main').get_by_role('button').filter(has_text=sample['name']).first.click()
            page.get_by_role('button', name=L('데이터'), exact=True).click()
            page.wait_for_timeout(500); snap('workspace-navigation', blur=False)
        if 'dashboard-builder' in screens:
            lines = (ROOT / 'docs/product/examples' / sample['file']).read_text(encoding='utf-8-sig').splitlines()
            header, rows = lines[0].split(','), [line.split(',') for line in lines[1:]]
            total, profit = sum(float(r[4]) for r in rows), sum(float(r[5]) for r in rows)
            with httpx.Client(base_url=url, trust_env=False, timeout=60) as client:
                dataset = next(d['id'] for d in client.get('/api/datasets').json() if d['name'] == sample['name'])
                widgets = []
                def add(identifier, kind, title, x, y, w, h, **extra):
                    config = dict(kind='bar', title=title, x='', y=sample['sales'], group='', size='', aggregation='sum', bins=15, color='#6c5ce7', filter_column='', filter_op='contains', filter_value='')
                    widgets.append(dict(id=identifier, kind=kind, datasetId=dataset, config=config, placed=True, layout=dict(x=x, y=y, w=w, h=h, z=len(widgets) + 1), **extra))
                for index, (title, value) in enumerate(zip(sample['kpis'], (f'{total:,.1f}', f'{profit:,.1f}', f'{len(rows):,}'))):
                    add(f'kpi-{index}', 'markdown', title, index * 480, 0, 464, 125, content=f'### {title}\n# {value}')
                for index, ((kind, x, y), title) in enumerate(zip([('bar', sample['region'], sample['sales']), ('line', sample['date'], sample['sales']), ('donut', sample['channel'], sample['sales']), ('area', sample['date'], sample['profit'])], sample['titles'])):
                    if index == 3: add('chart-3', 'chart', title, 0, 465, 624, 300)
                    else: add(f'chart-{index}', 'chart', title, index * 480, 145, 464, 300)
                    widgets[-1]['config'].update(kind=kind, x=x, y=y)
                    if x == sample['date']: widgets[-1]['config'].update(time_unit='month', time_zone=sample['zone'])
                add('table', 'table', sample['detail'], 640, 465, 784, 300, tableColumns=[header[1], sample['region'], sample['channel'], sample['sales'], sample['profit']])
                client.put('/api/dashboards/guide-builder', json={'name': sample['report'], 'widgets': widgets}).raise_for_status()
            page.goto(url + '/?view=work&board=guide-builder')
            page.wait_for_function("document.querySelectorAll('.chart-canvas canvas').length>=4", timeout=30000)
            snap('dashboard-builder')
        if 'home' in screens:
            page.goto(url + '/'); page.get_by_text(L('Open workspace'), exact=True).first.wait_for(timeout=20000)
            snap('home')
        if 'data-exploration' in screens:
            page.goto(url + '/?view=work'); open_dataset()
            navigation_item(page, L('데이터 탐색')).click()
            page.get_by_role('tab', name=L('분포'), exact=True).click()
            page.locator('.column-list, main').get_by_role('button').filter(has_text=sample['profit']).first.click()
            page.evaluate('window.scrollTo(0,0)'); snap('data-exploration')
        if 'settings' in screens:
            page.goto(url + '/?view=work')
            page.get_by_role('button', name=L('설정 열기'), exact=True).click()
            page.get_by_role('button', name=L('화면·분석 설정')).first.click()
            snap('settings')
        browser.close()
        if errors: raise AssertionError(errors)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--language', choices=sorted(SAMPLES), required=True)
    parser.add_argument('--screens', nargs='+', choices=SCREENS, default=SCREENS)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    out = args.output or ROOT / f'docs/images/{args.language}-guide'; out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='prism-guide-') as directory:
        process, url = start_api(directory)
        try:
            seed(url, args.language, SAMPLES[args.language])
            capture(url, args.language, SAMPLES[args.language], args.screens, out)
        finally:
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill()


if __name__ == '__main__':
    main()
