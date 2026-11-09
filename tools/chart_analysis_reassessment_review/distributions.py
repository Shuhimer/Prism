"""Actual corrected distribution and percent charts, plus analysis parity."""
import math
from playwright.sync_api import expect
from browser_inputs import select_value
from .fixtures import kde_units,kde_native_groups,box_tails,percent_overflow,empirical,one_dimension
from .helpers import api_chart,api_analysis,open_chart,open_analysis,execute_analysis,wait_y_axis_name


def density_checks(review,page,url,client):
    normal=review.upload(client,'Reassessment density original units.csv',kde_units())
    tiny_name='Reassessment density tiny units.csv';tiny=review.upload(client,tiny_name,kde_units(1e-20))
    cfg={'kind':'kde','y':'measure'}
    a=api_chart(client,normal,cfg);b=api_chart(client,tiny,cfg)
    ga=a['distribution_summary']['groups'][0];gb=b['distribution_summary']['groups'][0]
    assert math.isclose(gb['bandwidth']/ga['bandwidth'],1e-20,rel_tol=1e-10)
    for first,second in zip(a['data'],b['data']):
        assert math.isclose(float(first['density_text']),float(second['density_text'])*1e-20,rel_tol=1e-8,abs_tol=1e-10)
    groups_name='Reassessment native NULL and literal density groups.parquet'
    groups=review.upload(client,groups_name,kde_native_groups())
    body=api_chart(client,groups,{**cfg,'group':'cohort'})
    assert len(body['distribution_summary']['groups'])==3
    assert len({row['group_key'] for row in body['data']})==3
    open_chart(page,url,groups_name,'Density curves')
    select_value(page.get_by_role('combobox',name='Y · measure / coordinate',exact=True),'measure')
    select_value(page.get_by_role('combobox',name='Series group',exact=True),'cohort')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    select_value(details.get_by_role('combobox',name='Distribution evidence view',exact=True),'groups')
    expect(details).to_contain_text('Applied bandwidth')
    review.capture(page,'09-density-native-null-and-smoothing-evidence.png')
    open_chart(page,url,tiny_name,'Density curves')
    select_value(page.get_by_role('combobox',name='Y · measure / coordinate',exact=True),'measure')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    select_value(details.get_by_role('combobox',name='Distribution evidence view',exact=True),'groups')
    expect(details).to_contain_text('Applied bandwidth')
    review.capture(page,'09b-density-tiny-measurement-units.png')
    review.check('Density automatic bandwidth and inverse-unit density are equivariant at1e−20; native NULL, literal None and blank groups remain three distinct curves with applied-bandwidth evidence')


def box_checks(review,page,url,client):
    name='Reassessment both box outlier tails.csv';dataset=review.upload(client,name,box_tails())
    box=api_chart(client,dataset,{'kind':'box','y':'measure'})['data'][0]
    assert box['outlier_count']==200 and box['lower_outlier_count']==box['upper_outlier_count']==100
    assert box['displayed_outlier_count']==50 and box['omitted_outlier_count']==150
    assert min(box['outliers'])<0<max(box['outliers'])
    open_chart(page,url,name,'Box plot')
    select_value(page.get_by_role('combobox',name='Y · measure / coordinate',exact=True),'measure')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    details=page.locator('.distribution-data');details.locator('summary').click()
    select_value(details.get_by_role('combobox',name='Distribution evidence view',exact=True),'groups')
    expect(details).to_contain_text('200');expect(details).to_contain_text('150')
    expect(details).to_contain_text('Measurement coordinate')
    expect(details).not_to_contain_text('Density coordinate')
    review.capture(page,'10-box-both-outlier-tails-and-full-counts.png')
    review.check('Full200 box outliers retain100 in each tail;50 deterministic displayed ranks preserve both extremes and disclose150 omissions')


def percent_checks(review,page,url,client):
    name='Reassessment percent with overflowing raw aggregates.csv';dataset=review.upload(client,name,percent_overflow())
    body=api_chart(client,dataset,{'kind':'percent_stacked','x':'panel','y':'measure','group':'series','aggregation':'sum'})
    for panel,expected in [('Overflowing raw aggregate',{'A':100*3.4/4.4,'B':100/4.4}),('Finite raw aggregates',{'A':50,'B':50})]:
        for row in (r for r in body['data'] if r['x']==panel):assert math.isclose(row['value'],expected[row['group']],rel_tol=1e-12)
    raw=next(row for row in body['data'] if row['x']=='Overflowing raw aggregate' and row['group']=='A')
    assert raw['raw_value'] is None and raw['raw_value_status']=='overflow'
    open_chart(page,url,name,'100% stacked bars')
    for label,value in [('X · category, numeric or time','panel'),('Y · measure / coordinate','measure'),('Series group','series')]:select_value(page.get_by_role('combobox',name=label,exact=True),value)
    select_value(page.get_by_label('Aggregation',exact=True),'sum')
    expect(page.locator('.chart-preview canvas').first).to_be_visible(timeout=30000)
    review.capture(page,'11-finite-percent-overflowing-raw-sums.png')
    review.check('Percent stacks remain77.2727/22.7273 for raw3.4e308/1e308 and50/50 for finite1e307 groups; raw overflow is explicit rather than contaminating finite percentages')


