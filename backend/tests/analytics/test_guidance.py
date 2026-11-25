"""Purpose/design routing contracts; no new statistical algorithms or data scans."""
import json
from pathlib import Path

import pytest

from app.features.analytics.guidance import guide, specification, validate_specification
from app.features.analytics.methodology import CATEGORIES


def methods(answers):
    return [candidate['method'] for candidate in guide(answers)['recommendations']]


@pytest.mark.parametrize(('answers', 'expected'), [
    ({'goal': 'describe'}, ['descriptive', 'ecdf', 'qq']),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'independent', 'numeric_groups': 'reference'}, ['onesample_t', 'bootstrap_mean_ci']),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'independent', 'numeric_groups': 'two'}, ['ttest', 'mannwhitney']),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'independent', 'numeric_groups': 'many'}, ['welch_anova', 'anova', 'kruskal']),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'paired', 'paired_conditions': 'two'}, ['paired_t', 'wilcoxon']),
    ({'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'paired', 'paired_conditions': 'many'}, ['friedman']),
    ({'goal': 'compare', 'compare_outcome': 'ordinal', 'ordinal_design': 'independent', 'ordinal_groups': 'two'}, ['mannwhitney']),
    ({'goal': 'compare', 'compare_outcome': 'ordinal', 'ordinal_design': 'paired', 'ordinal_conditions': 'two'}, ['wilcoxon']),
    ({'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'independent', 'categorical_size': 'binary'}, ['chi_square', 'fisher_exact']),
    ({'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'paired', 'categorical_pair': 'binary'}, ['mcnemar']),
    ({'goal': 'association', 'association_kind': 'numeric', 'association_numeric_form': 'linear'}, ['correlation']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'understand', 'explanation_outcome': 'numeric', 'explanation_predictors': 'many'}, ['regression']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'numeric', 'prediction_predictors': 'many'}, ['regression', 'ridge', 'random_forest_regression']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'categorical', 'prediction_categories': 'multiclass'}, ['logistic_classification', 'decision_tree_classification', 'random_forest_classification']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'special', 'special_outcome': 'count', 'count_exposure': 'equal'}, ['poisson_regression', 'descriptive']),
    ({'goal': 'time', 'time_goal': 'change'}, ['ruptures', 'pettitt', 'cusum']),
    ({'goal': 'structure', 'structure_goal': 'dimensions'}, ['pca']),
])
def test_question_and_study_design_select_existing_appropriate_candidates(answers, expected):
    assert methods(answers) == expected
    assert guide(answers)['status'] == 'ready'


