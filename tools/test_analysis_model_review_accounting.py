"""Guard scoped oracle migrations against carrying evidence across app changes."""
from tools.analysis_model_review import runner


def test_oracle_equivalence_carries_only_unaffected_models_with_same_app(monkeypatch):
    monkeypatch.setattr(runner, 'fingerprint', lambda: 'new-review-source')
    event = {
        'status': 'oracle_equivalence',
        'old_source_fingerprint': 'old-review-source',
        'new_source_fingerprint': 'new-review-source',
        'production_fingerprint': 'same-app',
        'affected_methods': ['autoregression'],
    }
    assert runner.equivalent_oracle_source([event], 'descriptive', 'old-review-source', 'same-app')
    assert not runner.equivalent_oracle_source([event], 'autoregression', 'old-review-source', 'same-app')
    assert not runner.equivalent_oracle_source([event], 'descriptive', 'old-review-source', 'changed-app')
