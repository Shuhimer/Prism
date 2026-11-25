"""Check all analysis method settings at real Chromium zoom on a disposable local server."""
import argparse
import json
import math
import os
import shutil
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from browser_navigation import navigation_item

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from analysis_model_review.cases import frame
from app.features.analytics.methodology import CATEGORIES


def prepare_dataset(page, url, name):
    me = page.request.get(url + '/api/me').json()
    me['preferences'].update(language='en', navigation_position='top', auto_recommend=False)
    response = page.request.patch(url + '/api/me', data={key: me[key] for key in ('display_name', 'preferences', 'revision')})
    assert response.ok, response.text()
    response = page.request.post(url + '/api/datasets', multipart={'file': {
        'name': name, 'mimeType': 'text/csv', 'buffer': frame(1).to_csv(index=False).encode(),
    }})
    assert response.ok, response.text()
    page.goto(url + '/?view=work')
    page.locator('#library-data-tab').click()
    page.locator('.dataset-list button').filter(has_text=name).first.click()


def verify_catalog(page, factor):
    assert abs(page.evaluate('devicePixelRatio') - factor) < .001
    methods = set()
    for category in CATEGORIES:
        navigation_item(page, category['label']).click()
        picker = page.locator('.method-picker:visible').first
        picker.wait_for()
        page.evaluate('() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))')
        expand = picker.locator('.picker-expand')
        if expand.count() and expand.get_attribute('aria-expanded') == 'false':
            expand.click()
        for method in category['methods']:
            button = picker.locator(f'[data-method-id="{method}"]').first
            expect(button).to_be_enabled()
            button.click()
            expect(button).to_have_attribute('aria-pressed', 'true')
            overflows = page.evaluate("""() => {
                const overflow = [];
                for (const selector of ['.analysis-layout .config-panel', '.method-picker']) {
                    const el = document.querySelector(selector);
                    const rect = el.getBoundingClientRect();
                    if (rect.left < -1 || rect.right > innerWidth + 1 || el.scrollWidth > el.clientWidth + 2)
                        overflow.push(selector);
                }
                if (document.documentElement.scrollWidth > innerWidth + 1) overflow.push('page');
                return overflow;
            }""")
            assert not overflows, (factor, method, overflows)
            methods.add(method)
    print(f'{factor:.0%}: {len(methods)} analysis method settings fit the browser viewport.', flush=True)


def visible_summary_rows(page):
    navigation_item(page, 'Descriptive statistics & distributions').click()
    page.locator('[data-method-id="descriptive"]:visible').first.click()
    page.get_by_role('button', name='Run analysis', exact=True).click()
    table = page.locator('.analysis-results .virtual-table').first
    table.wait_for()
    return table.evaluate("""table => {
        const rect = table.getBoundingClientRect();
        const headerBottom = table.querySelector('thead').getBoundingClientRect().bottom;
        return [...table.querySelectorAll('tbody tr')].filter(row => {
            const bounds = row.getBoundingClientRect();
            return bounds.top >= headerBottom - 1 && bounds.bottom <= rect.bottom + 1;
        }).length;
    }""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True, help='Disposable server with the production frontend mounted')
    args = parser.parse_args()
    with sync_playwright() as playwright:
        visible = {}
        for factor in (.8, 2, .5):
            with tempfile.TemporaryDirectory() as profile:
                default = Path(profile) / 'Default'
                default.mkdir()
                # Chromium stores the default page zoom in logarithmic units in its profile.
                level = math.log(factor) / math.log(1.2)
                (default / 'Preferences').write_text(json.dumps({'partition': {'default_zoom_level': {'x': level}}}))
                context = playwright.chromium.launch_persistent_context(
                    profile, executable_path=shutil.which('chromium'), no_viewport=True,
                    args=['--no-sandbox', '--window-size=1440,1000'],
                )
                try:
                    page = context.pages[0]
                    prepare_dataset(page, args.url.rstrip('/'), f'Analysis reflow {os.getpid()} {factor}.csv')
                    verify_catalog(page, factor)
                    if factor <= 1:
                        visible[factor] = visible_summary_rows(page)
                        if factor == .5:
                            assert page.evaluate("document.querySelector('.analysis-workbench').closest('main').clientWidth > innerWidth * .85")
                finally:
                    context.close()
        assert visible[.5] > visible[.8] > 0, visible
        print(f"Summary rows fully visible at 80% and 50%: {visible[.8]}, {visible[.5]}")


if __name__ == '__main__':
    main()
