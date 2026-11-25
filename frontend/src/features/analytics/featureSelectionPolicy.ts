import {additionalMethods,additionalFamily} from './additionalMethods';
import type {AnalysisMethod,AnalysisConfig} from '../../types';
import type {FeaturePolicy} from './MethodGuidance';

// The catalog remains authoritative. These caps also apply before its request resolves.
const limits:Partial<Record<AnalysisMethod,number>>={binomial_test:1,chi_square_gof:1,paired_t:2,wilcoxon:2,kendall:2,cusum:1,pettitt:1,autoregression:1,seasonal_decompose:1,kaplan_meier:0,ruptures:10,gaussian_mixture:10,hdbscan:20,agglomerative_clustering:20,chi_square:2,mcnemar:2,fisher_exact:2};
export function analysisFeatureLimit(method:AnalysisMethod,policies:Record<string,FeaturePolicy>,columnCount:number){
 const policy=policies[method];
 return policy?policy.maximum??columnCount:['descriptive','mutual_information'].includes(method)?columnCount:additionalMethods[method]?.maximum_features??limits[method]??30;
}
export function analysisRoleColumns(config:AnalysisConfig){
 const roles=new Set<string>();
 const family=additionalFamily(config.method);
 if(['classification','regression','mixed','feature_selection','optimization'].includes(family||''))roles.add(config.target);
 if(['grouped','mixed','optimization'].includes(family||''))roles.add(config.group);
 if(family==='forecast')roles.add(config.order_column||'');
 if(['regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','logistic_classification','random_forest_classification','gradient_boosting_classification','kaplan_meier','cox_ph'].includes(config.method))roles.add(config.target);
 if(['ttest','anova','mannwhitney','kruskal','levene','welch_anova','ks_2samp'].includes(config.method))roles.add(config.group);
 if(config.method==='seasonal_decompose')roles.add(config.order_column||'');
 if(['cusum','pettitt','ruptures','autoregression'].includes(config.method))for(const key of config.order_columns?.length?config.order_columns:[config.order_column||''])roles.add(key);
 if(['kaplan_meier','cox_ph'].includes(config.method))roles.add(config.event_column||'');
 roles.delete('');return roles;
}
export function compatibleAnalysisFeatures(method:AnalysisMethod,names:readonly string[],columns:readonly {name:string;numeric:boolean;dtype?:string}[],policies:Record<string,FeaturePolicy>,excluded:ReadonlySet<string>=new Set()){
 const categorical=['binomial_test','chi_square_gof'].includes(method);
 const allowed=new Set(columns.filter(column=>method==='descriptive'||(categorical?categoryColumnCompatible({...column,dtype:column.dtype||'VARCHAR'}):column.numeric)).map(column=>column.name));
 return [...new Set(names)].filter(name=>allowed.has(name)&&!excluded.has(name)).slice(0,analysisFeatureLimit(method,policies,columns.length));
}
export function orderColumnCompatible(column:{numeric:boolean;dtype:string},position:number){return position>0||column.numeric||/^(DATE$|TIMESTAMP)/i.test(column.dtype);}

export function categoryColumnCompatible(column:{numeric:boolean;dtype:string}){
 const dtype=column.dtype.trim().toUpperCase();
 return !/[\[\]]/.test(dtype)&&(column.numeric||['BOOL','BOOLEAN','OBJECT','STRING','STR','CATEGORY','VARCHAR','CHAR','BPCHAR','TEXT'].includes(dtype)||/^(VARCHAR|CHAR|ENUM)\(/.test(dtype));
}

export function numericRoleOptions(columns:readonly {name:string;numeric:boolean}[],excluded:string|undefined){
 return columns.filter(column=>column.numeric&&column.name!==excluded).map(column=>({value:column.name,label:column.name}));
}

/** Normalize only methods with strict scalar group roles; keep other methods' contracts. */
export function compatibleAnalysisGroup(method:AnalysisMethod,current:string,columns:readonly {name:string;numeric:boolean;dtype:string;unique:number;unique_approximate?:boolean}[]){
 if(!['welch_anova','ks_2samp'].includes(method))return current;
 const valid=(column:typeof columns[number])=>categoryColumnCompatible(column)&&(column.unique_approximate||column.unique>=2&&column.unique<=(method==='ks_2samp'?2:20));
 if(columns.some(column=>column.name===current&&valid(column)))return current;
 return (columns.find(column=>!column.numeric&&valid(column))||columns.find(valid))?.name||'';
}

/** Descriptive supports every source type, including text and dates. An empty saved
 * selection is intentional; only a fresh visit defaults to all source columns. */
export function descriptiveInitialFeatures(columns:readonly {name:string;numeric:boolean;dtype?:string}[],policies:Record<string,FeaturePolicy>,saved:readonly string[]|null=null){
 return compatibleAnalysisFeatures('descriptive',saved??columns.map(column=>column.name),columns,policies);
}
