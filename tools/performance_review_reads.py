"""Actual saved-analysis widgets share concurrent reads, without a stale cache."""
import json
from playwright.sync_api import expect
from chart_analysis_followup_review.helpers import api_analysis


def pan_canvas_to_item(page, label):
    """Use a native pointer drag from an actual exposed canvas hit target.

    CanvasBoard deliberately stops pointer propagation inside every widget.
    Query hit testing instead of assuming a stage corner is uncovered; staged
    widget wrappers exist even before their deferred content is mounted.
    """
    stage = page.locator('.canvas-stage')
    point = stage.evaluate("""stage=>{
      const rect=stage.getBoundingClientRect();
      const top=Math.max(0,rect.top)+4,bottom=Math.min(innerHeight,rect.bottom)-4;
      const left=Math.max(0,rect.left)+4,right=Math.min(innerWidth,rect.right)-4;
      for(const y of [bottom-15,bottom-60,(top+bottom)/2,top+15])
        for(const x of [left,right,left+12,right-12,(left+right)/2]){
          if(x<=left-1||x>=right+1||y<=top-1||y>=bottom+1)continue;
          const target=document.elementFromPoint(x,y);
          if(target&&(target===stage||stage.contains(target))&&!target.closest('.canvas-item,button,input,select,textarea'))
            return {x,y,target:target.className,top,bottom};
        }
      throw new Error('No visible blank canvas hit target was found.');
    }""")
    # Deferred children have no data-widget-id yet: callers pass the outer
    # wrapper's accessible title, which remains available before activation.
    item = page.locator('.canvas-item[aria-label=' + json.dumps(label, ensure_ascii=False) + ']')
    target = item.bounding_box()
    assert target, label
    desired = (point['top'] + point['bottom']) / 2
    requested_delta = desired - (target['y'] + target['height'] / 2)
    # Keep input inside the browser viewport; pointer capture still allows the
    # drag to cross the canvas edge. The fixture needs at most one screen pan.
    delta = max(12 - point['y'], min(page.viewport_size['height'] - 12 - point['y'], requested_delta))
    before = page.locator('.canvas-world').evaluate('element=>element.style.transform')
    page.mouse.move(point['x'], point['y'])
    page.mouse.down()
    page.mouse.move(point['x'], point['y'] + delta, steps=24)
    page.mouse.up()
    page.wait_for_function('previous=>document.querySelector(".canvas-world").style.transform!==previous', arg=before)
    return {'start': point, 'delta_y': delta, 'requested_delta_y': requested_delta,
            'before': before, 'after': page.locator('.canvas-world').evaluate('element=>element.style.transform')}


def shared_saved_analysis_checks(review, page, client, url, dataset):
    run_id, result = api_analysis(client, dataset, {
        'method': 'descriptive', 'features': ['feature_000', 'feature_001'],
    })
    assert result.get('tables'), result
    widgets = []
    for index, (identifier, view) in enumerate([
        ('saved-summary', 'summary'), ('saved-table', 'table'), ('saved-summary-two', 'summary'),
    ]):
        widgets.append({
            'id': identifier, 'kind': 'analysis', 'datasetId': dataset,
            'runId': run_id, 'view': view, 'tableIndex': 0, 'placed': True,
            'showTitle': True, 'wide': False,
            'layout': {'x': index * 340, 'y': 0, 'w': 330, 'h': 360, 'z': index + 1},
            'config': {'kind': 'bar', 'title': identifier, 'color': '#6c5ce7'},
        })
    reply = client.put('/api/dashboards/performance-saved-reads', json={
        'name': 'Saved analysis read sharing', 'widgets': widgets,
    })
    reply.raise_for_status()
    calls = []

    def record(request):
        if request.method == 'GET' and request.url.split('?', 1)[0].endswith('/analysis-runs/' + run_id):
            calls.append(request.url)

    page.on('request', record)
    try:
        counts = []
        for _ in range(2):
            page.goto(url + '/?board=performance-saved-reads')
            for widget in widgets:
                expect(page.locator(f'[data-widget-id="{widget["id"]}"] .analysis-widget')).to_be_visible()
            expect(page.locator('[data-widget-id="saved-table"]')).to_contain_text('feature_000')
            counts.append(len(calls))
        assert counts == [1, 2], counts
        review.report['saved_run_requests_after_two_fresh_loads'] = counts
        review.report['saved_run_simultaneous_widgets'] = len(widgets)
        review.capture(page, 'dashboard-saved-read-sharing.png')
        review.check('Three real saved-analysis widgets share one concurrent GET; a fresh page requests the saved run again')
    finally:
        page.remove_listener('request', record)
