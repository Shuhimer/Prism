"""Group eligibility shared by cohort validation and feature screening."""

from ... import engine as e


def group_count_label(count):
    return 'at least 21' if count >= 21 else str(count)


def source_group_predicate(method, group, column):
    label = e.ident(group)
    predicate = f'{label} IS NOT NULL'
    if method == 'anova' and column['numeric']:
        predicate += f' AND isfinite({label})'
    return predicate


def group_measurement_statistics(method, feature):
    measured = e.finite(feature)
    # Levene's full-cohort execution checks variation on native measurements.
    spread = e.ident(feature) if method == 'levene' else measured
    finite_only = f' FILTER (WHERE {measured} IS NOT NULL)' if method == 'levene' else ''
    return {'n': f'count({measured})', 'varies': f'min({spread}){finite_only} <> max({spread}){finite_only}'}


def grouped_outcome(method, groups):
    maximum = 2 if method in {'ttest', 'mannwhitney', 'ks_2samp'} else 20
    minimum = 1 if method == 'ks_2samp' else 3 if method == 'levene' else 2
    name = {'ttest': 'Welch t-test', 'mannwhitney': 'Mann–Whitney U', 'ks_2samp': 'Two-sample KS',
            'anova': 'Classical ANOVA', 'levene': 'Levene test'}[method]
    errors, warnings = [], []
    if not 2 <= len(groups) <= maximum:
        expected = 'exactly two groups' if maximum == 2 else '2–20 groups'
        errors.append(f'{name} requires {expected}. The analysis cohort contains {group_count_label(len(groups))}.')
    elif (lowest := min(item['n'] for item in groups)) < minimum:
        errors.append(f'{name} requires at least {minimum} finite measurements in each group. The smallest group has {lowest}.')
    elif not any(item['varies'] for item in groups):
        if method == 'levene':
            errors.append('Levene test requires variation within at least one group.')
        elif method in {'ttest', 'anova'}:
            warnings.append('All groups have zero within-group variance. Group summaries remain available but the test statistic and p-value will be unavailable.')
    return errors, warnings
