"""Real API/browser performance contracts for the 30-round service review.

Uses a disposable catalog and synthetic data; does not mock application routes.
Run once with the base build and once with --optimized for behavioral comparisons.
"""
import argparse
import csv
import io
import json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from chart_analysis_review.runtime import Review, chromium
from chart_analysis_followup_review.helpers import open_dataset, physical_canvas
from browser_navigation import navigation_item


def chart_handle(locator):
    return locator.evaluate("""el=>{const key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let f=el[key];f;f=f.return)for(let h=f.memoizedState;h&&typeof h==='object';h=h.next){
        const chart=h.memoizedState?.current;
        if(chart?.getDom?.()===el&&chart.setOption){window.__chart=chart;window.__submissions=0;window.__optionReads=0;window.__actions=[];
          const set=chart.setOption,dispatch=chart.dispatchAction,get=chart.getOption;
          chart.getOption=function(...args){window.__optionReads++;return get.apply(this,args)};
          chart.setOption=function(...args){window.__submissions++;return set.apply(this,args)};
          chart.dispatchAction=function(action,...args){window.__actions.push({type:action.type,batch:action.batch?.length});return dispatch.call(this,action,...args)};
          return true;}}
      return false;}""")


def selection_checks(review,page,url,optimized):
    page.goto(url+'/?board=performance-review')
    expect(page.locator('[data-widget-id="source"] canvas').first).to_be_visible()
    page.get_by_label('The whole widget.',exact=True).click()
    physical_canvas(page,page.locator('[data-widget-id="source"]'),width=360,height=280)
    source=page.locator('[data-widget-id="source"] .chart-canvas')
    expect(source.locator('canvas').first).to_be_visible()
    # Wait for the linked destination and any initial chart layout to settle.
    expect(page.locator('[data-widget-id="target"] canvas').first).to_be_visible()
    page.wait_for_timeout(500)
    assert chart_handle(source)
    counts=[];option_reads=[]
    for index in [0,1]:
        point=source.evaluate("""(el,index)=>{const c=window.__chart;const s=c.getModel().getSeriesByIndex(0),d=s.getData();const raw=d.getRawDataItem(index);const p=c.convertToPixel({seriesIndex:0},[index,Number(raw.value??raw)/2]);return {x:p[0],y:p[1]};}""",index)
        box=source.bounding_box()
        with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/chart') and r.request.post_data_json.get('y')=='feature_001' and bool(r.request.post_data_json.get('cross_filters'))) as response:
            page.mouse.click(box['x']+point['x'],box['y']+point['y'])
        assert response.value.ok
        assert response.value.json()['source_rows'] in [333,334]
        page.wait_for_timeout(150)
        counts.append(page.evaluate('window.__submissions'))
        option_reads.append(page.evaluate('window.__optionReads'))
    review.report['source_chart_submissions_after_clicks']=counts
    review.report['selection_option_reads']=option_reads
    review.report['selection_actions']=page.evaluate('window.__actions')
    if optimized:
        assert counts==[1,1],counts
        assert option_reads[1]==option_reads[0],option_reads
        assert any(action['type']=='highlight' and action.get('batch') for action in review.report['selection_actions'])
    review.capture(page,'dashboard-linked.png')
    review.check('Native chart clicks filter another chart; repeated-selection option submissions are measured')


