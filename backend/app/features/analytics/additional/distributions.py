"""MLE distribution fits; fitted-parameter KS distance is not a calibrated p-value."""
import numpy as np
from scipy import stats
from .contracts import fail


def run(frame,request,p,result):
    raw=frame[request.features[0]].to_numpy(dtype=np.longdouble)
    positive=p['distribution']!='normal';origin=np.longdouble(0) if positive else np.median(raw)
    scale=np.max(np.abs(raw-origin))
    if not scale or not np.isfinite(scale):fail('Distribution fitting requires varying, representable observations.')
    x=np.asarray((raw-origin)/scale,dtype=float)
    if positive and np.any(x<=0):fail('Gamma and Weibull fits require strictly positive values; no shift or deletion is performed.')
    distribution={'normal':stats.norm,'gamma':stats.gamma,'weibull':stats.weibull_min}[p['distribution']]
    fitted=distribution.fit(x,**({'floc':0} if positive else {}));shape=fitted[:-2];location,width=fitted[-2:]
    if not np.isfinite(fitted).all() or width<=0:fail('Distribution MLE is numerically unavailable. Rescale or choose another distribution.')
    native_loc=origin+np.longdouble(location)*scale;native_scale=np.longdouble(width)*scale
    if not np.isfinite(float(native_loc)) or not np.isfinite(float(native_scale)):fail('Fitted parameters exceed Float64 range; rescale consistently.')
    params=[{'parameter':'location','value':float(native_loc)},{'parameter':'scale','value':float(native_scale)}]+[{'parameter':f'shape_{i+1}','value':float(v)} for i,v in enumerate(shape)]
    distance=stats.kstest(x,distribution.cdf,args=fitted).statistic
    result['metrics']=[{'label':'Selected observations','value':len(x)},{'label':'Fitted CDF KS distance (no p-value)','value':float(distance)}]
    result['tables']=[{'title':'Fitted distribution parameters','columns':['parameter','value'],'rows':params}]
    counts,edges=np.histogram(x,bins=p['bins'],density=True);centers=(edges[:-1]+edges[1:])/2
    density=distribution.pdf(centers,*fitted)
    result['plot']={'kind':'multi_line','extended':True,'x_axis_type':'value','x_label':'Conditioned measurement','y_label':'Density in conditioned units','data':[{'x':float(a),'value':float(b),'group':group} for group,values in [('Observed histogram density',counts),('Fitted density',density)] for a,b in zip(centers,values) if np.isfinite(b)]}
    result['notes']+=['Maximum-likelihood fit on the selected cohort. Gamma/Weibull location is fixed at zero and requires positive data. Normal location and scale are fitted.',
       'KS distance is descriptive: parameters were estimated from these same data, so a standard one-sample KS p-value would be invalid and is not reported.',
       f'Display coordinate = (measurement − {origin}) / {scale}; tabulated location/scale use original units. Density depends on these display units.']
    return result
