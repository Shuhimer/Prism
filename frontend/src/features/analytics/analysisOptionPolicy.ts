import type {AnalysisConfig} from '../../types';
import {additionalIds,additionalMethods} from './additionalMethods';
import {primaryControlKeys} from './primaryControlKeys';

export const analysisClassifiers=[...additionalIds('classification'),'logistic_classification','random_forest_classification','gradient_boosting_classification'];
export const legacyRegressors=['ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'];
export const legacyForests=['random_forest_classification','random_forest_regression','isolation_forest'];
export const legacyBoosting=['gradient_boosting_classification','gradient_boosting_regression'];
export const persistentAnalysisMethods=['regression','kmeans','pca','dbscan','isolation_forest'];

export function hasCommonModelParameters(method:string):boolean{
 return analysisClassifiers.includes(method)||legacyRegressors.includes(method)||legacyForests.includes(method)||['autoregression','regression','regression_compare','cox_ph','lof','kmeans','pca','dbscan','association_rules'].includes(method);
}

/** Use the same default values and conditions as the descriptor control renderer. */
export function activeAdditionalControls(config:AnalysisConfig){
 const spec=additionalMethods[config.method];
 const values=Object.fromEntries(Object.entries(spec?.controls||{}).map(([key,control])=>[key,config.algorithm_parameters?.[key]??control.default]));
 return Object.entries(spec?.controls||{}).filter(([,control])=>!control.when||Object.entries(control.when).every(([key,allowed])=>allowed.includes(values[key])));
}

export function hasOptionalAnalysisSettings(config:AnalysisConfig):boolean{
 const spec=additionalMethods[config.method];
 if(spec){const primary=primaryControlKeys(spec);return activeAdditionalControls(config).some(([key])=>!primary.has(key));}
 return hasCommonModelParameters(config.method)||persistentAnalysisMethods.includes(config.method)||['hdbscan','agglomerative_clustering','gaussian_mixture','levene','wilcoxon','mannwhitney'].includes(config.method);
}
