import type {AnalysisResult} from '../../types';
export function hasModelRangeStatus(value:unknown):boolean{
 return Array.isArray(value)?value.some(hasModelRangeStatus):value==='overflow'||value==='underflow';
}
export function mixtureProjection(result:AnalysisResult){
 const model=result.mixture_model;
 if(result.method!=='gaussian_mixture')return null;
 const fitted=model?.fitted_rows??result.plot?.fitted_rows,displayed=model?.displayed_rows??result.plot?.displayed_rows;
 return {fitted:typeof fitted==='number'&&Number.isFinite(fitted)?fitted:null,displayed:typeof displayed==='number'&&Number.isFinite(displayed)?displayed:null,features:model?.projection_features??result.plot?.projection_features??[],space:model?.plot_coordinate_space??result.plot?.coordinate_space??'',converged:model?.converged};
}
