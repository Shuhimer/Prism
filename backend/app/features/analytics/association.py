"""Apriori frequent itemsets and directed rules over binary indicator columns."""
from itertools import combinations
import numpy as np
from fastapi import HTTPException


def run(frame,request,features,result):
    if len(features)<2:raise HTTPException(422,'Select at least two binary item indicator columns.')
    data=frame[features].dropna()
    if not len(data) or not np.isin(data.to_numpy(),[0,1]).all():raise HTTPException(422,'Each row must be a transaction; columns must be 0/1 item indicators. Missing transactions are excluded.')
    h=request.hyperparameters
    result['applied_parameters']={'estimator':'Apriori','parameters':{'min_support':h.min_support,'min_confidence':h.min_confidence,'max_itemset':h.max_itemset}}
    matrix=data.to_numpy(dtype=bool);frequent={};rules=[]
    for size in range(1,h.max_itemset+1):
        for items in combinations(range(len(features)),size):
            if size>1 and any(tuple(part) not in frequent for part in combinations(items,size-1)):continue
            support=float(np.all(matrix[:,items],axis=1).mean())
            if support>=h.min_support:frequent[items]=support
    for items,support in frequent.items():
        if len(items)<2:continue
        for size in range(1,len(items)):
            for left in combinations(items,size):
                right=tuple(i for i in items if i not in left);confidence=support/frequent[left]
                if confidence>=h.min_confidence:rules.append({'antecedent':', '.join(features[i] for i in left),'consequent':', '.join(features[i] for i in right),'support':support,'confidence':confidence,'lift':confidence/frequent[right]})
    rules.sort(key=lambda r:(-r['lift'],-r['confidence'],-r['support'],r['antecedent'],r['consequent']))
    result.update(used_rows=len(data),dropped_rows=len(frame)-len(data))
    result['metrics']=[{'label':'Frequent itemsets','value':len(frequent)},{'label':'Matching rules','value':len(rules)}]
    result['tables']=[{'title':'Association rules (top 1,000 by lift)','columns':['antecedent','consequent','support','confidence','lift'],'rows':rules[:1000]}]
    result['notes'].append('Apriori: one row is one transaction, numeric 0/1 columns are items. Missing rows are excluded, not treated as absence. At most 30 items and itemsets of size 3. Support/confidence/lift describe association, not causation.')
    return result