def screen_checks(review,page,url,optimized):
    navigation_item(page,'Explore data').click()
    expect(page.locator('.virtual-table')).to_be_visible()
    scroller=page.locator('.virtual-table').first
    for top,left in [(160,0),(320,800),(0,0)]:
        scroller.evaluate('(el,p)=>{el.scrollTop=p[0];el.scrollLeft=p[1];el.dispatchEvent(new Event("scroll"));}',[top,left])
        page.wait_for_timeout(150)
    assert page.locator('.virtual-table tbody tr').count()<100
    # Lazy distribution requests must wait until the distribution tab is visited.
    with page.expect_response(lambda r:'/distribution' in r.url and r.request.method=='POST') as response:
        page.get_by_role('tab',name='Distribution',exact=True).click()
    assert response.value.ok
    expect(page.locator('.distribution-detail')).to_be_visible()
    page.get_by_role('searchbox',name='Search columns',exact=True).fill('feature_298')
    expect(page.locator('.distribution-column-label strong')).to_have_text('feature_298')
    page.locator('.distribution-column-label strong').click()
    expect(page.locator('.explorer-detail-heading')).to_contain_text('feature_298')
    review.capture(page,'distribution.png')
    navigation_item(page,'Data preprocessing').click()
    expect(page.locator('.react-flow')).to_be_visible(timeout=30000)
    assert page.locator('.topbar').is_visible()
    navigation_item(page,'Data relationship model').click()
    expect(page.locator('.react-flow')).to_be_visible(timeout=30000)
    page.get_by_role('button',name='Open settings',exact=True).click()
    expect(page.locator('.settings-dialog .settings-navigation')).to_be_visible(timeout=30000)
    page.locator('.settings-dialog > header .icon-button').click()
    expect(page.get_by_role('dialog')).to_have_count(0)
    review.check('Virtual table scroll, lazy column distributions, deferred preprocessing/relationships/settings all remain usable')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dist',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--optimized',action='store_true')
    args=parser.parse_args()
    expect.set_options(timeout=30000)
    review=Review(0,args.dist.resolve(),args.output.resolve());review.report['review']='service-performance'
    try:
        with review.server() as url,review.client(url) as client:
            review.profile(client)
            buf=io.StringIO();writer=csv.writer(buf)
            writer.writerow(['category']+[f'feature_{i:03}' for i in range(299)])
            for row in range(1000):writer.writerow(['ABC'[row%3]]+[(row*(i+1))%10007 for i in range(299)])
            dataset=review.upload(client,'Performance review 300 columns.csv',buf.getvalue().encode())
            widgets=[]
            for index in range(10):
                widgets.append({'id':['source','target'][index] if index<2 else f'chart-{index}',
                    'kind':'chart','datasetId':dataset,'placed':True,'showTitle':True,
                    'layout':{'x':index%3*380,'y':index//3*300,'w':360,'h':280,'z':index+1},
                    'config':{'kind':'bar','title':f'Category metric {index+1}','x':'category','y':f'feature_{index:03}','aggregation':'sum','color':'#6c5ce7'}})
            client.put('/api/dashboards/performance-review',json={'name':'Performance review · ten metrics','widgets':widgets}).raise_for_status()
            with sync_playwright() as playwright:
                browser,page=chromium(playwright,review)
                session=page.context.new_cdp_session(page);session.send('Emulation.setCPUThrottlingRate',{'rate':4})
                try:
                    page.goto(url+'/')
                    expect(page.locator('.home-workspace-select')).to_be_visible()
                    resources=page.evaluate('''performance.getEntriesByType('resource').filter(r=>r.name.includes('/assets/')&&r.name.split('?')[0].endsWith('.js')).map(r=>({name:new URL(r.name).pathname,bytes:r.decodedBodySize}))''')
                    review.report['home_javascript_resources']=resources
                    review.report['home_javascript_bytes']=sum(item['bytes'] for item in resources)
                    if args.optimized:
                        assert not any('/WorkspaceApp-' in item['name'] for item in resources),resources
                    review.check('Home loads successfully and its actual JavaScript transfer is recorded')
                    open_dataset(page,url,'Performance review 300 columns.csv')
                    selection_checks(review,page,url,args.optimized)
                    screen_checks(review,page,url,args.optimized)
                except BaseException:
                    review.capture(page,'failure.png');raise
                finally:browser.close()
        assert not review.report['page_errors'],review.report['page_errors']
    except BaseException as error:
        review.finish(error);raise
    review.finish()
    print(f'Performance browser passed: {len(review.report["checks"])} checks; {review.output}')


if __name__=='__main__':main()
