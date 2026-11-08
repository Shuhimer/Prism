"""Bounded sklearn HDBSCAN with explicit noise and aggregate-only diagnostics."""
from dataclasses import dataclass
from decimal import Decimal
import math
import numpy as np
from fastapi import HTTPException
from sklearn.cluster import HDBSCAN
from threadpoolctl import threadpool_limits


@dataclass
class Cohort:
    values: np.ndarray
    scaled: np.ndarray
    summary: dict


def validate_cohort(frame,request,features):
    from .density_hierarchy_policy import validate,budget,effective_min_samples
    from .stable_coordinates import standardize
    validate(request,features)
    try:raw=frame[features].to_numpy(dtype=np.float64,na_value=np.nan)
    except (TypeError,ValueError,OverflowError) as exc:
        raise HTTPException(422,'HDBSCAN requires finite Float64 feature coordinates; rescale units.') from exc
    values=raw[np.isfinite(raw).all(axis=1)]
    n=len(values)
    effective=effective_min_samples(request)
    if n<2 or effective>n:
        raise HTTPException(422,f'HDBSCAN requires at least two complete observations and effective minimum samples ≤ selected N; effective minimum samples is {effective}, selected N is {n}.')
    resource=budget(request,features)
    if n>resource['row_budget']:raise HTTPException(422,'Selected cohort exceeds the HDBSCAN resource budget; use automatic/sample execution or reduce features.')
    scaled,_,_,constant=standardize(values)
    if not np.isfinite(scaled).all():raise HTTPException(422,'HDBSCAN standardization produced nonfinite coordinates; rescale units.')
    summary={'source_rows':len(raw),'eligible_rows':n,'fitted_rows':n,'excluded_invalid_rows':len(raw)-n,
        'feature_count':len(features),'constant_features':[f for f,flag in zip(features,constant) if flag],
        'effective_min_samples':effective,'min_samples_convention':'sklearn min_samples includes the observation itself; auto0 resolves to minimum cluster size',
        'coordinate_space':'standardized selected complete rows','resource_budget':resource}
    return Cohort(values,scaled,summary)


def run(frame,request,features,result):
    from .density_hierarchy_policy import options
    from .stable_means import mean_rows
    cohort=validate_cohort(frame,request,features)
    settings=options(request)
    with threadpool_limits(limits=1):
        try:model=HDBSCAN(**settings).fit(cohort.scaled)
        except (ValueError,FloatingPointError,TypeError) as exc:
            raise HTTPException(422,'HDBSCAN fitting failed for the selected cohort/settings; review minimum sizes, selection epsilon and current-runtime compatibility.') from exc
    labels=model.labels_
    strengths=model.probabilities_
    if not np.isfinite(strengths).all():raise HTTPException(422,'HDBSCAN produced nonfinite membership strengths; review duplicate coordinates/settings.')
    n=len(labels)
    noise=labels==-1
    identifiers=[int(i) for i in np.unique(labels) if i>=0]
    sizes={i:int(np.count_nonzero(labels==i)) for i in identifiers}
    selected=sorted(identifiers,key=lambda i:(-sizes[i],i))[:50]
    profiles=[{'cluster':i+1,'count':sizes[i],'fraction':sizes[i]/n,
        'mean_membership_strength':float(strengths[labels==i].mean())} for i in selected]
    means=[]
    for i in selected:
        raw_means=mean_rows(cohort.values[labels==i].T)
        for j,feature in enumerate(features):
            value=Decimal(str(raw_means[j]));number=float(value)
            status='overflow' if not math.isfinite(number) else 'underflow' if number==0 and value!=0 else 'finite'
            means.append({'cluster':i+1,'feature':feature,'mean':number if status=='finite' else None,'status':status,'text':str(value)})
    profiled=sum(sizes[i] for i in selected)
    receipt=dict(cohort.summary,features=list(features),settings=settings,cluster_count=len(identifiers),
        noise_count=int(noise.sum()),noise_fraction=float(noise.mean()),displayed_rows=n,projection_features=list(features[:2]),
        mean_membership_strength=float(strengths.mean()),
        clustered_mean_membership_strength=float(strengths[~noise].mean()) if (~noise).any() else None,
        profiled_clusters=len(selected),omitted_clusters=len(identifiers)-len(selected),profiled_members=profiled,
        omitted_clustered_members=int((~noise).sum())-profiled,
        membership_denominator='mean_membership_strength includes all fitted rows, with noise strength0; clustered mean excludes noise',
        status='all_noise' if not identifiers else 'clusters_selected')
    notes=['HDBSCAN selects exploratory density clusters; membership strength is a fitted allocation score, not calibrated confidence or validated anomaly probability.',
        'Noise remains in the fitted and plotted cohort and differs from excluded invalid measurements. Cluster numbering is arbitrary; boundary assignments can depend on floating-point ties and the declared brute distance backend.',
        'Uniform cohort sampling changes neighborhood density and selected hierarchy; this result does not represent a full-source hierarchy unless every eligible row was fitted.',
        'Standardized first-feature projection retains every bounded fitted row; all selected features affect density. Original-unit means are descriptive means of raw assigned members.']
    if receipt['constant_features']:notes.insert(0,'Constant features provide no observed separation; duplicate/zero-distance density results are exploratory, not evidence of natural classes.')
    if receipt['omitted_clusters']:notes.insert(0,'Cluster tables show the largest50 profiles; omitted cluster and member counts are explicit. Plotted observations are not omitted.')
    if not identifiers:notes.insert(0,'All selected observations are noise under these settings. This is a valid density-selection outcome, not a fitting failure.')
    noise_row={'noise_count':receipt['noise_count'],'noise_fraction':receipt['noise_fraction'],'fitted_rows':n}
    result.update(used_rows=n,dropped_rows=len(frame)-n,density_model=receipt,
        metrics=[{'label':'Selected density clusters','value':len(identifiers)},{'label':'Noise observations','value':receipt['noise_count']},
                 {'label':'Noise fraction','value':receipt['noise_fraction']}],
        tables=[{'title':'Density clusters','columns':['cluster','count','fraction','mean_membership_strength'],'rows':profiles},
                {'title':'Cluster means','columns':['cluster','feature','mean','status','text'],'rows':means},
                {'title':'Noise summary','columns':list(noise_row),'rows':[noise_row]}],notes=notes+list(result.get('notes',[])),
        plot={'kind':'scatter','x_label':f'{features[0]} (standardized)','y_label':f'{features[1]} (standardized)' if len(features)>1 else 'Observation strip (one measured feature)',
              'coordinate_space':receipt['coordinate_space'],'projection_features':list(features[:2]),'fitted_rows':n,'displayed_rows':n,
              'data':[{'x':float(cohort.scaled[i,0]),'y':float(cohort.scaled[i,1]) if len(features)>1 else 0.,
                       'group':'Noise' if labels[i]==-1 else f'Cluster {int(labels[i])+1}',
                       'membership_strength':float(strengths[i]),'size':1} for i in range(n)]})
    return result
