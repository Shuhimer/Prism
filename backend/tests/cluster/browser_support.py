"""Shared helpers for opt-in browsers against the disposable cluster."""
import os
from pathlib import Path
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools'))
from browser_navigation import navigation_item


def seed_demo(context,base):
    headers={'Authorization':'Bearer '+os.environ['PRISM_TEST_TOKEN']}
    response=context.request.post(base+'/api/demo',headers=headers)
    assert response.status==202,response.text()
    job=response.json();deadline=time.monotonic()+90
    while job['status'] not in {'succeeded','failed','cancelled'}:
        assert time.monotonic()<deadline,'Demo fixture timed out'
        time.sleep(.2)
        job=context.request.get(base+'/api/jobs/'+job['id'],headers=headers).json()
    assert job['status']=='succeeded',job


def activate_widgets(page,count):
    """Bring every placed widget into view; the canvas defers and pauses off-screen charts."""
    from playwright.sync_api import expect
    items=page.locator('.canvas-item:not(.canvas-background)')
    expect(items).to_have_count(count)
    fit=page.get_by_role('button',name='전체 위젯 맞춤',exact=True)
    if fit.count():
        fit.click()
    else:
        for index in range(count):
            items.nth(index).scroll_into_view_if_needed()
            expect(items.nth(index).locator('.canvas-item-content')).not_to_have_attribute('data-chart-deferred','true')
    return page.locator('.dashboard-widget')
