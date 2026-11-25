"""Explicit aggregate projections for assistant evidence and shared result tables."""
from .catalog import METHODS

TABLES={method:{} for method in METHODS}
TABLES.update({
 'poisson_regression':{'Poisson coefficients (original predictor units; pointwise Wald intervals)':{'term','coefficient','ci_lower','ci_upper','mean_ratio','ratio_ci_lower','ratio_ci_upper'}},
 'distribution_fit':{'Fitted distribution parameters':{'parameter','value'}},
 'anderson_normality':{'Normal-reference critical levels':{'significance_percent','critical_value','reject_at_level'}},
 'bartlett':{'Group variance summary':{'group','observations','sample_variance'}},
 'bayesian_mean':{'Normal–inverse-gamma posterior':{'feature','observations','posterior_mean','credible_lower','credible_upper','credible_level','prior_mean','prior_weight','posterior_degrees_of_freedom','numeric_status'}},
 'mixed_effects':{'Standardized fixed effects (random intercept model)':{'term','coefficient','standard_error','p_value','ci_lower','ci_upper'}},
 'mutual_information':{'Mutual information feature scores':{'feature','mutual_information','eligible_rows','fitted_rows','status'}},
 'fpgrowth':{'FP-Growth association rules':{'antecedent','consequent','support','confidence','lift','transactions'},'Frequent itemsets':{'items','count','support'}},
})
TABLES['eclat']={'Eclat association rules':TABLES['fpgrowth']['FP-Growth association rules'],'Frequent itemsets':TABLES['fpgrowth']['Frequent itemsets']}
for method,spec in METHODS.items():
 if spec['family']=='clustering':TABLES[method]={'Cluster sizes':{'cluster','observations'}}
 if spec['family']=='embedding':TABLES[method]={'Uncentered explained variance':{'component','ratio'},'Component weights in fitted representation':{'component','feature','weight'}}
 if spec['family']=='optimization':TABLES[method]={'Decision solution':{'variable','objective_coefficient','solution','lower_bound','upper_bound','integer'}}
 if spec['family']=='forecast':TABLES[method]={'Regular-series forecast':{'step','order','prediction','lower','upper','interval_level','conditional_standard_deviation'}}


def columns(source):
 """Only computed per-column statistics; no QQ coordinates or source observations."""
 from ..diagnostic_contract import safe_metrics
 return [{'column':entry.get('column'),'status':entry.get('status'),'error':entry.get('error'),
          'used_rows':entry.get('result',{}).get('used_rows'),
          'metrics':safe_metrics(entry.get('result',{}).get('metrics',[]))}
         for entry in source.get('column_results',[])[:30]]
