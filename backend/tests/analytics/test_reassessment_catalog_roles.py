"""UI and assistant discovery describe the same active backend inputs."""
from app.features.analytics.catalog import catalog


def test_optional_orientation_contrasts_and_one_dimension_are_discoverable():
    value = catalog()
    parameters = value['parameter_controls']['methods']
    roles = value['input_roles']
    for method in ['logistic_classification', 'random_forest_classification', 'gradient_boosting_classification']:
        assert 'classification_positive_class' in parameters[method]['settings']
        assert roles[method]['positive_class']['binary_only']
    assert 'welch_contrasts' in parameters['welch_anova']['settings']
    assert roles['welch_anova']['contrast_family']['default'] == 'none'
    assert roles['welch_anova']['contrast_family']['maximum_comparisons'] == 5700
    for method in ['kmeans', 'pca', 'dbscan', 'isolation_forest', 'lof', 'ecdf', 'qq']:
        assert roles[method]['features']['minimum'] == 1
    assert value['parameter_controls']['schema']['pca_components']['minimum'] == 1
