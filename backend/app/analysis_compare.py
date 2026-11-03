"""Explicit effect direction, uncertainty and condition differences; no automatic winner."""
import math
from scipy import stats

def welch_effect(rows):
    a,b = rows
    va,vb = a['std']**2/a['count'], b['std']**2/b['count']
    se = math.sqrt(va+vb)
    df = (va+vb)**2/(va**2/(a['count']-1)+vb**2/(b['count']-1))
    delta = a['mean']-b['mean']; margin = stats.t.ppf(.975, df)*se
    return {'title':'Mean difference: first group minus second (95% CI)',
            'columns':['first_group','second_group','difference','ci_lower','ci_upper','degrees_of_freedom'],
            'rows':[{'first_group':a['group'],'second_group':b['group'],'difference':delta,
                     'ci_lower':float(delta-margin),'ci_upper':float(delta+margin),'degrees_of_freedom':df}]}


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
