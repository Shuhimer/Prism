"""Full filtered NULL intersections and separately named finite-pair evidence."""
from fastapi import HTTPException
from ... import engine as e

PATTERN_COLUMNS = 8
PAIR_COLUMNS = 20
DISPLAY_PATTERNS = 30


def run(source,result):
    c = source.config
    names = list(c.dimensions or [])
    view = getattr(c,'missingness_view','patterns')
    if view not in {'patterns','co_missing'}:
        raise HTTPException(422,'Missingness view must be patterns or co_missing.')
    limit = PATTERN_COLUMNS if view == 'patterns' else PAIR_COLUMNS
    if not 2 <= len(names) <= limit or len(set(names)) != len(names) or any(name not in source.columns for name in names):
        raise HTTPException(422,f'Missingness {view} requires 2–{limit} distinct original columns, including all-missing columns if desired.')
    columns = [f'missingness_values.{e.ident(name)}' for name in names]
    flags = []
    for i,(name,col) in enumerate(zip(names,columns)):
        numeric = e.numeric(source.columns[name])
        flags.extend([f'{col} IS NULL AS m{i}',f'({col} IS NOT NULL'+(f' AND isfinite({col})' if numeric else '')+f') AS f{i}',
                      f'isnan({col}) AS nan{i}' if numeric else f'false AS nan{i}',
                      f'(isinf({col}) AND {col}>0) AS pos{i}' if numeric else f'false AS pos{i}',
                      f'(isinf({col}) AND {col}<0) AS neg{i}' if numeric else f'false AS neg{i}'])
    # Project validity once before the matrix reductions; no input payload or
    # repeated finite-expression tree is materialized for each pair.
    base = f'SELECT {",".join(flags)} FROM ({source.sql}) AS missingness_values'
    observed = [f'NOT m{i}' for i in range(len(names))]
    complete = [f'f{i}' for i in range(len(names))]
    def count(condition,alias):
        # Native Boolean reductions avoid one filter-selection state per pair.
        # COALESCE preserves COUNT FILTER's zero result for an empty population.
        return f'coalesce(count_if({condition}),0) AS {alias}'
    terms = ['count(*) AS n',count(' AND '.join(observed),'all_observed'),count(' AND '.join(f'm{i}' for i in range(len(names))),'all_missing'),count(' AND '.join(complete),'all_complete')]
    for i,(name,col) in enumerate(zip(names,columns)):
        terms.extend([count(f'm{i}',f'm{i}'),count(complete[i],f'f{i}'),count(f'nan{i}',f'nan{i}'),count(f'pos{i}',f'pos{i}'),count(f'neg{i}',f'neg{i}')])
    for i in range(len(names)):
        for j in range(i,len(names)):
            terms.extend([count(f'm{i} AND m{j}',f'p{i}_{j}'),count(f'{complete[i]} AND {complete[j]}',f'f{i}_{j}')])
    stats = source.rows(f'SELECT {",".join(terms)} FROM ({base}) AS missingness_input')[0]
    n = stats['n']
    marginals = [{'column':name,'null_count':stats[f'm{i}'],'observed_count':n-stats[f'm{i}'],'nan_count':stats[f'nan{i}'],
                  'positive_infinity_count':stats[f'pos{i}'],'negative_infinity_count':stats[f'neg{i}'],'finite_complete_count':stats[f'f{i}']} for i,name in enumerate(names)]
    pairs = []
    for i,a in enumerate(names):
        for j,b in enumerate(names):
            u,v = min(i,j),max(i,j)
            missing = stats[f'p{u}_{v}']
            available = n-stats[f'm{i}']-stats[f'm{j}']+missing
            finite = stats[f'f{u}_{v}']
            pairs.append({'row':a,'column':b,'row_index':i,'column_index':j,'x':j,'y':i,'value':missing,
                          'co_missing_count':missing,'pairwise_observed_count':available,'pairwise_complete_count':finite,'denominator':n,
                          'fraction':missing/n if n else None,'pairwise_observed_fraction':available/n if n else None,'pairwise_complete_fraction':finite/n if n else None})
    patterns = []
    if view == 'patterns':
        mask = '+'.join(f'CASE WHEN m{i} THEN {1<<i} ELSE 0 END' for i in range(len(names)))
        rows = source.rows(f'SELECT ({mask}) AS mask,count(*) AS n FROM ({base}) AS missingness_patterns GROUP BY 1 ORDER BY n DESC,mask')
        for row in rows:
            states = [bool(row['mask'] & (1<<i)) for i in range(len(names))]
            patterns.append({'mask':row['mask'],'label':''.join('1' if state else '0' for state in states),'states':states,
                             'missing_columns':[name for name,state in zip(names,states) if state],'observed_columns':[name for name,state in zip(names,states) if not state],
                             'count':row['n'],'value':row['n'],'fraction':row['n']/n if n else None})
    displayed = patterns[:DISPLAY_PATTERNS]
    result.update(data=displayed if view == 'patterns' else pairs,selections=[],labels=names,x_axis_type='category',y_axis_type='category' if view == 'co_missing' else 'value',
                  x_label='NULL-only pattern (selected column order)' if view == 'patterns' else 'Selected column',y_label='Rows' if view == 'patterns' else 'Selected column',
                  missingness={'view':view,'policy':'NULL-only','selected_columns':names,'source_rows':n,'all_observed_rows':stats['all_observed'],
                               'all_missing_rows':stats['all_missing'],'finite_numeric_complete_rows':stats['all_complete'],'marginals':marginals,'pairs':pairs,'patterns':patterns,
                               'pattern_column_limit':PATTERN_COLUMNS,'pair_column_limit':PAIR_COLUMNS,'display_pattern_limit':DISPLAY_PATTERNS,
                               'displayed_patterns':len(displayed),'omitted_pattern_count':len(patterns)-len(displayed),'omitted_row_count':sum(p['count'] for p in patterns[DISPLAY_PATTERNS:]),
                               'selection_scope':'none','sampled':False,'denominator':'All filtered source rows; no complete-case row deletion.',
                               'pairwise_complete_definition':'Both values non-NULL, additionally finite when numeric. This differs from NULL-only availability.',
                               'diagonal_definition':'Co-missing diagonal counts that column NULL; observed diagonal counts non-NULL; complete diagonal additionally excludes numeric NaN/Infinity.',
                               'numeric_policy':'Numeric NaN and ±Infinity are observed under NULL-only patterns, and counted separately. Blanks, zero and false are observed. Upstream NULL conversion cannot be reversed.',
                               'work_policy':'Full SQL aggregation; O(ND) NULL masks/marginals and O(ND²) single-scan pairwise predicates; no raw Python collection. SQL may scan/spill.',
                               'interpretation':'Descriptive joint missingness, not MCAR/MAR/MNAR inference or an imputation rule.'})
    result['note'] = 'Full filtered source · NULL-only patterns; NaN/Infinity separately counted · Exact NULL intersections, no synthetic Other · Pairwise complete evidence additionally excludes nonfinite numerics · Informational only; no derived source filters · Missingness mechanism is not inferred'
    return result
