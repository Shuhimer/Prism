"""Approved bounded Welch-family evidence; no row observations or local Holm."""
import json
from .approved_evidence import scalar, _text

FAMILY_FIELDS=frozenset({'mode','feature_count','group_count','pairs_per_feature','requested_comparisons',
    'available_p_values','unavailable_comparisons','correction','family_definition','coverage','confidence_level','status',
    'family_scope','column_requested_comparisons','column_available_p_values','direction','interval_policy'})
ROW_FIELDS=frozenset({'feature','first_group','second_group','first_group_type','second_group_type','n_first','n_second',
    'test_status','interval_status','direction','coverage','confidence_level','error',
    'p_value_holm','p_value_holm_status'}) | frozenset(
    name+suffix for name in ('estimate','standard_error','df','statistic','p_value','ci_lower','ci_upper') for suffix in ('','_status','_text'))


def family_receipt(value):
    return {key:item for key,item in value.items() if key in FAMILY_FIELDS and scalar(item)} if isinstance(value,dict) else None


def contrast_table(table, *, offset=0,limit=None):
    if table.get('title')!='Welch pairwise contrasts':return None
    columns=[key for key in table.get('columns',[]) if key in ROW_FIELDS]
    rows=table.get('rows',[])
    selected=rows[offset:] if limit is None else rows[offset:offset+limit]
    return {'title':'Welch pairwise contrasts','columns':columns,
            'rows':[{key:_text(key,row.get(key)) for key in columns if scalar(row.get(key))} for row in selected]}


def attach_agent(result,source,*,offset=0,limit=20):
    receipt=family_receipt(source.get('welch_contrasts'))
    if receipt is None:return result
    from fastapi import HTTPException
    result['welch_contrasts']=receipt
    source_table=next((table for table in source.get('tables',[]) if table.get('title')=='Welch pairwise contrasts'),None)
    rows=source_table.get('rows',[]) if source_table else []
    if offset>len(rows):raise HTTPException(422,'Contrast offset exceeds this authorized saved feature/family table.')
    # A common dictionary avoids repeating long labels in every omnibus row.
    if source.get('column_results'):
        labels=[]
        for row in rows:
            for key in ('first_group','second_group'):
                label=row.get(key)
                if scalar(label) and label not in labels and len(labels)<20:labels.append(label)
        result['contrast_group_labels']=labels
        for table in result.get('tables',[]):
            if table.get('title')!='Per-column results':continue
            for index,row in enumerate(table.get('rows',[])):
                entries=source.get('column_results',[])
                groups=((entries[index].get('result') or {}).get('welch_test') or {}).get('groups',[]) if index<len(entries) else []
                row['group_counts']='; '.join(f"g{labels.index(group.get('label'))}:{group.get('valid_rows')}/{group.get('source_rows')}:{group.get('eligibility_status')}"
                    for group in groups if group.get('label') in labels)
    table=contrast_table(source_table,offset=offset,limit=limit) if source_table else None
    if table is not None:result.setdefault('tables',[]).append(table)
    summary={'source_rows':len(rows),'offset':offset,'returned_rows':len(table['rows']) if table else 0,
             'row_limit':limit,'omitted_rows':len(rows)-(len(table['rows']) if table else 0),
             'next_offset':None,'family_scope':'Correction remains global across the original requested feature×pair family.'}
    result['contrast_table_summary']=summary
    while len(json.dumps(result,ensure_ascii=False))>58000 and table and len(table['rows'])>1:
        table['rows']=table['rows'][:max(1,len(table['rows'])//2)]
    count=len(table['rows']) if table else 0
    summary.update(returned_rows=count,omitted_rows=len(rows)-count,
                   next_offset=offset+count if count and offset+count<len(rows) else None)
    return result
