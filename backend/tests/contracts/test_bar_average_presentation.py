"""Bar averages are persisted presentation choices, never query inputs."""
import pytest
from pydantic import ValidationError

from app.charts import ChartConfig, ChartRequest
from app.features.agent_support import prompt_chart_receipts
from app.features.visualization.contracts import catalog


@pytest.mark.parametrize('kind', ['bar', 'horizontal'])
def test_bar_average_is_saved_with_manual_reference_without_changing_query(kind):
    base = {'kind': kind, 'x': 'category', 'y': 'value'}
    presentation = {'bar_average_line': True, 'reference_line': {'axis': 'x' if kind == 'horizontal' else 'y', 'value': 17, 'label': 'Target'}}
    chart = ChartConfig(**base, presentation=presentation)
    saved = ChartConfig.model_validate_json(chart.model_dump_json())
    assert saved.presentation.bar_average_line is True
    assert saved.presentation.reference_line.label == 'Target'
    assert 'presentation' not in ChartRequest(**saved.model_dump()).model_dump()
    assert prompt_chart_receipts.query_key(saved) == prompt_chart_receipts.query_key(ChartConfig(**base))


@pytest.mark.parametrize('value', ['true', 1, 'mean'])
def test_bar_average_requires_a_boolean(value):
    with pytest.raises(ValidationError):
        ChartConfig(kind='bar', presentation={'bar_average_line': value})


def test_catalog_explains_bar_average_scope():
    charts = {item['kind']: item for item in catalog()['charts']}
    for kind in ['bar', 'horizontal']:
        entry = charts[kind]['presentation_options']['bar_average_line']
        assert entry['value'] is True
        assert 'equal weight per category' in entry['scope']
