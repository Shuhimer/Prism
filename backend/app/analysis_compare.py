"""Explicit effect direction, uncertainty and condition differences; no automatic winner."""
import math
from scipy import stats

def welch_effect(rows,confidence_level=.95):
    """Compatibility formatter using the same stable kernel and actual level."""
    from decimal import Decimal
    from .features.analytics.mean_inference import welch
    summaries=[{'n':row['count'],'mean':Decimal(row['mean_text']) if row.get('mean_text') is not None else row['mean'],'variance':Decimal(row['variance_text']) if row.get('variance_text') is not None else Decimal.from_float(float(row['std']))**2} for row in rows]
    receipt=welch(*summaries,confidence_level=confidence_level)
    receipt.update(first_group=rows[0]['group'],second_group=rows[1]['group'],difference=receipt['estimate'],degrees_of_freedom=receipt['df'])
    return {'title':f'Mean difference: first group minus second ({confidence_level:.1%} CI)','columns':list(receipt),'rows':[receipt]}


def compare(left, right):
    a,b = left['result'],right['result']
    fields = ['method','parameters','filters','source_rows','used_rows','dropped_rows','sampled']
    differences = [{'field':k,'left':a.get(k),'right':b.get(k)} for k in fields if a.get(k)!=b.get(k)]
    ab,bb = a.get('basis') or {},b.get('basis') or {}
    for key in ['input_token','conditions_token']:
        if ab.get(key)!=bb.get(key):differences.append({'field':key,'left':ab.get(key),'right':bb.get(key)})
    return {'left':left['id'],'right':right['id'],'differences':differences,
            'evidence_complete':bool(ab.get('input_token') and bb.get('input_token')),
            'metrics':[{'run':v['id'],'values':v['result'].get('metrics',[])} for v in [left,right]],
            'notes':['Differences describe recorded conditions, not a causal improvement or a model ranking. Missing historical evidence remains unknown.']}
