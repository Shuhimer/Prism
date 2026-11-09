"""One legacy-compatible class-label normalization and explicit event choice."""
from collections import Counter
from fastapi import HTTPException


def normalize_labels(values):
    return values.astype(str)


def aggregate_levels(grouped):
    labels=normalize_labels(grouped['label'])
    counts=Counter()
    for label,count in zip(labels,grouped['n']):counts[str(label)]+=int(count)
    return [{'label':label,'count':counts[label]} for label in sorted(counts)]


def orientation(classes, requested=None):
    labels=list(classes)
    if requested is not None and len(labels)!=2:
        raise HTTPException(422,'An explicit classification positive class requires exactly two actual selected-cohort classes; no automatic one-vs-rest is applied.')
    if requested is not None and requested not in labels:
        raise HTTPException(422,'The requested classification positive class is absent from the actual selected-cohort labels. Choose one of class_levels.')
    if len(labels)!=2:
        return {'class_count':len(labels),'positive_class':None,'negative_class':None,'probability_column':None,
                'positive_class_source':'not_binary'}
    index=labels.index(requested) if requested is not None else 1
    return {'class_count':2,'positive_class':str(labels[index]),'negative_class':str(labels[1-index]),
            'probability_column':index,'positive_class_source':'explicit' if requested is not None else 'legacy_class_order'}