@pytest.mark.parametrize('answers', [
    {'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'unknown'},
    {'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'complex', 'complex_comparison': 'unknown'},
    {'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'unknown'},
    {'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'paired', 'categorical_pair': 'other'},
    {'goal': 'modeling', 'modeling_design': 'time'},
    {'goal': 'modeling', 'modeling_design': 'grouped'},
])
def test_ambiguous_or_unsupported_design_never_silently_selects_an_inferential_substitute(answers):
    result = guide(answers)
    assert result['status'] == 'clarify'
    assert methods(answers) == ['descriptive']
    assert result['checks'] and result['next_steps']


def test_count_guidance_explains_equal_exposure_and_poisson_assumptions():
    result = guide({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict',
                    'prediction_outcome': 'special', 'special_outcome': 'count', 'count_exposure': 'equal'})
    explanation = json.dumps(result, ensure_ascii=False).lower()
    assert 'nonnegative integer' in explanation and 'equal exposure' in explanation
    assert 'offset' in explanation and 'dispersion' in explanation


def test_missing_design_returns_a_question_before_any_recommendation():
    result = guide({'goal': 'compare', 'compare_outcome': 'numeric'})
    assert result['node_id'] == 'numeric_design'
    assert result['status'] == 'question'
    assert not result['recommendations']
    assert {option['value'] for option in result['question']['options']} >= {'paired', 'independent', 'unknown'}
    assert [step['node_id'] for step in result['path']] == ['goal', 'compare_outcome']


@pytest.mark.parametrize('answers', [
    [], {'goal': 'not-a-goal'}, {'normality_p_value': '0.001'},
    {'numeric_design': 'independent'},
    {'goal': 'describe', 'numeric_design': 'paired'},
    {'goal': 'compare', 'compare_outcome': 'categorical', 'numeric_design': 'paired'},
    {'goal': None}, {'goal': ['compare']}, {'goal': 'compare', 'describe': 'anything'},
    {str(index): 'value' for index in range(13)},
])
def test_invalid_or_stale_answers_cannot_change_the_active_path(answers):
    with pytest.raises(ValueError):
        guide(answers)


def test_all_reachable_paths_are_bounded_executable_and_preserved_in_generated_ui_catalog():
    spec = specification()
    registered = {method for category in CATEGORIES for method in category['methods']}
    validate_specification(registered)
    leaves = set()

    def visit(answers):
        current = guide(answers)
        assert current['answers'] == answers
        assert len(current['path']) <= 6
        if current['status'] == 'question':
            for option in current['question']['options']:
                visit({**answers, current['node_id']: option['value']})
        else:
            leaves.add(current['node_id'])
            assert 1 <= len(current['recommendations']) <= 3
            assert all(candidate['method'] in registered for candidate in current['recommendations'])
            if current['status'] == 'clarify':
                assert methods(answers) == ['descriptive']

    visit({})
    assert leaves == {key for key, node in spec['nodes'].items() if node['kind'] == 'result'}
    root = Path(__file__).resolve().parents[3]
    generated = json.loads((root / 'frontend/src/features/analytics/analysisCatalog.generated.json').read_text())
    assert generated['guidance'] == spec


def test_returned_context_and_specification_are_defensive_copies():
    question = guide()
    question['question']['options'].clear()
    result = guide({'goal': 'describe'})
    result['recommendations'][0]['method'] = 'not-registered'
    result['checks'].clear()
    copy = specification()
    copy['nodes'].clear()
    assert len(guide()['question']['options']) == 7
    assert methods({'goal': 'describe'})[0] == 'descriptive'
    assert guide({'goal': 'describe'})['checks']
    assert specification()['nodes']


def test_guidance_does_not_reopen_source_files_or_scan_data(monkeypatch):
    from app import engine, storage

    def forbidden(*args, **kwargs):
        pytest.fail('Answer routing must not read source data or regenerate metadata.')

    monkeypatch.setattr(Path, 'read_text', forbidden)
    monkeypatch.setattr(Path, 'open', forbidden)
    monkeypatch.setattr(engine, 'session', forbidden)
    monkeypatch.setattr(storage, 'metadata_profile', forbidden)
    assert guide({'goal': 'time', 'time_goal': 'forecast'})['status'] == 'ready'


@pytest.mark.parametrize(('purpose', 'expected'), [
    ('proportion', ['binomial_test']), ('categorical', ['chi_square_gof']),
    ('median', ['sign_test']), ('normality', ['qq', 'normality']),
])
def test_explicit_foundation_purposes_preserve_question_first_guidance(purpose, expected):
    answers = {'goal': 'diagnostics', 'reference_question': purpose}
    result = guide(answers)
    assert methods(answers) == expected
    assert result['version'] == 3
    assert result['checks'] and result['next_steps']
    if purpose == 'normality':
        assert 'not a required gate' in ' '.join(result['next_steps'])
        assert 'does not select a test' in ' '.join(result['checks'])


@pytest.mark.parametrize(('answers', 'node_id'), [
    ({'goal': 'association', 'association_kind': 'numeric'}, 'association_numeric_form'),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'numeric'}, 'prediction_predictors'),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'understand', 'explanation_outcome': 'categorical'}, 'explanation_categories'),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'special', 'special_outcome': 'count'}, 'count_exposure'),
])
def test_valid_existing_prefixes_ask_the_new_design_question(answers, node_id):
    current = guide(answers)
    assert current['status'] == 'question'
    assert current['node_id'] == node_id
    assert current['answers'] == answers
    assert current['recommendations'] == []


def test_rank_relationship_never_launches_the_default_pearson_configuration():
    rank = guide({'goal': 'association', 'association_kind': 'numeric', 'association_numeric_form': 'monotonic'})
    assert [row['method'] for row in rank['recommendations']] == ['kendall']
    assert 'exactly two' in ' '.join(rank['checks'])
    assert 'select it explicitly' in ' '.join(rank['next_steps'])


@pytest.mark.parametrize(('answers', 'expected'), [
    ({'goal': 'compare', 'compare_outcome': 'joint_numeric', 'joint_numeric_question': 'reference'}, ['hotelling']),
    ({'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'reference', 'categorical_reference': 'binary'}, ['binomial_test']),
    ({'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'reference', 'categorical_reference': 'distribution'}, ['chi_square_gof']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'numeric', 'prediction_predictors': 'one'}, ['regression']),
    ({'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'categorical', 'prediction_categories': 'binary'}, ['logistic_classification', 'decision_tree_classification', 'random_forest_classification']),
])
def test_explicit_supported_structures_recommend_only_existing_native_contracts(answers, expected):
    assert methods(answers) == expected
    assert guide(answers)['status'] == 'ready'


@pytest.mark.parametrize('answers', [
    {'goal': 'association', 'association_kind': 'numeric', 'association_numeric_form': 'unknown'},
    {'goal': 'compare', 'compare_outcome': 'joint_numeric', 'joint_numeric_question': 'groups'},
    {'goal': 'compare', 'compare_outcome': 'joint_numeric', 'joint_numeric_question': 'paired'},
    {'goal': 'compare', 'compare_outcome': 'numeric', 'numeric_design': 'complex', 'complex_comparison': 'factors'},
    {'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'complex', 'categorical_repeated': 'binary'},
    {'goal': 'compare', 'compare_outcome': 'categorical', 'categorical_design': 'independent', 'categorical_size': 'sparse_larger'},
    {'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'multiple'},
    {'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'categorical', 'prediction_categories': 'ordinal'},
    *[{'goal': 'modeling', 'modeling_design': 'independent', 'modeling_purpose': 'predict', 'prediction_outcome': 'special', 'special_outcome': 'count', 'count_exposure': exposure} for exposure in ['unequal', 'rate', 'unknown']],
])
def test_unsupported_joint_repeated_ordinal_or_exposure_designs_are_explicit_clarification(answers):
    current = guide(answers)
    assert current['status'] == 'clarify'
    assert methods(answers) == ['descriptive']
    assert current['checks'] and current['next_steps']
