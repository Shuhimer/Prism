"""Independent column analyses with explicit partial failures and family-wise adjustment."""
from fastapi import HTTPException


def run_columns(request, execute):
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
    for entry in successful:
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
    rows=[];tables=[]
    for entry in entries:
        child=entry.get('result',{})
        rows.append({'column':entry['column'],'status':entry['status'],'used_rows':child.get('used_rows'),'dropped_rows':child.get('dropped_rows'),
            **({'selection_method':child['automatic_selection']['strategy'],'selected_rows':child['automatic_selection']['selected_rows']} if child.get('automatic_selection') else {}),
            **{metric['label']:metric['value'] for metric in child.get('metrics',[])},'error':entry.get('error')})
        tables.extend({**table,'title':entry['column']+' · '+table['title']} for table in child.get('tables',[]))
    first=successful[0]['result']
    columns=list(dict.fromkeys(key for row in rows for key in row))
    return {**{key:first[key] for key in ('source_rows','sampled','sample_rows','population_rows','engine') if key in first},
        **({'automatic_selection':{'strategy':'per_column','effective_mode':'per_column','columns':[{ 'column':entry['column'],**entry['result']['automatic_selection']} for entry in successful if entry['result'].get('automatic_selection')]}} if any(entry['result'].get('automatic_selection') for entry in successful) else {}),
        'sampled':any(entry['result'].get('sampled',False) for entry in successful),
        'sample_rows':None,
        'method':request.method,'parameters':request.model_dump(),'used_rows':None,'dropped_rows':None,'row_accounting':'per_column',
        'metrics':[],'plot':None,'tables':[{'title':'Per-column results','columns':columns,'rows':rows}]+tables,'column_results':entries,
        'notes':['Each column is analyzed independently; valid and excluded rows are reported per column. Failed columns are shown, not silently dropped.',
                 'Holm-adjusted p-values control family-wise error across the requested columns; failed tests remain unreported. Raw p-values are retained.' if pvalues else 'Distribution plots are descriptive; no multiple-test p-values are computed.']}


def select_result(source, index):
    if index is None:return source
    entries=source.get('column_results',[])
    if type(index) is not int or not 0<=index<len(entries) or entries[index].get('status')!='succeeded':raise HTTPException(422,'Select a successful column result.')
    return {**entries[index]['result'],'dataset_id':source.get('dataset_id'),'basis':source.get('basis')}
