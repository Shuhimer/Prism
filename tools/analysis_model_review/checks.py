"""One model/one round checks; failures propagate and stop the driver."""
import math
import numpy as np

from app import sql_analysis
from app.features.analytics.feature_candidates import recommend
from app.features.analytics.preflight import check
from .cases import arity_cases, request


def _finite(value, path='result'):
    if isinstance(value, dict):
        for key, item in value.items(): _finite(item, f'{path}.{key}')
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value): _finite(item, f'{path}[{index}]')
    elif isinstance(value, (float, np.floating)):
        assert math.isfinite(value), f'{path} contains non-finite {value!r}'


def _roles(spec):
    from app.features.analytics.feature_candidates import required_roles
    return [name for name in required_roles(spec) if name]


def _adapt_features(spec, features):
    changes = {'features': features}
    additional = __import__('app.features.analytics.additional.catalog', fromlist=['METHODS']).METHODS.get(spec.method)
    if additional and additional['family'] == 'optimization':
        changes.update(objective={name:1.0 for name in features},integer_features=features[:1] if spec.method == 'mixed_integer_programming' else [])
    if spec.method in {'pca','truncated_svd','kernel_pca','fast_ica','pls_regression','nmf'}:
        params = dict(spec.algorithm_parameters)
        key = 'components' if additional else 'n_components'
        if key in params: params[key] = min(params[key], len(features))
        changes['algorithm_parameters'] = params
    hyper = spec.hyperparameters
    if spec.method == 'pca': hyper = hyper.model_copy(update={'pca_components':min(hyper.pca_components,len(features))})
    if spec.method == 'pls_regression' and hyper.components is not None:
        hyper = hyper.model_copy(update={'components':min(hyper.components,len(features))})
    changes['hyperparameters'] = hyper
    return spec.model_copy(update=changes)


