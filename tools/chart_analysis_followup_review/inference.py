"""Existing inference settings and saved scalar evidence, not new method IDs."""
import csv
import io
import math
import re
import numpy as np
from scipy import stats
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import measurements
from .helpers import open_analysis,execute_analysis,api_analysis,no_refit


def close(actual,expected):
    tolerance=1e-300 if 0<abs(float(expected))<1e-8 else 1e-11
    assert isinstance(actual,(int,float)) and math.isclose(actual,float(expected),rel_tol=2e-9,abs_tol=tolerance),(actual,expected)


def receipt(result,key):
    if key in result:return result[key]
    children=[r['result'] for r in result.get('column_results',[]) if r.get('status')=='succeeded']
    assert len(children)==1,(key,result.keys())
    return children[0][key]


def inference_checks(review,page,url,client):
    name='Follow-up paired and multivariate reference observations.csv'
    data=measurements();dataset=review.upload(client,name,data)
    rows=list(csv.DictReader(io.StringIO(data.decode())))
    first=np.array([float(row['first']) for row in rows])
    complete=[row for row in rows if row['second']!='']
    differences=np.array([float(row['first'])-float(row['second']) for row in complete])
    open_analysis(page,url,name,'Statistical tests','One-sample t-test',('first',))
    confidence=page.get_by_role('combobox',name='Confidence level',exact=True)
    select_value(confidence,'0.9');_,ninety=execute_analysis(page,client)
    select_value(confidence,'0.99');run,ninety_nine=execute_analysis(page,client)
    a,b=receipt(ninety,'mean_inference'),receipt(ninety_nine,'mean_inference')
    assert a['confidence_level']==.9 and b['confidence_level']==.99
    for r,level in ((a,.9),(b,.99)):
        bounds=stats.t.interval(level,len(first)-1,loc=first.mean(),scale=stats.sem(first))
        close(r['estimate'],first.mean());close(r['ci_lower'],bounds[0]);close(r['ci_upper'],bounds[1])
    close(a['statistic'],b['statistic']);close(a['p_value'],b['p_value'])
    close(a['p_value'],stats.ttest_1samp(first,0).pvalue)
    assert b['ci_lower']<a['ci_lower']<a['ci_upper']<b['ci_upper']
    review.capture(page,'04-requested-confidence-mean-interval.png')
    review.check('Requested90% and99% one-sample intervals match independent Student-t references and widen with confidence while test statistic/p-value remain unchanged')
    _,paired=api_analysis(client,dataset,{'method':'paired_t','features':['first','second'],'confidence_level':.975})
    pair=receipt(paired,'mean_inference');bounds=stats.t.interval(.975,len(differences)-1,loc=differences.mean(),scale=stats.sem(differences))
    assert pair['n_first']==38 and pair['confidence_level']==.975
    close(pair['estimate'],differences.mean());close(pair['ci_lower'],bounds[0]);close(pair['ci_upper'],bounds[1])
    close(pair['p_value'],stats.ttest_1samp(differences,0).pvalue)
    _,welch=api_analysis(client,dataset,{'method':'ttest','features':['first'],'group':'group','confidence_level':.9})
    w=receipt(welch,'mean_inference');x,y=first[:20],first[20:]
    v1,v2=x.var(ddof=1)/len(x),y.var(ddof=1)/len(y);df=(v1+v2)**2/(v1*v1/(len(x)-1)+v2*v2/(len(y)-1))
    half=stats.t.ppf(.95,df)*math.sqrt(v1+v2)
    close(w['estimate'],x.mean()-y.mean());close(w['df'],df)
    close(w['ci_lower'],x.mean()-y.mean()-half);close(w['ci_upper'],x.mean()-y.mean()+half)
    close(w['p_value'],stats.ttest_ind(x,y,equal_var=False).pvalue)
    review.check('Existing paired t uses38 complete matched differences at custom97.5% confidence; existing Welch uses its actual two-group standard error/df and requested90% interval, without new method IDs')
    open_analysis(page,url,name,'Statistical tests','Hotelling T²',('x','z'))
    toggle=page.get_by_role('checkbox',name='Use feature-specific reference means',exact=True);toggle.check()
    ref_x=page.get_by_role('spinbutton',name='Reference mean: x',exact=True)
    with page.expect_response(lambda r:r.url.endswith('/analysis/validate') and r.request.method=='POST' and r.request.post_data_json.get('method')=='hotelling' and r.request.post_data_json.get('null_mean_by_feature',{}).get('x')==1) as incomplete:
        ref_x.fill('1')
    assert incomplete.value.ok and incomplete.value.json()['valid'] is False
    expect(page.locator('.analysis-preflight')).not_to_contain_text('Checking analysis inputs')
    expect(page.locator('.analysis-preflight .error-banner')).to_contain_text(re.compile(r'reference|mapping|selected',re.I))
    expect(ref_x).to_have_value('1');expect(page.get_by_role('button',name='Run analysis',exact=True)).to_be_disabled()
    review.capture(page,'05-hotelling-partial-reference-map-settled.png')
    page.get_by_role('spinbutton',name='Reference mean: z',exact=True).fill('-1.5')
    hotelling_run,hotelling=execute_analysis(page,client);h=receipt(hotelling,'hotelling')
    array=np.array([[float(row['x']),float(row['z'])] for row in rows]);delta=array.mean(axis=0)-[1,-1.5]
    t2=len(array)*delta@np.linalg.solve(np.cov(array,rowvar=False,ddof=1),delta)
    expected_f=(len(array)-2)*t2/(2*(len(array)-1))
    close(h['statistic'],t2);close(h['f_statistic'],expected_f);close(h['p_value'],stats.f.sf(expected_f,2,38))
    assert h['null_source']=='feature_mapping' and h['rank']==h['p']==2 and h['n']==40
    assert {r['feature']:r['reference_mean'] for r in h['features']}=={'x':1,'z':-1.5}
    _,permuted=api_analysis(client,dataset,{'method':'hotelling','features':['z','x'],'null_mean_by_feature':{'x':1,'z':-1.5}})
    close(receipt(permuted,'hotelling')['statistic'],h['statistic'])
    review.capture(page,'06-hotelling-feature-keyed-reference-and-rank.png')
    review.check('A partial Hotelling reference map is specifically rejected before Run without filling values; a complete feature-keyed vector matches an independent full-rank F reference and feature-order permutation')
    widgets=[]
    for i,(identifier,job,view) in enumerate((('mean',run,'summary'),('hotelling',hotelling_run,'table'))):
        widgets.append({'id':identifier,'kind':'analysis','datasetId':dataset,'runId':job,'view':view,'tableIndex':0,'placed':True,'showTitle':False,
            'layout':{'x':i*620,'y':0,'w':600,'h':360,'z':i+1},'config':{'kind':'bar','title':identifier,'x':'x','y':'z'}})
    saved=client.put('/api/dashboards/followup-inference-evidence',json={'name':'Requested inference and null-vector evidence','widgets':widgets});saved.raise_for_status()
    with no_refit(page):
        page.goto(url+'/?board=followup-inference-evidence');page.get_by_role('button',name='View report',exact=True).click()
        expect(page.locator('[data-widget-id="mean"]')).to_be_visible(timeout=30000)
        expect(page.locator('[data-widget-id="hotelling"]').get_by_role('grid')).to_be_visible(timeout=30000)
        review.capture(page,'06b-saved-inference-and-reference-artifacts.png')
    review.check('Existing mean and multivariate-reference artifacts save and restore with their original completed-run evidence and requested settings')
    review.report['inference_reference']={'complete_pair_rows':38,'mean_confidence_levels':[.9,.99],'paired_custom_confidence':.975,
        'hotelling_rows':40,'hotelling_rank':2,'hotelling_reference':{'x':1,'z':-1.5}}
