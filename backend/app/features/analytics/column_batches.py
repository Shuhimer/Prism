"""Independent column analyses with explicit partial failures and family-wise adjustment."""
from fastapi import HTTPException


def run_columns(request, execute):
    if request.method in {'qq','normality'}:
        from .descriptive_distribution import QQ_DISPLAY_POINTS, qq_display_points
        column_count = len(set(request.features))
        token = qq_display_points.set(max(2, QQ_DISPLAY_POINTS // column_count))
        try:
            return _run_columns(request, execute)
        finally:
            qq_display_points.reset(token)
    if request.method=='bootstrap_mean_ci':
        from .bootstrap_policy import family_scope
        with family_scope(len(set(request.features))):
            return _run_columns(request,execute)
    return _run_columns(request,execute)


def _run_columns(request, execute):
    entries=[]
    for column in dict.fromkeys(request.features):
        try:
            result=execute(request.model_copy(update={'features':[column]}))
            entries.append({'column':column,'status':'succeeded','result':result})
        except HTTPException as error:
            if error.status_code!=422:raise
            entries.append({'column':column,'status':'failed','error':str(error.detail)})
    successful=[entry for entry in entries if entry['status']=='succeeded']
    if not successful:raise HTTPException(422,'; '.join(f'{entry["column"]}: {entry["error"]}' for entry in entries))
    pvalues=[]
    for entry in (successful if request.method!='bootstrap_mean_ci' else []):
        for metric in entry['result']['metrics']:
            if metric['label']=='p-value' and metric['value'] is not None:pvalues.append((float(metric['value']),entry))
    previous=0.0
    for i,(p,entry) in enumerate(sorted(pvalues,key=lambda pair:pair[0])):
        previous=max(previous,min(1.,p*(len(entries)-i)))
        entry['result']['metrics'].append({'label':'p-value (Holm)','value':previous})
    if pvalues:
        for entry in successful:
            entry['result']['multiple_testing']={'method':'Holm','family_size':len(entries)}
            entry['result']['notes'].append(f'Holm adjustment family: {len(entries)} requested columns. Failed tests remain unreported.')
    if request.method=='welch_anova':
        for entry in successful:
            child=entry['result']
            child['multiple_testing']={'method':'Holm','family_size':len(entries),'available_p_values':len(pvalues),'status':'computed' if pvalues else 'no_available_p_values'}
            if not any(metric['label']=='p-value (Holm)' for metric in child['metrics']):child['metrics'].append({'label':'p-value (Holm)','value':None})
            if not pvalues:child['notes'].append(f'Omnibus Holm family retains all {len(entries)} requested columns; no omnibus test supplied an available p-value.')
    contrast_family=None
    contrast_rows=[]
    if request.method=='welch_anova' and getattr(request,'welch_contrasts','none')=='all_pairs':
        from .welch_contrasts import finalize
        contrast_family,contrast_rows=finalize(entries,request.confidence_level)
    interval_family=None
    if request.method=='bootstrap_mean_ci':
        from .bootstrap_family_summary import family
        interval_family=family(entries)
        for entry in successful:entry['result']['interval_family']=dict(interval_family)
    rows=[];tables=[]
    for entry in entries:
        child=entry.get('result',{})
        batch_extra={}
        if request.method=='ks_2samp' and isinstance(child.get('ks_test'),dict):
            receipt=child['ks_test']
            batch_extra={key:receipt.get(key) for key in ['p_status','requested_p_method','actual_p_method']}
            batch_extra['group_counts']='; '.join(f"{str(group.get('label',''))[:200]}: source={group.get('source_rows')}, eligible={group.get('eligible_rows')}, selected={group.get('selected_rows')}" for group in receipt.get('group_counts',[])[:2])
        if request.method=='welch_anova':
            from .welch_batch_summary import fields
            batch_extra=fields(child.get('welch_test'))
        if request.method=='bootstrap_mean_ci':
            from .bootstrap_family_summary import fields
            batch_extra=fields(child.get('bootstrap_interval'))
        rows.append({'column':entry['column'],'status':entry['status'],'used_rows':child.get('used_rows'),'dropped_rows':child.get('dropped_rows'),
            **({'selection_method':child['automatic_selection']['strategy'],'selected_rows':child['automatic_selection']['selected_rows']} if child.get('automatic_selection') else {}),
            **({metric['label']:metric['value'] for metric in child.get('metrics',[])} if request.method!='bootstrap_mean_ci' else {}),**batch_extra,'error':entry.get('error')})
        tables.extend({**table,'title':entry['column']+' · '+table['title']} for table in child.get('tables',[]) if not(contrast_family is not None and table.get('title')=='Welch pairwise contrasts'))
    if contrast_family is not None:
        tables.append({'title':'Welch pairwise contrasts','columns':list(dict.fromkeys(key for row in contrast_rows for key in row)),'rows':contrast_rows})
    first=successful[0]['result']
    columns=list(dict.fromkeys(key for row in rows for key in row))
    return {**{key:first[key] for key in ('source_rows','sampled','sample_rows','population_rows','engine') if key in first},
        **({'automatic_selection':{'strategy':'per_column','effective_mode':'per_column','columns':[{ 'column':entry['column'],**entry['result']['automatic_selection']} for entry in successful if entry['result'].get('automatic_selection')]}} if any(entry['result'].get('automatic_selection') for entry in successful) else {}),
        'sampled':any(entry['result'].get('sampled',False) for entry in successful),
        'sample_rows':None,
        'method':request.method,'parameters':request.model_dump(),'used_rows':None,'dropped_rows':None,'row_accounting':'per_column',
        **({'multiple_testing':{'method':'Holm','family_size':len(entries),'available_p_values':len(pvalues),'status':'computed' if pvalues else 'no_available_p_values'}} if request.method=='welch_anova' else {}),
        **({'interval_family':interval_family} if interval_family is not None else {}),
        **({'welch_contrasts':contrast_family} if contrast_family is not None else {}),
        'metrics':[],'plot':None,'tables':[{'title':'Per-column results','columns':columns,'rows':rows}]+tables,'column_results':entries,
        'notes':['Each column is analyzed independently; valid and excluded rows are reported per column. Failed columns are shown, not silently dropped.',
                 ('Holm-adjusted omnibus p-values control family-wise error across the requested columns; failed tests remain unreported. Raw p-values are retained.' if request.method=='welch_anova' else 'Holm-adjusted p-values control family-wise error across the requested columns; failed tests remain unreported. Raw p-values are retained.') if pvalues else f'All Welch omnibus tests are unavailable; no omnibus p-values are eligible for their Holm family, while the requested {len(entries)} columns, group descriptives and any separately requested contrast family are retained.' if request.method=='welch_anova' else 'Mean confidence intervals are approximate pointwise intervals; they do not provide simultaneous family coverage. No p-values or Holm adjustment are computed.' if request.method=='bootstrap_mean_ci' else 'Posterior mean intervals are pointwise Bayesian credible intervals under the specified normal–inverse-gamma prior. No p-values or simultaneous coverage are claimed.' if request.method=='bayesian_mean' else 'Anderson–Darling tabulated normal critical levels are per column; no p-values or cross-column adjustment are available.' if request.method=='anderson_normality' else 'Distribution plots are descriptive; no multiple-test p-values are computed.']}


def select_result(source, index):
    if index is None:return source
    entries=source.get('column_results',[])
    if type(index) is not int or not 0<=index<len(entries) or entries[index].get('status')!='succeeded':raise HTTPException(422,'Select a successful column result.')
    return {**entries[index]['result'],'dataset_id':source.get('dataset_id'),'basis':source.get('basis')}