def run_round(identifier, method, round_number, n, *, fit=True, data=None):
    spec = request(method, profile_number=(round_number-1)%3+1)
    primary = check(identifier, spec)
    assert primary.get('valid'), f'primary preflight rejected: {primary}'
    result = None
    if fit:
        result = sql_analysis.run(identifier, spec)
        assert result.get('method') == method, f'wrong result method: {result.get("method")}'
        assert result.get('source_rows') == n, f'source row count differs: {result.get("source_rows")} != {n}'
        assert result.get('used_rows') is None or 0 < result['used_rows'] <= n, f'bad used_rows: {result.get("used_rows")}'
        assert result.get('metrics') or result.get('tables') or result.get('plot') or result.get('column_results'), 'empty result payload'
        _finite(result)
        for entry in result.get('column_results') or []:
            assert entry.get('column') in spec.features, f'unselected comparison column {entry.get("column")}'
            if entry.get('status') == 'succeeded':
                assert isinstance(entry.get('result'), dict), f'missing successful child result: {entry}'
                _finite(entry['result'])
        for metric in result.get('metrics') or []:
            label = str(metric.get('label','')).lower()
            value = metric.get('value')
            if 'p-value' in label and value is not None:
                assert 0 <= value <= 1, f'p-value outside [0,1]: {metric}'
        for interval in ('confidence_interval','mean_interval','interval'):
            value = result.get(interval)
            if isinstance(value, dict) and value.get('lower') is not None and value.get('upper') is not None:
                assert value['lower'] <= value['upper'], f'inverted {interval}: {value}'
        from .science import verify
        assert data is not None, 'formal model review requires its exact fixture frame for independent science checks'
        science_evidence = verify(data,spec,result)

    roles = _roles(spec)
    from app.features.analytics.feature_policy import feature_policy
    policy = feature_policy(method)
    recommendation = recommend(identifier, spec)
    candidates = {entry['column']: entry for entry in recommendation['candidates']}
    assert len(candidates) == len(recommendation['candidates']), 'duplicate recommendation candidates'
    assert all(name in candidates and candidates[name]['eligible'] for name in recommendation['selected']), 'selected recommendation is absent/ineligible'
    rank_key = [(not item['eligible'], -item['score'], item['column']) for item in recommendation['candidates']]
    assert rank_key == sorted(rank_key), 'candidate ranking is not eligible/score/name ordered'
    if method == 'descriptive':
        assert candidates['empty']['eligible'] and 'empty' in recommendation['selected'], 'descriptive must retain the all-null column to report its missingness'
    else:
        assert not candidates['empty']['eligible'], f'empty column recommended for {method}'
    if method != 'descriptive' and method not in {'chi_square','mcnemar','fisher_exact'}:
        assert not candidates['text_feature']['eligible'], f'text measurement recommended for {method}'
    if method != 'descriptive':
        assert not candidates['date_feature']['eligible'], f'date measurement recommended for {method}'
    constant_exceptions = {'descriptive','ecdf','qq','wilcoxon','mcnemar','gaussian_mixture','ks_2samp','welch_anova','seasonal_decompose','agglomerative_clustering','bootstrap_mean_ci','hdbscan','onesample_t','paired_t','ttest','bayesian_mean','linear_programming','mixed_integer_programming'}
    if method not in constant_exceptions:
        assert not candidates['constant']['eligible'], f'constant column recommended for {method}'
    if method in {'linear_programming','mixed_integer_programming'}:
        assert candidates['constant']['eligible'], 'optimization accepts a constant coefficient column; it is not a response measurement'
    for role in roles:
        candidate = candidates.get(role)
        if candidate:
            assert not candidate['eligible'], f'active role recommended as measurement: {role}'
            assert set(candidate['reasons']) & {'role_column','numeric_required','scalar_category_required'}, f'role exclusion has no input rationale: {role}: {candidate}'
    selected = recommendation['selected']
    if policy['mode'] == 'survival': selected = []
    elif len(selected) < policy['minimum']:
        raise AssertionError(f'recommendation too short for executable method: {selected}; minimum={policy["minimum"]}')
    recommended_spec = _adapt_features(spec, selected)
    recommended_check = check(identifier, recommended_spec)
    assert recommended_check.get('valid'), f'recommended selection does not pass preflight: {recommended_check}'

    shape = []
    shape_fits = []
    if policy['mode'] == 'survival':
        shape.append({'case':'feature-selection','status':'not-applicable','reason':'duration/event are explicit roles; feature count is exactly zero'})
    for label, features in arity_cases(spec):
        probe = _adapt_features(spec, features)
        expected = policy['minimum'] <= len(features) <= (policy['maximum'] if policy['maximum'] is not None else n)
        observed = bool(check(identifier, probe).get('valid'))
        assert observed == expected, f'{label} arity expected valid={expected}, got {observed}; {features}'
        shape.append({'case':label,'features':features,'expected_valid':expected,'observed_valid':observed})
        if expected and fit:
            if features == spec.features:
                shape_fits.append({'case':label,'features':features,'reused_primary_result':True})
            else:
                shape_result = sql_analysis.run(identifier,probe)
                assert shape_result.get('method') == method, f'{label} shape returned wrong method'
                assert shape_result.get('metrics') or shape_result.get('tables') or shape_result.get('plot') or shape_result.get('column_results'), f'{label} shape returned empty result'
                _finite(shape_result)
                from .science import verify
                shape_evidence = verify(data,probe,shape_result)
                shape_fits.append({'case':label,'features':features,'reused_primary_result':False,
                                   'result_sections':[key for key in ('metrics','tables','plot','column_results') if shape_result.get(key)],
                                   'science_evidence':shape_evidence})

    if spec.features:
        invalid_pool = ['date_feature','text_feature','bool_feature']
        invalid_features = invalid_pool[:max(1, policy['minimum'])]
        invalid_type = _adapt_features(spec, invalid_features)
    elif method == 'kaplan_meier':
        invalid_type = spec.model_copy(update={'target':'date_feature'})
    else:
        invalid_type = None
    type_valid = bool(check(identifier, invalid_type).get('valid')) if invalid_type is not None else None
    if method != 'descriptive' and invalid_type is not None: assert not type_valid, f'date measurement unexpectedly accepted by {method}'
    ignored_features = None
    if method == 'kaplan_meier':
        ignored_features = bool(check(identifier,spec.model_copy(update={'features':['date_feature']})).get('valid'))
        assert ignored_features, 'Kaplan–Meier should use only explicit duration/event roles and ignore the unused feature list'
    duplicate = _adapt_features(spec, [spec.features[0], spec.features[0]]) if spec.features else None
    if duplicate:
        duplicate_preflight = check(identifier, duplicate)
        if duplicate_preflight.get('valid'):
            duplicate_result = sql_analysis.run(identifier, duplicate)
            actual_features = duplicate_result.get('parameters', {}).get('features', [])
            assert len(actual_features) == len(set(actual_features)), f'duplicate features leaked into result: {actual_features}'
            duplicate_handling = 'normalized'
            duplicate_errors = []
        else:
            duplicate_errors = duplicate_preflight.get('errors') or []
            assert duplicate_errors, f'duplicate input rejected without an explanation: {duplicate_preflight}'
            duplicate_handling = 'rejected-with-explanation'
    else: duplicate_handling = 'not-applicable'
    role_cases = []
    if policy['mode'] != 'survival':
        for role_probe in roles:
            if role_probe not in candidates: continue
            role_features = list(spec.features) or ['x']
            role_features[0] = role_probe
            role_check = check(identifier, _adapt_features(spec, role_features))
            role_valid = bool(role_check.get('valid'))
            if policy['mode'] == 'independent' and len(role_features) > 1:
                child = next((item for item in role_check.get('column_checks',[]) if item.get('column') == role_probe),None)
                assert child and not child['valid'], f'role-overlap child unexpectedly accepted: {role_probe}: {role_check}'
                rejected = True
                errors = child.get('errors',[])
            else:
                assert not role_valid, f'role overlap unexpectedly accepted: {role_probe}: {role_check}'
                rejected = True
                errors = role_check.get('errors',[])
            role_cases.append({'role':role_probe,'preserved_feature_count':len(role_features),
                               'rejected':rejected,'errors':errors})
    ordered_methods = {'seasonal_decompose','autoregression','arima','holt_winters','sarima','ets',
                       'prophet','garch','cusum','pettitt','ruptures'}
    ordered_input = None
    if fit and method in ordered_methods:
        temporal_spec = spec.model_copy(update={'order_column':'timestamp'})
        temporal_check = check(identifier, temporal_spec)
        assert temporal_check.get('valid'), f'typed temporal order preflight rejected: {temporal_check}'
        if temporal_spec.order_column == spec.order_column:
            temporal_result = result
            reused = True
        else:
            temporal_result = sql_analysis.run(identifier, temporal_spec)
            reused = False
        from .science import verify
        temporal_evidence = verify(data, temporal_spec, temporal_result)
        ordered_input = {'dtype':str(data['timestamp'].dtype),'order_column':'timestamp',
                         'preflight_valid':True,'fit_executed':True,'reused_primary_result':reused,
                         'science_evidence':temporal_evidence}
        if method == 'prophet':
            numeric_spec = spec.model_copy(update={'order_column':'order'})
            numeric_check = check(identifier, numeric_spec)
            assert not numeric_check.get('valid'), 'Prophet unexpectedly accepted a numeric order column'
            assert any('typed date/timestamp' in str(error).lower() for error in numeric_check.get('errors',[])), \
                f'Prophet numeric-order rejection lacks a typed-time explanation: {numeric_check}'
            ordered_input['numeric_order_rejected'] = True
    return {'method':method,'round':round_number,'profile_rows':n,'fit_executed':bool(fit),
            'result_rows':result.get('used_rows') if result else None,
            'result_sections':[key for key in ('metrics','tables','plot','column_results') if result and result.get(key)],
            'recommendation':selected,'recommendation_candidate_count':len(candidates),
            'role_columns':roles,'shape_cases':shape,'shape_fits':shape_fits,
            'invalid_date_rejected':method!='descriptive' and type_valid is False,
            'duplicate_handling':duplicate_handling,'duplicate_errors':duplicate_errors if duplicate else [],
            'role_overlap_cases':role_cases,
            'unused_feature_list_ignored':ignored_features,
            'typed_time_input':ordered_input,
            'result_finite':True if result else None,'p_values_checked':sum(1 for m in result.get('metrics',[]) if 'p-value' in str(m.get('label','')).lower()) if result else 0,
            'science_evidence':science_evidence if result else []}
