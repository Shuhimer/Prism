import {SelectField} from '../../components';
import {NumericParameter} from './NumericParameter';
import {t} from '../../i18n';
import type {AnalysisConfig} from '../../types';
import type {Hyperparameters} from './AnalysisOptions';
export function CommonModelOptions({config,batch,change}:{config:AnalysisConfig;batch:boolean;change:(c:AnalysisConfig)=>void}){
 const m=config.method,h=config.hyperparameters||{};
 const set=(key:keyof Hyperparameters,value:number|string|boolean)=>change({...config,hyperparameters:{...h,[key]:value}});
 const num=(key:keyof Hyperparameters,label:string,initial:number,min:number,max:number,step:number|'any'=1)=><NumericParameter key={key} label={label} value={h[key] as number??initial} min={min} max={max} step={step} onChange={value=>set(key,value)}/>;
 const check=(key:keyof Hyperparameters,label:string,initial:boolean)=><label className="settings-check"><input type="checkbox" checked={h[key] as boolean??initial} onChange={e=>set(key,e.target.checked)}/>{t(label)}</label>;
 const forest=['random_forest_regression','random_forest_classification'].includes(m),boost=m.startsWith('gradient_boosting');
 return <>
 {m==='pca'&&<>{!batch&&<SelectField label={t('PCA solver')} value={h.pca_solver||'auto'} options={['auto','full','covariance_eigh','randomized'].map(value=>({value,label:t(value)}))} onChange={value=>set('pca_solver',value)}/>} {!batch&&(!h.pca_solver||['auto','randomized'].includes(h.pca_solver))&&num('seed','Random seed',42,0,2147483647)} {num('pca_components','PCA component count',2,1,Math.min(10,Math.max(1,config.features.length)))}<p className="small-note">{t('One component uses a PC1 observation strip. With two or more components, the plot shows PC1/PC2; loadings and explained variance retain every selected component.')}</p>{batch&&num('batch_size','Training batch rows',8192,128,32768)}</>}
 {m==='svr'&&<>
  <SelectField label={t('SVR kernel')} value={h.svr_kernel||'rbf'} options={['rbf','linear','poly','sigmoid'].map(value=>({value,label:value}))} onChange={value=>set('svr_kernel',value)}/>
  {(h.svr_kernel||'rbf')!=='linear'&&<><SelectField label="Gamma" value={typeof h.gamma==='number'?'value':h.gamma||'scale'} options={[{value:'scale',label:'scale'},{value:'auto',label:'auto'},{value:'value',label:t('Custom numeric value')}]} onChange={value=>set('gamma',value==='value'?.1:value)}/>{typeof h.gamma==='number'&&<NumericParameter label="Gamma value" value={h.gamma} min={.000001} max={100000} step="any" onChange={value=>set('gamma',value)}/>}</>}
  {h.svr_kernel==='poly'&&num('svr_degree','Polynomial degree',3,2,5)}
  {['poly','sigmoid'].includes(h.svr_kernel||'rbf')&&num('svr_coef0','Kernel offset (coef0)',0,-10,10,'any')}
  <details><summary>{t('Solver settings')}</summary>{num('svr_max_iter','SVR maximum iterations',10000,100,50000)}</details>
 </>}
 {m==='logistic_classification'&&<><SelectField label={t('Logistic solver')} value={h.logistic_solver||'lbfgs'} options={['lbfgs','newton-cg'].map(value=>({value,label:value}))} onChange={value=>set('logistic_solver',value)}/>{num('logistic_tol','Logistic convergence tolerance',.0001,.00000001,.1,'any')}</>}
 {m==='kmeans'&&<>{!batch&&<SelectField label={t('K-means algorithm')} value={h.kmeans_algorithm||'lloyd'} options={['lloyd','elkan'].map(value=>({value,label:value}))} onChange={value=>set('kmeans_algorithm',value)}/>}<SelectField label={t('Centroid initialization')} value={h.kmeans_init||'k-means++'} options={['k-means++','random'].map(value=>({value,label:value}))} onChange={value=>set('kmeans_init',value)}/>{batch?<>{num('batch_size','Training batch rows',8192,128,32768)}{num('kmeans_batch_passes','Full-data training passes',1,1,10)}<p className="small-note">{t('Batch training uses partial_fit. Initialization count, Lloyd iterations and tolerance do not apply.')}</p></>:num('kmeans_tol','Convergence tolerance',.0001,.000001,.1,'any')}</>}
 {['dbscan','lof'].includes(m)&&<><SelectField label={t('Neighbor search algorithm')} value={h.neighbor_algorithm||'auto'} options={['auto','ball_tree','kd_tree','brute'].map(value=>({value,label:t(value)}))} onChange={value=>set('neighbor_algorithm',value)}/><SelectField label={t('Distance metric')} value={h.distance_metric||'euclidean'} options={['euclidean','manhattan','chebyshev'].map(value=>({value,label:value}))} onChange={value=>set('distance_metric',value)}/>{h.neighbor_algorithm!=='brute'&&<details><summary>{t('Neighbor search settings')}</summary>{num('leaf_size','Tree leaf size',30,10,100)}<p className="small-note">{t('Leaf size affects tree-based neighbor search; the backend may choose brute-force search.')}</p></details>}</>}
 {(forest||boost||m==='isolation_forest')&&<details><summary>{t('Additional model settings')}</summary>
  {forest&&<>{num('min_samples_split','Minimum rows to split a node',2,2,200)}<SelectField label={t('Features considered per split')} value={h.forest_max_features||'default'} options={['default','all','sqrt','log2'].map(value=>({value,label:t(value)}))} onChange={value=>set('forest_max_features',value)}/>{check('forest_bootstrap','Bootstrap training rows',true)}</>}
  {boost&&<>{num('max_leaf_nodes','Maximum leaf nodes',31,2,128)}{num('l2_regularization','Boosting L2 regularization',0,0,100000,'any')}</>}
  {m==='isolation_forest'&&<>{num('iforest_max_samples','Rows per isolation tree',256,2,100000)}{num('iforest_max_features','Feature fraction per isolation tree',1,.01,1,'any')}{check('iforest_bootstrap','Bootstrap isolation rows',false)}<p className="small-note">{t('Rows per tree are capped at the available training rows. Applied settings show the actual value.')}</p></>}
 </details>}
 </>;
}
