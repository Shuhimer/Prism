"""Real API regression for dashboard chart A → B → A result reuse."""
import argparse
import re
from io import BytesIO
from PIL import Image, ImageChops
from pathlib import Path
from chart_analysis_review.runtime import Review, chromium
from playwright.sync_api import expect, sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--dist', type=Path, default=Path('frontend/dist'))
parser.add_argument('--output', type=Path, default=Path('/tmp/prism-dashboard-filter-cache'))
args = parser.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
review = Review(0, args.dist.resolve(), args.output.resolve())

with review.server() as url, review.client(url) as api, sync_playwright() as pw:
    profile = api.get('/api/me').json()
    profile['preferences'].update(language='en', theme='light', auto_recommend=False)
    api.patch('/api/me', json={key: profile[key] for key in ('display_name', 'preferences', 'revision')}).raise_for_status()
    raw = 'group,segment,amount\n' + ''.join(
        f'{"ABC"[index % 3]},{"xyz"[index % 3]},{100 + index % 17}\n' for index in range(90)
    )
    uploaded = api.post('/api/datasets', files={'file': ('filter-cache.csv', raw.encode())}, timeout=120)
    uploaded.raise_for_status()
    dataset_id = uploaded.json()['id']
    widgets = [
        {'id': 'source', 'kind': 'chart', 'datasetId': dataset_id,
         'config': {'kind': 'bar', 'x': 'group', 'y': 'amount', 'title': 'Selection source', 'aggregation': 'sum'},
         'placed': True, 'wide': False, 'layout': {'x': 0, 'y': 0, 'w': 520, 'h': 380, 'z': 1}},
        {'id': 'target', 'kind': 'chart', 'datasetId': dataset_id,
         'config': {'kind': 'bar', 'x': 'segment', 'y': 'amount', 'title': 'Filtered target', 'aggregation': 'sum'},
         'placed': True, 'wide': False, 'layout': {'x': 540, 'y': 0, 'w': 520, 'h': 380, 'z': 2}},
    ]
    response = api.put(url + '/api/dashboards/filter-cache-qa', json={'name': 'Filter cache QA', 'widgets': widgets})
    response.raise_for_status()
    browser, page = chromium(pw, review)
    chart_requests = []
    page.on('request', lambda request: chart_requests.append(request.post_data_json) if request.method == 'POST' and request.url.endswith('/chart') else None)
    page.goto(url + '/?board=filter-cache-qa')
    source = page.locator('[data-widget-id="source"]')
    target = page.locator('[data-widget-id="target"]')
    expect(source.locator('.chart-canvas')).to_be_visible(timeout=30_000)
    expect(target.locator('.chart-canvas')).to_be_visible(timeout=30_000)
    # Wait for both initial chart calls to complete before counting filter transitions.
    expect(target.locator('.widget-status')).to_have_count(0)
    page.wait_for_timeout(600)
    source.hover()
    source.get_by_role('button', name=re.compile(r'^(Select items|Choice of item)$')).click()
    selector = source.get_by_role('combobox')
    expect(selector).to_be_visible()
    labels = selector.locator('option').all_text_contents()
    a = next(label for label in labels if 'A' in label)
    b = next(label for label in labels if 'B' in label)
    base_count = len(chart_requests)

    def choose(label):
        selector.select_option(label=label)
        expect(page.locator('.filter-chip')).to_be_visible(timeout=10_000)

    choose(a)
    expect(target.locator('.chart-canvas')).to_be_visible(timeout=20_000)
    page.wait_for_timeout(900)
    image_a = Image.open(BytesIO(target.locator('.chart-canvas').screenshot())).convert('RGB')
    choose(b)
    page.wait_for_timeout(900)
    image_b = Image.open(BytesIO(target.locator('.chart-canvas').screenshot())).convert('RGB')
    after_b = len(chart_requests)
    choose(a)
    page.wait_for_timeout(900)
    image_a_again = Image.open(BytesIO(target.locator('.chart-canvas').screenshot())).convert('RGB')
    after_a_again = len(chart_requests)
    assert ImageChops.difference(image_a, image_b).getbbox() is not None, 'The A and B filtered target charts should differ'
    assert ImageChops.difference(image_a, image_a_again).getbbox() is None, 'Returning to A rendered a different chart from the original A result'
    assert after_b == base_count + 2, (base_count, after_b, chart_requests)
    assert after_a_again == after_b, f'Returning to A refetched the same query: {after_a_again} requests'
    target_filters = [request.get('cross_filters', []) for request in chart_requests if request.get('x') == 'segment']
    assert len(target_filters) == 3, target_filters
    assert target_filters[-2][0]['values'] == ['A'] and target_filters[-1][0]['values'] == ['B'], target_filters
    assert not review.report['page_errors'], review.report['page_errors']
    review.check('Dashboard target chart reused result A after filter switch A → B → A; exact cross-filter values were kept separate')
    browser.close()
    print(f'PASS: target API calls {len(target_filters)} initial/A/B and none on return A; source choices {a!r} → {b!r} → {a!r}')
