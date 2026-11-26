import type {AnalysisConfig,AnalysisMethod,AnalysisResult,Dataset} from '../../types';

export type AnalysisFollowUp={
 id:string;
 method?:AnalysisMethod;
 title:string;
 reason:string;
 config?:AnalysisConfig;
};

const regressionMethods=new Set<AnalysisMethod>([
 'regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression',
]);
const normalityMethods=new Set<AnalysisMethod>(['normality','dagostino_normality','anderson_normality']);

function methodConfig(method:AnalysisMethod,features:string[],roles:Partial<Pick<AnalysisConfig,'target'|'group'|'order_column'|'order_columns'|'event_column'>>={}):AnalysisConfig{
 return {
  method,features:[...features],target:'',group:'',order_column:'',order_columns:[],event_column:'',
  k:3,eps:.7,min_samples:5,contamination:.05,correlation:'pearson',sample_size:50000,
  persist_model:false,execution_mode:'auto',...roles,
 };
}

/** Recommendations use the completed run's recorded inputs and never infer study roles. */
export function analysisFollowUps(result:AnalysisResult,dataset:Dataset|null,available:readonly AnalysisMethod[],guided=false,featureLimit:(method:AnalysisMethod)=>number):AnalysisFollowUp[]{
 if(guided)return [];
 const parameters=result.parameters;
 const availableSet=new Set(available);
 const currentFeatures=parameters.features||[];
 const numericNames=new Set((dataset?.columns||[]).filter(column=>column.numeric).map(column=>column.name));
 const numericFeatures=currentFeatures.filter(name=>numericNames.has(name));
 const candidates:AnalysisFollowUp[]=[];
 const add=(method:AnalysisMethod,title:string,reason:string,features:string[],roles:Partial<Pick<AnalysisConfig,'target'|'group'|'order_column'|'order_columns'|'event_column'>>={})=>{
  if(!availableSet.has(method)||!features.length||features.length>featureLimit(method))return;
  candidates.push({id:method,method,title,reason,config:methodConfig(method,features,roles)});
 };

 if(result.method==='descriptive'){
  add('normality','Check numeric distributions','Use a normality test as supporting evidence for the selected numeric measurements.',numericFeatures);
 }else if(normalityMethods.has(result.method)){
  add('qq','Inspect a normal Q–Q plot','Use a Q–Q plot to inspect departures and tails alongside the normality result.',numericFeatures);
 }else if(result.method==='correlation'){
  if(numericFeatures.length>=2)add('vif','Check predictor overlap with VIF','Pairwise correlations do not capture joint predictor overlap; VIF summarizes how well the other selected predictors explain each predictor.',numericFeatures);
 }else if(regressionMethods.has(result.method)){
  if(numericFeatures.length>=2)add('vif','Check predictor overlap with VIF','Assess linear overlap among the recorded regression predictors before interpreting individual coefficients.',numericFeatures);
 }
 if(candidates.length)return candidates;
 return [{id:'general',title:'Choose another analysis',reason:'This result does not imply one specific next test. Choose a method that matches your question and study design.'}];
}
