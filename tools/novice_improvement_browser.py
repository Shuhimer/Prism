"""Korean novice-path regression for numeric summaries, guided comparisons and chart titles.

Uses an isolated local API and disposable datasets. Captures default to
/tmp/prism-novice-improvement/after; pass --output to choose another folder.
"""
import argparse
import csv
import io
from pathlib import Path
import sys
import time

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from browser_navigation import navigation_item
from chart_analysis_review.runtime import Review, chromium


def sample_data():
    rows = ['날짜,월,지역,채널,매출,이익']
    for index in range(12):
        region = '서울' if index < 6 else '부산'
        month_index = index % 6 + 1
        date = f'2025-{month_index:02d}-{index + 1:02d}'
        month = f'2025-{month_index:02d}'
        channel = '온라인' if index % 2 == 0 else '매장'
        base = 100 if region == '서울' else 220
        sales = base + (index % 6) * 10
        profit = sales // 5
        rows.append(f'{date},{month},{region},{channel},{sales},{profit}')
    return ('\n'.join(rows) + '\n').encode()


def bundled_data():
    return (ROOT / 'docs/product/examples/sales-demo.csv').read_bytes()


def expected_group_summary(raw):
    groups = {}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        entry = groups.setdefault(row['지역'], {'count': 0, 'sum': 0.0})
        entry['count'] += 1
        entry['sum'] += float(row['매출'])
    return {label: (entry['count'], entry['sum'] / entry['count']) for label, entry in groups.items()}


def open_guide(page):
    nav = page.locator('.hierarchical-navigation')
    expect(nav).to_be_visible(timeout=15000)
    trigger = nav.locator(':scope > button').nth(2)
    if trigger.get_attribute('aria-expanded') != 'true':
        trigger.click()
    page.locator('#workspace-navigation-popup').get_by_role(
        'button', name='분석 길잡이', exact=True
    ).click()
    expect(page.locator('.analysis-guide')).to_be_visible(timeout=15000)


def choose_guide(page, answer):
    option = page.locator(f'[data-guide-option="{answer}"]')
    expect(option).to_be_visible(timeout=15000)
    option.click()


def dismiss_notice(page):
    notice = page.locator('.toast')
    if notice.is_visible():
        notice.get_by_role('button', name='알림 닫기', exact=True).click()


def select_search_option(page, label, value):
    control = page.get_by_role('combobox', name=label, exact=True)
    control.click()
    control.fill(value)
    option = page.get_by_role('option').filter(has_text=value).first
    expect(option).to_be_visible(timeout=10000)
    option.click()


def execute_korean_analysis(page, client):
    button = page.get_by_role('button', name='분석 실행', exact=True)
    expect(button).to_be_enabled(timeout=30000)
    with page.expect_response(lambda response: '/analysis?background=true' in response.url) as submitted:
        button.click()
    response = submitted.value
    assert response.ok, response.text()
    identifier = response.json()['id']
    deadline = time.monotonic() + 60
    while time.monotonic() < deadline:
        job = client.get('/api/jobs/' + identifier).json()
        assert job['status'] not in {'failed', 'cancelled'}, job
        if job['status'] == 'succeeded':
            expect(page.locator('.analysis-meta')).to_be_visible(timeout=30000)
            return job
        time.sleep(.1)
    raise AssertionError('Analysis job did not complete within the browser acceptance budget')


def check_distribution_handoff(page, client):
    def select_column(name):
        navigation_item(page, '데이터 탐색').click()
        page.get_by_role('tab', name='분포', exact=True).click()
        page.locator('.distribution-column-card').filter(has=page.get_by_text(name, exact=True)).click()
        expect(page.locator('.distribution-detail h3')).to_have_text(name)

    select_column('이익')
    page.get_by_role('combobox', name='조회 기준', exact=True).select_option('first')
    page.get_by_role('spinbutton', name='조회 행 수', exact=True).fill('10')
    page.get_by_role('button', name='적용', exact=True).click()
    expect(page.locator('.explorer-coverage')).to_contain_text('10 / 1,440')
    page.get_by_role('button', name='컬럼 요약', exact=True).click()
    expect(page.locator('.feature-option:has(input:checked)')).to_have_text(['이익'])
    execute_korean_analysis(page, client)
    expect(page.locator('.analysis-results .result-interpretation')).to_contain_text('이익')
    expect(page.locator('.analysis-meta')).to_contain_text('1,440 사용 행')

    for name, kind in [('이익', 'histogram'), ('지역', 'bar'), ('날짜', 'bar')]:
        select_column(name)
        with page.expect_response(lambda r: r.url.split('?')[0].endswith('/chart') and
                                  r.request.method == 'POST' and r.request.post_data_json.get('y') == name) as sent:
            page.get_by_role('button', name='분포 차트 만들기', exact=True).click()
        response = sent.value
        assert response.ok, response.text()
        request, chart = response.request.post_data_json, response.json()
        assert chart['kind'] == kind and chart['source_rows'] == 1440
        if kind == 'histogram':
            assert chart['histogram']['valid_rows'] == 1440
        else:
            assert request['x'] == name and request['aggregation'] == 'count'
            if name == '지역':
                assert len(chart['data']) == 4 and all(row['value'] == 360 for row in chart['data'])
            else:
                assert chart['x_axis_type'] == 'time'