def distribution_checks(review,page,url,client):
    density_checks(review,page,url,client)
    box_checks(review,page,url,client)
    percent_checks(review,page,url,client)


def child(result):
    if 'distribution_diagnostic' in result:return result
    return next(r['result'] for r in result['column_results'] if r.get('status')=='succeeded')


def parity_checks(review,page,url,client):
    name='Reassessment full5001 distinct empirical observations.csv';dataset=review.upload(client,name,empirical())
    for method in ('ecdf','qq'):
        _,result=api_analysis(client,dataset,{'method':method,'features':['measure']})
        result=child(result);receipt=result['distribution_diagnostic']
        builder=api_chart(client,dataset,{'kind':method,'y':'measure','max_points':5000,'bins':60})
        assert receipt['selected_rows']==5001 and receipt['source_sampling'] is False
        assert result['plot']['data']==builder['data']
        assert not result['plot'].get('selections')
        _,sampled=api_analysis(client,dataset,{'method':method,'features':['measure'],'execution_mode':'sample','sample_size':17})
        r=child(sampled)['distribution_diagnostic'];assert r['selected_rows']==17 and r['eligible_rows']==5001 and r['source_sampling'] is True
    open_analysis(page,url,name,'Descriptive statistics & distributions','ECDF',('measure',))
    _,full=execute_analysis(page,client);assert child(full)['distribution_diagnostic']['selected_rows']==5001
    expect(page.locator('.analysis-execution-scope')).to_contain_text('ECDF uses full selected counts')
    expect(page.locator('.analysis-execution-scope')).to_contain_text('Explicit sampling changes the observation cohort')
    select_value(page.get_by_role('combobox',name='Processing scope',exact=True),'sample')
    page.get_by_role('spinbutton',name='Sample rows',exact=True).fill('17')
    _,sample=execute_analysis(page,client);assert child(sample)['distribution_diagnostic']['selected_rows']==17
    expect(page.locator('[data-distribution-diagnostic]').first).to_contain_text('17')
    review.capture(page,'12-descriptive-full-versus-explicit17-cohort.png')
    open_analysis(page,url,name,'Descriptive statistics & distributions','Normal Q-Q plot',('measure',))
    select_value(page.get_by_role('combobox',name='Processing scope',exact=True),'auto')
    _,qqfull=execute_analysis(page,client)
    assert child(qqfull)['distribution_diagnostic']['selected_rows']==5001
    full_axis=wait_y_axis_name(page.locator('.analysis-main canvas').first,'measure')
    review.capture(page,'12b-descriptive-qq-full-native-ranks.png')
    select_value(page.get_by_role('combobox',name='Processing scope',exact=True),'sample')
    page.get_by_role('spinbutton',name='Sample rows',exact=True).fill('17')
    _,qqsample=execute_analysis(page,client)
    assert child(qqsample)['distribution_diagnostic']['selected_rows']==17
    sample_axis=wait_y_axis_name(page.locator('.analysis-main canvas').first,'measure')
    expect(page.locator('[data-distribution-diagnostic]').first).to_contain_text('17')
    review.capture(page,'12c-descriptive-qq-explicit17-cohort.png')
    review.report['descriptive_qq_axis_names']={'full5001':full_axis,'sample17':sample_axis}
    review.check('Analysis ECDF/QQ reuse exact builder full5001-observation payloads and conventions before display bounds; explicit17-row sampling changes the declared cohort and creates no source filters')
    singleton=review.upload(client,'Reassessment singleton constant.csv',empirical(1,True))
    for method in ('ecdf','qq'):
        _,result=api_analysis(client,singleton,{'method':method,'features':['measure']})
        assert child(result)['distribution_diagnostic']['constant_or_singleton'] is True
    review.check('Existing descriptive ECDF/QQ accept a genuine singleton constant without inventing variation or a normality inference')
    dataset=review.upload(client,'Reassessment all legacy1D models.csv',one_dimension())
    for method in ('kmeans','dbscan','lof','isolation_forest','pca'):
        _,result=api_analysis(client,dataset,{'method':method,'features':['measure'],'hyperparameters':{'pca_components':1}})
        assert result['plot']['projection']['y_display_only'] is True,(method,result.get('plot'))
    review.check('Existing KMeans,DBSCAN,LOF,isolation forest and one-component PCA accept one measured feature and explicitly mark their second display coordinate unmeasured')
