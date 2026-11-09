"""Exact missingness/co-availability and fixed-estimator PACF UI checks."""
import csv
import io
import math
import numpy as np
from scipy.linalg import toeplitz
from scipy.stats import norm
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import missingness,series
from .helpers import open_chart,features


def chart_checks(review,page,url,client):
    missingness_checks(review,page,url,client)
    pacf_checks(review,page,url,client)


def missingness_checks(review,page,url,client):
    name='Follow-up typed NULL versus observed invalid values.parquet'
    dataset=review.upload(client,name,missingness())
    dimensions=['alpha','beta','gamma']
    config={'kind':'missingness','title':'Joint NULL evidence','dimensions':dimensions,'missingness_view':'patterns'}
    reply=client.post(f'/api/datasets/{dataset}/chart',json=config);reply.raise_for_status();body=reply.json();m=body['missingness']
    assert m['source_rows']==8 and m['all_observed_rows']==3 and m['all_missing_rows']==1
    assert m['finite_numeric_complete_rows']==1 and not m['sampled'] and not body.get('selections')
    assert {r['column']:r['null_count'] for r in m['marginals']}=={'alpha':3,'beta':2,'gamma':3}
    numeric=next(r for r in m['marginals'] if r['column']=='beta')
    assert numeric['nan_count']==1 and numeric['positive_infinity_count']==1
    assert {row['mask']:row['count'] for row in m['patterns']}=={0:3,1:1,2:1,4:1,5:1,7:1}
    open_chart(page,url,name,'Joint missingness');features(page,dimensions)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    expect(page.get_by_label('Aggregation',exact=True)).to_have_count(0)
    details=page.locator('.distribution-data');details.locator('summary').click()
    expect(details).to_contain_text('8')
    review.capture(page,'01-missingness-exact-null-patterns-and-policy.png')
    review.check('The actual NULL-pattern chart distinguishes native NULL from observed blank/NaN/Infinity on all8 rows; exact intersections, marginals and finite-complete denominators agree independently')
    # All-missing fields remain selectable, rather than disappearing as unusable measures.
    features(page,(*dimensions,'all_missing'))
    expect(page.locator('.feature-selector').get_by_role('checkbox',name='all_missing',exact=True)).to_be_checked()
    all_missing=client.post(f'/api/datasets/{dataset}/chart',json={**config,'dimensions':[*dimensions,'all_missing']});all_missing.raise_for_status()
    assert all_missing.json()['missingness']['all_observed_rows']==0
    assert next(row for row in all_missing.json()['missingness']['marginals'] if row['column']=='all_missing')['null_count']==8
    features(page,dimensions)
    view=page.get_by_role('combobox',name='Missingness view',exact=True)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('missingness_view')=='co_missing') as switched:
        select_value(view,'co_missing')
    assert switched.value.ok;matrix=switched.value.json();assert len(matrix['data'])==9
    pair=next(p for p in matrix['missingness']['pairs'] if p['row']=='alpha' and p['column']=='beta')
    assert (pair['co_missing_count'],pair['pairwise_observed_count'],pair['pairwise_complete_count'],pair['denominator'])==(1,4,2,8)
    assert not matrix.get('selections')
    review.capture(page,'02-co-missing-and-pairwise-availability.png')
    review.check('Co-missing and pairwise observed/finite-complete counts stay separately named; all-missing columns remain selectable and informational cells create no unsupported native source filters')
    page.wait_for_load_state('networkidle');review.exports(page)
    review.report['checks'][-1]+=' (joint missingness)'
    filtered=client.post(f'/api/datasets/{dataset}/chart',json={**config,'filter_column':'alpha','filter_op':'contains','filter_value':'A'})
    filtered.raise_for_status();assert filtered.json()['missingness']['source_rows']==2
    # A genuinely high-pattern source proves honest omitted intersections/rows.
    columns=[f'p{i}' for i in range(6)];lines=[','.join(columns)]
    for mask in range(64):lines.append(','.join('' if mask&(1<<i) else '1' for i in range(6)))
    large_name='Follow-up all64 exact NULL intersections.csv'
    large=review.upload(client,large_name,('\n'.join(lines)+'\n').encode())
    output=client.post(f'/api/datasets/{large}/chart',json={'kind':'missingness','dimensions':columns,'missingness_view':'patterns'});output.raise_for_status();patterns=output.json()
    assert len(patterns['data'])==30 and len(patterns['missingness']['patterns'])==64
    assert patterns['missingness']['omitted_pattern_count']==34 and patterns['missingness']['omitted_row_count']==34
    assert sum(row['count'] for row in patterns['missingness']['patterns'])==64
    assert all(row['label']!='Other' for row in patterns['data'])
    open_chart(page,url,large_name,'Joint missingness');features(page,columns)
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    detail=page.locator('.distribution-data');detail.locator('summary').click()
    expect(detail).to_contain_text('34',timeout=30000)
    review.capture(page,'03-missingness-leading-patterns-exact-omissions.png')
    review.check('All64 native intersections remain exact while30 displayed patterns disclose34 omitted patterns/rows without a synthetic Other; incoming source filters recompute the actual denominator')
    review.report['missingness_fixture']={'rows':8,'null_counts':{'alpha':3,'beta':2,'gamma':3},'all_observed_rows':3,'finite_numeric_complete_rows':1,
        'high_pattern_source_rows':64,'displayed_patterns':30,'omitted_patterns':34,'omitted_rows':34}


