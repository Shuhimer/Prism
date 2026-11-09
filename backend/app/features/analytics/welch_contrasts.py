"""All-pair Welch comparisons with one requested-feature × source-pair Holm family."""
from decimal import Decimal,InvalidOperation
from itertools import combinations
from .mean_inference import welch

TITLE='Welch pairwise contrasts'
VALUES=('estimate','standard_error','df','statistic','p_value','ci_lower','ci_upper')


def unavailable(feature,first,second,status='unavailable_feature',error=None):
    row={'feature':feature,'first_group':first['label'],'second_group':second['label'],
         'n_first':first.get('n'),'n_second':second.get('n'),'test_status':status,'interval_status':status,
         'direction':'first_minus_second','coverage':'pointwise','confidence_level':None,
         'first_group_type':first.get('category_type'),'second_group_type':second.get('category_type')}
    for name in VALUES:row.update({name:None,name+'_status':status,name+'_text':None})
    row.update(p_value_holm=None,p_value_holm_status=status)
    if error:row['error']=str(error)
    return row


def build(groups,internal,feature,confidence_level):
    rows=[]
    for i,j in combinations(range(len(groups)),2):
        a,b=internal[i],internal[j]
        first={**groups[i],'category_type':a.get('key',('unknown',))[0]}
        second={**groups[j],'category_type':b.get('key',('unknown',))[0]}
        status='unavailable_group_size' if min(a['n'],b['n'])<2 else 'unavailable_numerical' if a['variance'] is None or b['variance'] is None or a['mean'] is None or b['mean'] is None else None
        row=unavailable(feature,first,second,status or 'not_computed')
        row['confidence_level']=confidence_level
        if status is None:
            receipt=welch(a,b,confidence_level)
            row.update({key:value for key,value in receipt.items() if key in VALUES or any(key==name+suffix for name in VALUES for suffix in ['_status','_text']) or key in {'test_status','interval_status','direction','coverage'}})
        elif a['mean'] is not None and b['mean'] is not None:
            from .mean_inference import _put
            from decimal import localcontext
            with localcontext() as context:
                context.prec=80
                _put(row,'estimate',a['mean']-b['mean'])
        if row.get('p_value') is None:
            row['p_value_holm_status']=row['test_status']
        for key,value in list(row.items()):
            if key.endswith('_text') and value is not None:
                try:row[key]=format(Decimal(value),'.17E')
                except InvalidOperation:pass
        rows.append(row)
    return rows


def rows_of(result):
    return next((table['rows'] for table in result.get('tables',[]) if table.get('title')==TITLE),[])


def finalize(entries,confidence_level):
    """Called again after all independent children; raw p is never overwritten."""
    successful=[entry for entry in entries if entry.get('status')=='succeeded']
    template=next((entry['result']['welch_test']['groups'] for entry in successful if entry.get('result',{}).get('welch_test')),[])
    pairs=len(template)*(len(template)-1)//2
    category_types={}
    for entry in successful:
        for row in rows_of(entry['result']):
            category_types[row['first_group']]=row.get('first_group_type')
            category_types[row['second_group']]=row.get('second_group_type')
    all_rows=[]
    for entry in entries:
        if entry.get('status')=='succeeded':all_rows.extend(rows_of(entry['result']))
        else:
            for a,b in combinations(template,2):
                row=unavailable(entry['column'],{'label':a['label'],'category_type':category_types.get(a['label'])},{'label':b['label'],'category_type':category_types.get(b['label'])},error=entry.get('error'));row['confidence_level']=confidence_level;all_rows.append(row)
    total=len(entries)*pairs
    valid=[row for row in all_rows if row.get('p_value') is not None]
    previous=0.
    for index,row in enumerate(sorted(valid,key=lambda row:row['p_value'])):
        previous=max(previous,min(1.,row['p_value']*(total-index)))
        row.update(p_value_holm=previous,p_value_holm_status=row.get('p_value_status','finite') if previous==0 else 'finite')
    receipt={'mode':'all_pairs','feature_count':len(entries),'group_count':len(template),'pairs_per_feature':pairs,
        'requested_comparisons':total,'available_p_values':len(valid),'unavailable_comparisons':total-len(valid),
        'correction':'Holm','family_definition':'All requested features × all typed source-group pairs, including unavailable comparisons',
        'coverage':'pointwise','confidence_level':confidence_level,'status':'computed' if valid else 'no_available_p_values',
        'direction':'canonical typed first group minus second; no omnibus significance gate','family_scope':'all_requested_features',
        'interval_policy':'Ordinary pointwise Welch t intervals; Holm adjusts p-values only, not CI coverage. Not Games–Howell.'}
    for entry in successful:
        child_rows=rows_of(entry['result'])
        entry['result']['welch_contrasts']={**receipt,'column_requested_comparisons':len(child_rows),'column_available_p_values':sum(row.get('p_value') is not None for row in child_rows)}
    return receipt,all_rows


def attach(result,groups,internal,request):
    if getattr(request,'welch_contrasts','none')!='all_pairs':return result
    rows=build(groups,internal,request.features[0],request.confidence_level)
    result['tables'].append({'title':TITLE,'columns':list(rows[0]) if rows else [],'rows':rows})
    finalize([{'column':request.features[0],'status':'succeeded','result':result}],request.confidence_level)
    result['notes'].append('All-pair requested Welch contrasts are independent of omnibus availability/significance. The recorded feature × pair family includes unavailable comparisons; Holm p-values and pointwise mean-difference intervals are separate.')
    return result
