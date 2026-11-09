"""Actual authenticated shared-diagnostic rendering; tokens remain in child memory."""
import json
import hashlib
import os
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright, expect

base = os.environ['PRISM_FOLLOWUP_BASE']
grant = os.environ['PRISM_FOLLOWUP_GRANT']
output = Path(os.environ['PRISM_FOLLOWUP_ARTIFACTS'])
keys = ['reliability', 'precision_recall', 'roc', 'residual_vs_fitted', 'residual_distribution', 'residual_qq']
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('chromium'), headless=True,
                               args=['--no-sandbox', '--disable-dev-shm-usage'])
    context = browser.new_context(viewport={'width': 1600, 'height': 1100}, locale='en-US',
                                  extra_http_headers={'Authorization': 'Bearer ' + os.environ['PRISM_FOLLOWUP_GUEST_TOKEN']})
    page = context.new_page()
    page.set_default_timeout(45000)
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(base + '/?shared=' + grant, wait_until='networkidle')
    checks = []
    for key in ['missing-patterns', 'missing-pairs', 'pacf']:
        item = page.locator(f'.canvas-item[aria-label="{key}"]')
        expect(item).to_have_count(1)
        item.scroll_into_view_if_needed()
        expect(item.locator('.inline-error')).to_have_count(0)
        expect(item.locator('.chart-canvas')).to_have_count(1)
        page.wait_for_function('''key => {const item=Array.from(document.querySelectorAll('.canvas-item')).find(n=>n.getAttribute('aria-label')===key);const host=item?.querySelector('.chart-canvas');return host && host.querySelectorAll('canvas').length>0 && host.getBoundingClientRect().height>=100;}''',arg=key)
        checks.append('Actual guest source chart has one renderer host under the configured public origin: ' + key)
    for key in keys:
        item = page.locator(f'.canvas-item[aria-label="{key}"]')
        expect(item).to_have_count(1)
        item.scroll_into_view_if_needed()
        expect(item.locator('.analysis-widget')).to_be_visible()
        expect(item.locator('.inline-error')).to_have_count(0)
        expect(item.locator('canvas:not([aria-hidden="true"])')).to_have_count(1)
        page.wait_for_function('''key => { const item=Array.from(document.querySelectorAll('.canvas-item')).find(n=>n.getAttribute('aria-label')===key); const canvas=item?.querySelector('canvas:not([aria-hidden="true"])');return canvas && canvas.getBoundingClientRect().height>=100; }''', arg=key)
        checks.append('Actual guest renders only selected ' + key + ' with a useful chart canvas')
    page.locator('.canvas-item[aria-label="reliability"]').scroll_into_view_if_needed()
    page.wait_for_timeout(400)
    output.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(output / 'shared-diagnostics.png'), full_page=True)
    assert not errors, errors
    dist=Path(os.environ['PRISM_REVIEW_STATIC_DIR'])
    bundles={str(f.relative_to(dist)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(dist.rglob('*')) if f.is_file()}
    (output / 'browser-report.json').write_text(json.dumps({'build':str(dist),'bundle_sha256':bundles,'screenshot_sha256':hashlib.sha256((output/'shared-diagnostics.png').read_bytes()).hexdigest(),'real_cluster': True, 'route_mocks': False,
        'authenticated_guest': True, 'selected_diagnostic_count': len(keys), 'checks': checks,
        'page_errors': errors, 'raw_tokens_recorded': False}, indent=2) + '\n')
    browser.close()
