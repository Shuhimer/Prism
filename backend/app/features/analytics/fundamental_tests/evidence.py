"""Explicit allowlists for retained elementary-test aggregate evidence."""
_INTERVAL = {'N', 'alternative', 'proportion', 'proportion_difference', 'p_value', 'ci_low', 'ci_high',
             'confidence_level', 'interval_method', 'rows_excluded'}
TABLES = {
    'binomial_test': {'Metrics': _INTERVAL | {'successes', 'failures', 'null_proportion', 'success_category_token'}},
    'sign_test': {'Metrics': _INTERVAL | {'below', 'ties', 'above', 'effective_N', 'null_median'}},
    'chi_square_gof': {
        'Metrics': {'N', 'chi_square', 'df', 'p_value', 'p_status', 'requested_p_method', 'actual_p_method',
                    'resamples', 'seed', 'exceedances', 'p_resolution', 'monte_carlo_standard_error',
                    'comparison_tolerance', 'batch_size', 'cohens_w', 'min_expected', 'expected_lt5_count',
                    'expected_lt5_fraction', 'rows_excluded'},
        'Observed and expected counts': {'category', 'category_token', 'probability', 'observed', 'expected', 'pearson_residual'},
    },
}
