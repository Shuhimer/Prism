"""Actual protocol assertions shared by selected supporting UI cases."""
import time
from playwright.sync_api import expect
from chart_analysis_followup_review.helpers import (
    actual_grid,api_analysis,diagnostic_render_state,execute_analysis,features,
    no_refit,open_analysis,open_chart,open_dataset,physical_canvas,wait_render_state,
)


def api_chart(client,dataset,config):
    reply=client.post(f'/api/datasets/{dataset}/chart',json=config)
    reply.raise_for_status();return reply.json()


def settled_invalid(page,change,request_matches,error_pattern,input_locator,input_value):
    """Pending-disabled Run is insufficient: require matching completed validation."""
    with page.expect_response(lambda r:r.request.method=='POST'
            and r.url.split('?',1)[0].endswith('/analysis/validate')
            and request_matches(r.request.post_data_json)) as response:
        change()
    assert response.value.ok,response.value.status
    body=response.value.json();assert body['valid'] is False,body
    preflight=page.locator('.analysis-preflight')
    expect(preflight).not_to_contain_text('Checking analysis inputs')
    expect(preflight.locator('.error-banner')).to_contain_text(error_pattern)
    expect(input_locator).to_have_value(str(input_value))
    expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    return body


def assert_grid(canvas,minimum=100,timeout=8):
    deadline=time.monotonic()+timeout;grid=None
    while time.monotonic()<deadline:
        grid=actual_grid(canvas)
        if grid and grid['height']>=minimum:return grid
        time.sleep(.1)
    raise AssertionError(f'Actual plotting grid must be at least{minimum}px high; observed{grid}')


def wait_y_axis_name(canvas,prefix,timeout=8):
    deadline=time.monotonic()+timeout;name=None
    while time.monotonic()<deadline:
        name=canvas.evaluate("""node=>{const e=node.closest('.chart-canvas'),k=Object.keys(e).find(k=>k.startsWith('__reactFiber'));for(let f=e[k];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){const c=h.memoizedState?.current;if(c&&typeof c.getModel==='function'&&c.getDom()===e)return c.getModel().getComponent('yAxis')?.get('name');}return null;}""")
        if isinstance(name,str) and name.startswith(prefix) and 'undefined' not in name:return name
        time.sleep(.1)
    raise AssertionError(f'Expected original measure axis{prefix!r}; actual{name!r}')
