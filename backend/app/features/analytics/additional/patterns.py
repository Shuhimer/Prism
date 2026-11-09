"""Actual weighted FP-tree growth; no Apriori relabeling or silent pattern truncation."""
from collections import Counter,defaultdict
from itertools import combinations
import math
import time
from .contracts import fail


class Node:
    __slots__=('item','count','parent','children')
    def __init__(self,item=None,parent=None):self.item=item;self.count=0;self.parent=parent;self.children={}


def frequent_patterns(transactions,minimum,max_size,node_limit=100000,pattern_limit=10000,seconds=10):
    started=time.monotonic();nodes=0;patterns={}
    def guard():
        if nodes>node_limit or len(patterns)>pattern_limit or time.monotonic()-started>seconds:fail('FP-Growth resource budget exceeded. Increase support, reduce selected indicators/itemset size, or prepare a smaller declared cohort. No incomplete rule set is returned.')
    def build(paths):
        nonlocal nodes
        counts=Counter()
        for path,weight in paths:
            for item in path:counts[item]+=weight
        counts={item:count for item,count in counts.items() if count>=minimum}
        root=Node();headers=defaultdict(list)
        for path,weight in paths:
            current=root
            for item in sorted((item for item in path if item in counts),key=lambda item:(-counts[item],item)):
                if item not in current.children:
                    child=Node(item,current);current.children[item]=child;headers[item].append(child);nodes+=1;guard()
                current=current.children[item];current.count+=weight
        return headers,counts
    def mine(headers,counts,prefix):
        guard()
        for item in sorted(counts,key=lambda item:(counts[item],item)):
            key=frozenset([*prefix,item]);patterns[key]=counts[item];guard()
            if len(key)>=max_size:continue
            paths=[]
            for node in headers[item]:
                parents=[];parent=node.parent
                while parent is not None and parent.item is not None:parents.append(parent.item);parent=parent.parent
                if parents:paths.append((parents,node.count))
            if paths:
                child_headers,child_counts=build(paths)
                if child_counts:mine(child_headers,child_counts,[*prefix,item])
    headers,counts=build([(tuple(path),1) for path in transactions]);mine(headers,counts,[])
    return patterns,nodes


def vertical_patterns(values,minimum,max_size):
    started=time.monotonic();patterns={};intersections=0
    columns=[(i,set(values[:,i].nonzero()[0].tolist())) for i in range(values.shape[1])]
    columns=[item for item in columns if len(item[1])>=minimum]
    def visit(prefix,remaining):
        nonlocal intersections
        for pos,(item,transactions) in enumerate(remaining):
            if len(patterns)>=10000 or intersections>100000 or time.monotonic()-started>10:fail('Eclat resource budget exceeded; raise support or reduce columns/itemset size. No partial rule set is returned.')
            key=(*prefix,item);patterns[frozenset(key)]=len(transactions)
            if len(key)>=max_size:continue
            children=[]
            for other,ids in remaining[pos+1:]:
                intersection=transactions & ids;intersections+=1
                if len(intersection)>=minimum:children.append((other,intersection))
            visit(key,children)
    visit((),columns)
    return patterns,intersections


def run(frame,request,p,result):
    values=frame[request.features].to_numpy(dtype=int);n=len(values)
    minimum=max(1,math.ceil(p['min_support']*n-1e-12))
    transactions=[tuple(index for index,value in enumerate(row) if value) for row in values]
    patterns,nodes=vertical_patterns(values,minimum,p['max_itemset']) if request.method=='eclat' else frequent_patterns(transactions,minimum,p['max_itemset'])
    name='Eclat' if request.method=='eclat' else 'FP-Growth'
    rules=[]
    for itemset,count in patterns.items():
        if len(itemset)<2:continue
        ordered=sorted(itemset)
        for size in range(1,len(ordered)):
            for antecedent_tuple in combinations(ordered,size):
                antecedent=frozenset(antecedent_tuple);consequent=itemset-antecedent
                left=patterns.get(antecedent);right=patterns.get(consequent)
                if not left or not right:continue
                confidence=count/left
                if confidence+1e-15<p['min_confidence']:continue
                rules.append({'antecedent':' & '.join(request.features[i] for i in sorted(antecedent)),
                              'consequent':' & '.join(request.features[i] for i in sorted(consequent)),
                              'support':count/n,'confidence':confidence,'lift':confidence/(right/n),'transactions':count})
                if len(rules)>10000:fail('FP-Growth rule budget exceeded. Raise support/confidence or reduce itemset size; no partial rules are returned.')
    rules.sort(key=lambda row:(-row['lift'],-row['confidence'],-row['support'],row['antecedent'],row['consequent']))
    itemsets=[{'items':' & '.join(request.features[i] for i in sorted(items)),'count':count,'support':count/n} for items,count in patterns.items()]
    itemsets.sort(key=lambda row:(-row['support'],row['items']))
    result['metrics']=[{'label':'Selected transactions','value':n},{'label':'Frequent itemsets','value':len(patterns)},{'label':'Association rules','value':len(rules)},{'label':'Transaction-set intersections' if request.method=='eclat' else 'Constructed FP nodes','value':nodes}]
    result['tables']=[{'title':name+' association rules','columns':['antecedent','consequent','support','confidence','lift','transactions'],'rows':rules},
                      {'title':'Frequent itemsets','columns':['items','count','support'],'rows':itemsets}]
    result['plot']={'kind':'scatter','x_label':'Support','y_label':'Confidence','data':[{'x':row['support'],'y':row['confidence'],'size':1,'group':'Association rules','label':row['antecedent']+' → '+row['consequent']} for row in rules[:1000]]}
    result['notes'].append('FP-Growth mines all itemsets/rules within declared support, confidence and maximum-size constraints and hard resource budgets. Plotting is capped at 1,000 rules; tables retain the bounded complete rule set. Support/lift describe the selected cohort, not significance, causality or validated future recommendations.')
    if request.method=='eclat':result['notes']=[note.replace('FP-Growth','Eclat') for note in result['notes']]
    return result
