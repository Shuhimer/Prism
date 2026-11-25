"""Bounded classical clustering, embeddings and explicit anomaly scores."""
import warnings
import numpy as np
from sklearn.cluster import MiniBatchKMeans,SpectralClustering,Birch
from sklearn.decomposition import KernelPCA,FastICA,NMF,TruncatedSVD
from sklearn.manifold import TSNE
from sklearn.svm import OneClassSVM
from sklearn.metrics import silhouette_score
from sklearn.feature_selection import mutual_info_regression
from sklearn.exceptions import ConvergenceWarning
from ..stable_coordinates import fit_portable
from ..estimators import record as record_estimator
from .catalog import METHODS


def _scatter(coordinates,labels,features):
    keep=np.linspace(0,len(coordinates)-1,min(5000,len(coordinates)),dtype=int)
    return {'kind':'scatter','x_label':features[0],'y_label':features[1] if coordinates.shape[1]>1 else 'Display-only zero strip',
            'data':[{'x':float(coordinates[i,0]),'y':float(coordinates[i,1]) if coordinates.shape[1]>1 else 0.,'group':str(labels[i]),'size':1} for i in keep]}


def run(frame,request,p,result):
    raw=frame[request.features].to_numpy(dtype=float);x,preprocessing=fit_portable(raw);n,d=x.shape
    method=request.method;family=METHODS[method]['family'];model=None;labels=np.zeros(n,dtype=int);coordinates=x;coordinate_names=[name+' (standardized)' for name in request.features]
    if family=='feature_selection':
        conditioned_target,_=fit_portable(frame[[request.target]].to_numpy(dtype=float));y=conditioned_target[:,0]
        scores=mutual_info_regression(x,y,n_neighbors=p['neighbors'],random_state=p['seed'])
        rows=sorted([{'feature':name,'mutual_information':float(score)} for name,score in zip(request.features,scores)],key=lambda row:-row['mutual_information'])
        result['tables']=[{'title':'Mutual information feature scores','columns':['feature','mutual_information'],'rows':rows}]
        result['plot']={'kind':'horizontal','data':[{'label':row['feature'],'value':row['mutual_information']} for row in rows]}
        result['metrics']=[{'label':'Assessed features','value':d}]
        result['notes'].append('Continuous-feature k-neighbor dependency estimates use the selected cohort. No automatic feature removal, predictive importance, p-values or causal effect is implied.')
        return result
    if family=='clustering':
        if method=='minibatch_kmeans':model=MiniBatchKMeans(n_clusters=p['clusters'],batch_size=p['batch_size'],max_iter=p['max_iter'],random_state=p['seed'],n_init=3)
        elif method=='spectral_clustering':model=SpectralClustering(n_clusters=p['clusters'],affinity='nearest_neighbors',n_neighbors=p['neighbors'],random_state=p['seed'],assign_labels='kmeans',n_jobs=1)
        else:model=Birch(n_clusters=p['clusters'],threshold=p['threshold'],branching_factor=p['branching_factor'])
        labels=model.fit_predict(x)
        unique,counts=np.unique(labels,return_counts=True)
        result['metrics']=[{'label':'Fitted observations','value':n},{'label':'Clusters found','value':len(unique)}]
        if hasattr(model,'inertia_'):result['metrics'].append({'label':'Within-cluster inertia','value':float(model.inertia_)})
        if 1<len(unique)<n:
            try:result['metrics'].append({'label':'Silhouette (bounded display cohort)','value':float(silhouette_score(x,labels,sample_size=min(n,1000),random_state=42))})
            except ValueError:result['notes'].append('A silhouette score was unavailable for the bounded evaluation subset.')
        result['tables'].append({'title':'Cluster sizes','columns':['cluster','observations'],'rows':[{'cluster':int(label),'observations':int(count)} for label,count in zip(unique,counts)]})
        if method=='minibatch_kmeans':result['notes'].append('Mini-batch fitting uses every selected observation in sklearn iterations; large-source auto handling can still select a source cohort.')
        if method=='spectral_clustering':result['notes'].append('The nearest-neighbor graph may be disconnected; cluster identities are arbitrary and are not validated ground-truth classes.')
    elif family=='embedding':
        count=p.get('components',0) or min(2,d,n-1)
        if method=='kernel_pca':
            model=KernelPCA(n_components=count,kernel=p['kernel'],gamma=p['gamma'],degree=p['degree'],
                            coef0=p['coef0'],eigen_solver='arpack',n_jobs=1,random_state=42)
        elif method=='fast_ica':
            model=FastICA(n_components=count,max_iter=p['max_iter'],tol=p['tolerance'],random_state=p['seed'],
                          whiten='unit-variance',algorithm=p['algorithm'],fun=p['fun'])
        elif method=='nmf':
            x=raw/np.maximum(np.max(np.abs(raw),axis=0),1e-300)
            model=NMF(n_components=count,init='nndsvda',max_iter=p['max_iter'],random_state=p['seed'],
                      solver=p['solver'],tol=p['tolerance'])
            result['notes'].append('NMF uses nonnegative maximum-absolute scaled inputs without centering or negative-value shifts.')
        elif method=='truncated_svd':
            x=raw/np.maximum(np.max(np.abs(raw),axis=0),1e-300)
            model=TruncatedSVD(n_components=count,n_iter=p['iterations'],random_state=p['seed'])
            result['notes'].append('Truncated SVD preserves an uncentered representation after maximum-absolute scaling; this is not PCA.')
        elif method=='umap':
            import os,tempfile
            from pathlib import Path
            os.environ.setdefault('NUMBA_CACHE_DIR',str(Path(tempfile.gettempdir())/'prism-numba-cache'))
            from umap import UMAP
            model=UMAP(n_components=2,n_neighbors=p['neighbors'],min_dist=p['min_dist'],metric=p['metric'],random_state=p['seed'],n_jobs=1,low_memory=True)
        else:model=TSNE(n_components=2,perplexity=p['perplexity'],learning_rate=p['learning_rate'],max_iter=p['max_iter'],random_state=p['seed'],init='random',n_jobs=1)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always',ConvergenceWarning);coordinates=model.fit_transform(x)
        if any(issubclass(warning.category,ConvergenceWarning) for warning in caught):result['notes'].append('Embedding optimization did not converge. Review components, tolerance or iteration limits before interpretation.')
        if not np.isfinite(coordinates).all():raise ValueError('Embedding contains nonfinite coordinates; remove redundant/extreme inputs or change parameters.')
        coordinate_names=['Component '+str(i+1) for i in range(coordinates.shape[1])]
        result['metrics']=[{'label':'Fitted observations','value':n},{'label':'Components','value':coordinates.shape[1]}]
        if hasattr(model,'reconstruction_err_'):result['metrics'].append({'label':'Reconstruction Frobenius error','value':float(model.reconstruction_err_)})
        if hasattr(model,'kl_divergence_'):result['metrics'].append({'label':'t-SNE KL divergence','value':float(model.kl_divergence_)})
        if hasattr(model,'explained_variance_ratio_'):result['tables'].append({'title':'Uncentered explained variance','columns':['component','ratio'],'rows':[{'component':i+1,'ratio':float(value)} for i,value in enumerate(model.explained_variance_ratio_)]})
        if hasattr(model,'components_'):result['tables'].append({'title':'Component weights in fitted representation','columns':['component','feature','weight'],'rows':[{'component':i+1,'feature':name,'weight':float(model.components_[i,j])} for i in range(len(model.components_)) for j,name in enumerate(request.features)]})
        result['notes'].append('Embedding coordinates are descriptive and orientation/sign may vary. t-SNE local neighborhoods do not establish global distances, cluster validity or out-of-sample prediction.')
    else:
        degenerate=None
        if method=='one_class_svm':
            model=OneClassSVM(nu=p['nu'],gamma=p['gamma'],kernel='rbf',cache_size=64);labels=model.fit_predict(x);scores=-model.decision_function(x)
        elif method=='robust_zscore':
            median=np.median(x,axis=0);mad=np.median(np.abs(x-median),axis=0);delta=np.abs(x-median)
            z=.6744897501960817*delta/np.where(mad>0,mad,1)
            degenerate=np.any((mad==0)&(delta>0),axis=1);scores=z.max(axis=1)
            labels=np.where((scores>p['threshold'])|degenerate,-1,1)
            if np.any(mad==0):result['notes'].append('MAD-zero features have no finite robust Z scale. Nonmedian values in those features are flagged separately and their aggregate numeric score is unavailable.')
        elif method=='iqr_outliers':
            low,high=np.quantile(x,[.25,.75],axis=0);width=high-low
            outside=(x<low-p['multiplier']*width)|(x>high+p['multiplier']*width)
            scores=outside.sum(axis=1).astype(float);labels=np.where(scores>0,-1,1)
            result['notes'].append('IQR score is the number of violated marginal fences; zero-width IQR fences remain exact, not a fabricated variance estimate.')
        else:
            scores=np.zeros(n)
            for j in range(d):
                if np.ptp(x[:,j])==0:continue
                counts,edges=np.histogram(x[:,j],bins=p['bins']);bins=np.clip(np.searchsorted(edges,x[:,j],side='right')-1,0,len(counts)-1)
                density=(counts[bins]+1)/(n+len(counts))/np.maximum(np.diff(edges)[bins],1e-300)
                scores-=np.log(density)
            threshold=float(np.quantile(scores,1-p['contamination']));labels=np.where(scores>threshold,-1,1)
            result['notes'].append('HBOS adds smoothed marginal negative log densities in standardized coordinates, assuming a factorized representation. Quantile ties may flag fewer rows than the requested fraction.')
        result['metrics']=[{'label':'Fitted observations','value':n},{'label':'Flagged observations','value':int(np.sum(labels==-1))}]
        keep=np.argsort(-scores,kind='stable')[:1000]
        result['tables'].append({'title':'Anomaly scores (selected cohort)','columns':['selected_row','flag','score'],'rows':[{'selected_row':int(i)+1,'flag':int(labels[i]==-1),'score':None if degenerate is not None and degenerate[i] else float(scores[i])} for i in keep]})
        result['notes'].append('Anomaly labels describe the selected cohort and declared scoring rule; they are not calibrated probabilities or confirmed events.')
    if model is not None:record_estimator(result,model)
    result['plot']=_scatter(coordinates,labels,coordinate_names)
    if coordinates.shape[1]==1:result['notes'].append('The second plotted coordinate is a display-only zero strip, not a second measured feature.')
    result['notes'].append('Plots show at most 5,000 selected-cohort observations. Display thinning does not change fitting or summary counts; selected_row is not an original dataset row ID.')
    return result