def run(dist, output):
    review = Review(1, dist.resolve(), output.resolve())
    review.report['cycle'] = 'novice-comparison'
    review.theme = 'light'
    try:
        with review.server() as url, review.client(url) as client:
            review.profile(client)
            profile = client.get('/api/me').json()
            profile['preferences'].update(language='ko', theme='light', auto_recommend=False)
            client.patch('/api/me', json={key: profile[key] for key in
                                         ('display_name', 'preferences', 'revision')}).raise_for_status()
            sales_data = bundled_data()
            expected_groups = expected_group_summary(sales_data)
            review.upload(client, 'sales-demo.csv', sales_data)
            review.upload(client, 'two-regions.csv', sample_data())
            with sync_playwright() as playwright:
                browser, page = chromium(playwright, review)
                try:
                    page.set_viewport_size({'width': 1440, 'height': 1050})
                    page.goto(url + '/?view=work', wait_until='networkidle')
                    dataset = page.locator('.dataset-list button').filter(has_text='sales-demo.csv')
                    expect(dataset).to_be_visible(timeout=30000)
                    dataset.click()
                    expect(dataset).to_have_attribute('aria-current', 'true')

                    # Automatic chart title follows dimension changes; a manually authored
                    # title equal to the prior automatic text remains authored after remapping.
                    navigation_item(page, '차트 빌더').click()
                    title = page.get_by_role('textbox', name='차트 제목', exact=True)
                    expect(title).to_have_value('날짜별 매출 합계', timeout=30000)
                    expect(page.locator('.chart-preview h2')).to_have_text('날짜별 매출 합계')
                    select_search_option(page, '범주', '지역')
                    expect(title).to_have_value('지역별 매출 합계')
                    expect(page.locator('.chart-preview h2')).to_have_text('지역별 매출 합계')
                    page.get_by_label('집계 방식', exact=True).select_option('mean')
                    expect(title).to_have_value('지역별 매출 평균')
                    expect(page.locator('.chart-preview h2')).to_have_text('지역별 매출 평균')
                    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
                    review.capture(page, '01-chart-title-auto-updates.png')
                    title.fill('지역별 매출 합계')
                    select_search_option(page, '측정값', '이익')
                    expect(title).to_have_value('지역별 매출 합계')
                    expect(page.locator('.chart-preview h2')).to_have_text('지역별 매출 합계')
                    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
                    review.capture(page, '01-chart-title-auto-vs-manual.png')
                    review.report['chart_title_checks'] = [
                        '날짜별 매출 합계', '지역별 매출 합계', '지역별 매출 평균',
                        'manual title 지역별 매출 합계 preserved after measure change',
                    ]

                    check_distribution_handoff(page, client)

                    # Descriptive interpretation prioritizes varying numeric business
                    # measures while preserving the complete result table's schema order.
                    navigation_item(page, '데이터 관리').click()
                    expect(page.get_by_role('button', name='기초 통계 분석', exact=True)).to_be_visible()
                    page.get_by_role('button', name='기초 통계 분석', exact=True).click()
                    config = page.locator('.config-panel')
                    expect(config).to_be_visible(timeout=30000)
                    for column in ('날짜', '월', '지역', '채널', '매출', '이익'):
                        checkbox = config.locator('.feature-option').filter(has_text=column).get_by_role('checkbox')
                        if not checkbox.is_checked():
                            checkbox.check()
                    review.capture(page, '02-descriptive-priority-setup.png')
                    execute_korean_analysis(page, client)
                    result = page.locator('.analysis-results')
                    expect(result).to_be_visible(timeout=30000)
                    interpretation = result.locator('.result-interpretation')
                    expect(interpretation).to_contain_text('매출')
                    expect(interpretation).to_contain_text('이익')
                    paragraphs = interpretation.locator('p').all_inner_texts()
                    business_readings = [text for text in paragraphs if '매출:' in text or '이익:' in text]
                    assert len(business_readings) == 2, paragraphs
                    assert '매출:' in business_readings[0] and '이익:' in business_readings[1], paragraphs
                    assert paragraphs[-1] not in business_readings, paragraphs
                    table = result.locator('.analysis-result-table')
                    rows = [row.splitlines() for row in table.locator('tbody tr').all_inner_texts()]
                    columns = [row[1] for row in rows]
                    assert columns == ['날짜', '월', '지역', '채널', '매출', '이익'], columns
                    review.report['descriptive_interpretation'] = paragraphs
                    review.report['descriptive_result_table_column_order'] = columns
                    review.capture(page, '03-descriptive-priority-result.png')

                    # Purpose guide configures the bundled four-region Welch comparison.
                    open_guide(page)
                    for answer in ('compare', 'numeric', 'independent', 'many'):
                        choose_guide(page, answer)
                    method = page.locator('[data-guide-method="welch_anova"]')
                    expect(method).to_be_visible(timeout=15000)
                    method.click()
                    expect(page.locator('.analysis-settings-heading')).to_be_visible(timeout=30000)
                    select_search_option(page, '집단 구분 열', '지역')
                    feature = page.locator('.feature-option').filter(has_text='매출').get_by_role('checkbox')
                    feature.check()
                    question = page.locator('.comparison-question')
                    expect(question).to_contain_text('매출')
                    expect(question).to_contain_text('지역')
                    expect(page.locator('.analysis-settings-heading').get_by_role('button', name='분석 실행')).to_be_enabled(timeout=30000)
                    dismiss_notice(page)
                    review.capture(page, '04-guided-four-region-group-and-measure.png')
                    execute_korean_analysis(page, client)
                    result = page.locator('.analysis-results')
                    expect(result).to_be_visible(timeout=30000)
                    means = result.locator('section[data-group-means]')
                    expect(means).to_be_visible(timeout=30000)
                    expect(means.locator('h3')).to_contain_text('매출')
                    expect(means.locator('h3')).to_contain_text('지역')
                    actual_groups = {}
                    for row in means.locator('dl > div').all():
                        label = row.locator('dt').inner_text()
                        mean_text = row.locator('dd > strong').inner_text().replace(',', '')
                        count_text = row.locator('dd > small').inner_text()
                        actual_groups[label] = (int(''.join(ch for ch in count_text if ch.isdigit())), float(mean_text))
                    assert actual_groups.keys() == expected_groups.keys(), (actual_groups, expected_groups)
                    for label, (count, mean) in expected_groups.items():
                        actual_count, actual_mean = actual_groups[label]
                        assert actual_count == count, (label, actual_count, count)
                        assert abs(actual_mean - mean) < 1e-6, (label, actual_mean, mean)
                    plain_language = result.locator('.result-interpretation')
                    expect(plain_language).to_contain_text('지역에 따라 매출 평균')
                    assert ('근거가 있습니다' in plain_language.inner_text() or
                            '근거가 충분하지 않습니다' in plain_language.inner_text()), plain_language.inner_text()
                    review.report['welch_anova_four_region_summary'] = {
                        label: {'valid_rows': count, 'mean': mean}
                        for label, (count, mean) in actual_groups.items()
                    }
                    review.report['welch_anova_interpretation'] = plain_language.inner_text()
                    dismiss_notice(page)
                    review.capture(page, '05-welch-four-region-means-and-interpretation.png')

                    # A separate two-level dataset verifies the novice can assign the
                    # same explicit roles on the Welch t-test route as well.
                    second_dataset = page.locator('.dataset-list button').filter(has_text='two-regions.csv')
                    second_dataset.click()
                    expect(second_dataset).to_have_attribute('aria-current', 'true')
                    open_guide(page)
                    for answer in ('compare', 'numeric', 'independent', 'two'):
                        choose_guide(page, answer)
                    method = page.locator('[data-guide-method="ttest"]')
                    expect(method).to_be_visible(timeout=15000)
                    method.click()
                    expect(page.locator('.analysis-settings-heading')).to_be_visible(timeout=30000)
                    select_search_option(page, '집단 구분 열', '지역')
                    page.locator('.feature-option').filter(has_text='매출').get_by_role('checkbox').check()
                    expect(page.locator('.comparison-question')).to_contain_text('매출')
                    expect(page.locator('.comparison-question')).to_contain_text('지역')
                    review.capture(page, '06-guided-two-group-setup.png')
                    execute_korean_analysis(page, client)
                    two_group = page.locator('.analysis-results')
                    expect(two_group.locator('section[data-group-means]')).to_be_visible(timeout=30000)
                    for region in ('서울', '부산'):
                        expect(two_group.locator('section[data-group-means] dl')).to_contain_text(region)
                    expect(two_group.locator('.result-interpretation')).to_contain_text('지역에 따라 매출 평균')
                    review.report['welch_t_two_group_summary'] = two_group.locator('section[data-group-means]').inner_text()
                    review.report['welch_t_interpretation'] = two_group.locator('.result-interpretation').inner_text()
                    review.capture(page, '07-two-group-plain-language-result.png')

                    page.set_viewport_size({'width': 390, 'height': 844})
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile result overflows horizontally'
                    review.capture(page, '08-mobile-group-result.png')
                    assert not review.report['page_errors'], review.report['page_errors']
                    review.check('Korean 1440px chart title provenance, numeric summary priority, guided grouping/measure, plain-language comparison and mobile result verified against disposable API')
                finally:
                    browser.close()
    except BaseException as error:
        review.finish(error)
        raise
    else:
        review.finish()
        print(f'Novice improvement browser checks passed; artifacts: {output}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist', type=Path, default=ROOT / 'frontend/dist')
    parser.add_argument('--output', type=Path, default=Path('/tmp/prism-novice-improvement/after'))
    args = parser.parse_args()
    if not (args.dist / 'index.html').is_file():
        parser.error(f'Frontend build missing: {args.dist}')
    run(args.dist, args.output)


if __name__ == '__main__':
    main()