def pacf_checks(review,page,url,client):
    name='Follow-up regular conditional-lag observations.csv';raw=series()
    dataset=review.upload(client,name,raw)
    config={'kind':'pacf','title':'Conditional lag dependence','x':'time','y':'value','pacf_lags':8,'series_scope':'full','series_grid':'elapsed'}
    reply=client.post(f'/api/datasets/{dataset}/chart',json=config);reply.raise_for_status();body=reply.json();p=body['pacf']
    assert p['n']==96 and p['effective_lags']==8 and p['estimator']=='biased_yule_walker_durbin_levinson'
    values=np.array([float(row['value']) for row in csv.DictReader(io.StringIO(raw.decode()))]);z=values-values.mean()
    covariance=np.array([np.dot(z[k:],z[:len(z)-k])/len(z) for k in range(9)])
    for lag in range(1,9):
        expected=np.linalg.solve(toeplitz(covariance[:lag]),covariance[1:lag+1])[-1]
        actual=next(row['value'] for row in body['data'] if row['lag']==lag)
        assert math.isclose(actual,float(expected),rel_tol=2e-9,abs_tol=2e-11),(lag,actual,expected)
    assert math.isclose(p['reference_band']['upper'],norm.ppf(.975)/math.sqrt(96),rel_tol=1e-10)
    assert not body.get('selections')
    open_chart(page,url,name,'Partial autocorrelation (PACF)')
    select_value(page.get_by_role('combobox',name='Order column',exact=True),'time')
    select_value(page.get_by_role('combobox',name='Measured column (numeric)',exact=True),'value')
    lag_input=page.get_by_role('spinbutton',name='Maximum lag',exact=True)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='pacf' and r.request.post_data_json.get('pacf_lags')==8) as rendered:
        lag_input.fill('8')
    assert rendered.value.ok and rendered.value.json()['pacf']['effective_lags']==8
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    detail=page.locator('.distribution-data');detail.locator('summary').click()
    expect(detail.get_by_role('grid')).to_have_attribute('aria-rowcount','10')
    review.capture(page,'04-pacf-fixed-estimator-and-pointwise-reference.png')
    review.check('PACF of96 ordered observations matches independent direct Toeplitz solves at all8 lags and shows the qualified pointwise white-noise reference, rather than relabeling ACF')
    page.wait_for_load_state('networkidle');review.exports(page);review.report['checks'][-1]+=' (PACF)'
    select_value(page.get_by_role('combobox',name='Series scope',exact=True),'latest')
    window=page.get_by_role('spinbutton',name='Series window rows',exact=True)
    with page.expect_response(lambda r:'/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('kind')=='pacf' and r.request.post_data_json.get('series_window_rows')==32) as windowed:
        window.fill('32')
    assert windowed.value.ok and windowed.value.json()['pacf']['n']==32
    with page.expect_response(lambda r:'/api/dashboards/' in r.url and r.request.method=='PUT') as saved:
        page.get_by_role('button',name='Send to dashboard',exact=True).click()
    assert saved.value.ok
    last=next(w for w in reversed(saved.value.request.post_data_json['widgets']) if w.get('config',{}).get('kind')=='pacf')
    assert last['config']['series_scope']=='latest' and last['config']['series_window_rows']==32
    assert not windowed.value.json().get('selections')
    review.capture(page,'04b-pacf-latest-contiguous-cohort.png')
    review.check('Latest32 is a declared contiguous PACF cohort saved through the UI, with no random row selection or invented lag-to-source predicate')
    constant=review.upload(client,'Follow-up constant PACF.csv',b'time,value\n2024-01-01,7\n2024-01-02,7\n2024-01-03,7\n')
    unavailable=client.post(f'/api/datasets/{constant}/chart',json={**config,'pacf_lags':1});unavailable.raise_for_status()
    assert unavailable.json()['pacf']['status']=='unavailable_constant'
    assert all(row['value'] is None for row in unavailable.json()['data'])
    open_chart(page,url,'Follow-up constant PACF.csv','Partial autocorrelation (PACF)')
    select_value(page.get_by_role('combobox',name='Order column',exact=True),'time')
    select_value(page.get_by_role('combobox',name='Measured column (numeric)',exact=True),'value')
    with page.expect_response(lambda r:f'/api/datasets/{constant}/chart' in r.url and r.request.method=='POST' and r.request.post_data_json.get('pacf_lags')==1) as constant_rendered:
        page.get_by_role('spinbutton',name='Maximum lag',exact=True).fill('1')
    assert constant_rendered.value.ok and constant_rendered.value.json()['pacf']['status']=='unavailable_constant'
    constant_canvas=page.locator('.chart-preview canvas').first;expect(constant_canvas).to_be_visible(timeout=30000)
    state=constant_canvas.evaluate("""node=>{
      const el=node.closest('.chart-canvas'),key=Object.keys(el).find(k=>k.startsWith('__reactFiber'));
      for(let fiber=el[key];fiber;fiber=fiber.return)for(let hook=fiber.memoizedState;hook&&typeof hook==='object';hook=hook.next){
       const chart=hook.memoizedState?.current;if(chart&&typeof chart.getModel==='function'&&chart.getDom()===el){
        const graphical=chart.getOption().graphic||[],entries=(Array.isArray(graphical)?graphical:[graphical]).flatMap(item=>item.elements||[item]);
        let visibleBars=0;for(const series of chart.getModel().getSeries())if(series.subType==='bar'){const data=series.getData();for(let i=0;i<data.count();i++)if(data.getItemGraphicEl(i))visibleBars++;}
        return {texts:entries.map(item=>item.style?.text).filter(Boolean),visibleBars};
       }
      }return null;
    }""")
    assert state and state['visibleBars']==0 and any('unavailable' in str(text).lower() for text in state['texts']),state
    constant_detail=page.locator('.distribution-data');constant_detail.locator('summary').click()
    expect(constant_detail).to_contain_text('No observed variation')
    review.report['constant_pacf_renderer']=state
    review.capture(page,'04c-pacf-constant-unavailable-not-zero.png')
    gaps=raw.decode().splitlines();gapped=review.upload(client,'Follow-up gapped PACF.csv',('\n'.join(gaps[:20]+gaps[21:])+'\n').encode())
    irregular=client.post(f'/api/datasets/{gapped}/chart',json=config)
    assert irregular.status_code==422 and any(word in irregular.text.lower() for word in ('regular','gap','cadence'))
    review.check('A constant PACF remains explicitly unavailable instead of zero bars, while a missing selected time step is rejected rather than dropped or interpolated')
    review.report['pacf_reference']={'full_rows':96,'tested_lags':8,'latest_rows':32,'reference':'Direct biased covariance Toeplitz solves','outgoing_selections':0}
