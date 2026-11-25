import type {AnalysisResult, ResultMetric} from '../../../types';

type Translate = (key:string)=>string;
type Interpolate = (key:string, values:(string|number)[])=>string;
const regressions = new Set(['regression','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','polynomial_regression','decision_tree_regression','knn_regression','bayesian_ridge','poisson_regression','xgboost_regression','lightgbm_regression','catboost_regression','gam']);
const classifiers = new Set(['logistic_classification','random_forest_classification','gradient_boosting_classification','decision_tree_classification','svm_classification','knn_classification','gaussian_naive_bayes','xgboost_classification','lightgbm_classification','catboost_classification']);
const clusters = new Set(['kmeans','dbscan','hdbscan','agglomerative_clustering','minibatch_kmeans','spectral_clustering','birch']);
const embeddings = new Set(['pca','kernel_pca','fast_ica','nmf','truncated_svd','tsne','umap']);
const anomalies = new Set(['isolation_forest','lof','one_class_svm','robust_zscore','iqr_outliers','hbos']);
const forecasts = new Set(['autoregression','arima','sarima','holt_winters','ets','garch','prophet']);

function finite(value:unknown):value is number { return typeof value === 'number' && Number.isFinite(value); }
function available(item:ResultMetric) {
  return [item.status,item.value_status].every(status=>status == null || ['ok','available','finite','computed','success'].includes(status));
}
function metric(result:AnalysisResult, labels:string[]):number|undefined {
  const item=result.metrics.find(item=>labels.includes(item.label) && available(item) && finite(item.value));
  return item && finite(item.value) ? item.value : undefined;
}
function format(value:number) { return Number(value.toPrecision(4)).toString(); }
function percent(value:number) { return format(value*100); }
function count(value:number|undefined):value is number { return finite(value) && Number.isSafeInteger(value) && value>=0; }
function scope(result:AnalysisResult,t:Translate):string {
  if(result.evaluation?.evaluation_kind==='holdout')return t('on held-out observations');
  if(result.evaluation?.evaluation_kind==='training')return t('on the data used to fit the model');
  return t('with no recorded validation scope');
}

/** Interpret only recorded evidence; plots and persisted artifacts never imply validation. */
export function interpretModels(result:AnalysisResult,t:Translate,tx:Interpolate):string[] {
  const method=result.method;
  const output:string[]=[];
  const target=result.parameters?.target || t('the target');
  if(method==='vif') {
    const rows=result.tables.find(table=>table.columns.includes('vif_status'))?.rows??[];
    const unbounded=rows.filter(row=>row.vif_status==='unbounded').length;
    const constant=rows.filter(row=>row.vif_status==='constant').length;
    if(unbounded)output.push(tx('{0} predictors are linearly dependent on other predictors in the analyzed rows. Review the observation count and the definitions of these variables.',[unbounded]));
    if(constant)output.push(tx('{0} predictors are constant in these rows, so their VIF is undefined.',[constant]));
    const highest=rows.filter(row=>row.vif_status==='finite'&&finite(row.vif)&&row.vif>=1&&typeof row.predictor==='string')
      .sort((a,b)=>Number(b.vif)-Number(a.vif))[0];
    if(highest)output.push(tx('Among the finite values, {0} has the largest VIF ({1}). A value near one indicates little linear overlap in this sample.',[String(highest.predictor),format(Number(highest.vif))]));
    return output;
  }
  if(method==='poisson_regression') {
    const deviance=metric(result,['Holdout mean Poisson deviance']);
    const mae=metric(result,['MAE']);
    if(finite(deviance)&&deviance>=0&&result.evaluation?.evaluation_kind==='holdout')output.push(tx('For {0}, held-out Poisson deviance is {1}; smaller values mean better count predictions on the same evaluation data.',[target,format(deviance)]));
    if(finite(mae)&&mae>=0)output.push(tx('Predictions for {0} miss by {1} counts on average, {2}.',[target,format(mae),scope(result,t)]));
    if(!output.length)output.push(t('No usable count-prediction error is recorded; the coefficient table alone does not establish prediction accuracy.'));
    return output;
  }
  if(regressions.has(method)) {
    const rmse=metric(result,['RMSE']);
    if(finite(rmse)&&rmse>=0)output.push(tx('For {0}, prediction error (RMSE) is {1} in its original units, {2}. Smaller errors are better for the same target and evaluation data.',[target,format(rmse),scope(result,t)]));
    const r2=metric(result,['R²','Holdout R²','홀드아웃 R²']);
    if(finite(r2)&&r2<=1)output.push(r2<0
      ? tx('R² is {0}, {1}: predictions performed worse than using that evaluation set’s mean as a constant prediction.',[format(r2),scope(result,t)])
      : tx('R² is {0}, {1}: this describes fit relative to a constant mean prediction, not the percentage of predictions that are correct.',[format(r2),scope(result,t)]));
    if(!output.length)output.push(t('A regression result is available, but no usable prediction-error metric is recorded. The coefficient table or fitted plot alone does not show performance on new data.'));
    if(result.evaluation?.evaluation_kind!=='holdout')output.push(t('These results do not establish prediction accuracy on new observations; validation evidence is needed.'));
    if(method==='regression'&&result.ols?.interaction_centering?.method==='training_mean')
      output.push(t('Each main-effect coefficient is the slope when the other predictors are at their training means. The interaction describes how that slope changes.'));
    if(method==='quantile_regression')output.push(t('This model predicts the selected conditional quantile rather than an average; use pinball loss to assess that quantile.'));
    return output;
  }
  if(classifiers.has(method)) {
    const accuracy=metric(result,['Accuracy']);
    const balanced=metric(result,['Balanced accuracy']);
    if(finite(accuracy)&&accuracy>=0&&accuracy<=1)output.push(tx('For {0}, {1}% of class predictions were correct, {2}. Compare with class frequencies to judge usefulness.',[target,percent(accuracy),scope(result,t)]));
    if(finite(balanced)&&balanced>=0&&balanced<=1)output.push(tx('Balanced accuracy is {0}%: recall is averaged equally across classes, so large classes do not dominate this score.',[percent(balanced)]));
    if(!output.length)output.push(t('The classification output is available, but a usable accuracy metric is not recorded. A confusion matrix shows which classes were confused within its evaluation cohort.'));
    if(result.evaluation?.evaluation_kind!=='holdout')output.push(t('These results do not establish prediction accuracy on new observations; validation evidence is needed.'));
    return output;
  }
  if(method==='regression_compare') {
    const rows=result.tables.find(table=>table.title==='Shared holdout comparison')?.rows ?? [];
    const ranked=rows.filter(row=>typeof row.model==='string'&&finite(row.RMSE)&&row.RMSE>=0).sort((a,b)=>(a.RMSE as number)-(b.RMSE as number));
    if(ranked.length&&result.evaluation?.evaluation_kind==='holdout')output.push(tx('{0} has the smallest recorded RMSE ({1}) in this shared holdout comparison. A single split does not establish a reliable winner for future data.',[String(ranked[0].model),format(ranked[0].RMSE as number)]));
    else output.push(t('The comparison table lists model errors; a fair ranking needs usable error values and recorded shared holdout evidence.'));
    return output;
  }
  if(clusters.has(method)) {
    const n=metric(result,['군집 수','Fitted clusters','Clusters found','Selected density clusters']);
    if(n===0)output.push(t('No density clusters were found with these settings. Observations marked as noise are outside the detected dense groups.'));
    else if(count(n))output.push(tx('The method found {0} clusters among selected observations. Their labels do not establish real-world classes.',[n]));
    else output.push(t('The cluster output groups observations by the chosen features and settings; the display alone does not establish distinct real-world populations.'));
    const noise=metric(result,['노이즈 행','Noise observations']);
    if(count(noise))output.push(tx('{0} observations were marked as noise. This means they did not join a density cluster, not that they are confirmed errors.',[noise]));
    const silhouette=metric(result,['Silhouette','Silhouette (bounded display cohort)']);
    if(finite(silhouette)&&silhouette>=-1&&silhouette<=1)output.push(tx('Silhouette is {0} on the evaluated observations, possibly a bounded sample. Nearer 1 means greater separation in the fitted feature space.',[format(silhouette)]));
    return output;
  }
  if(method==='gaussian_mixture') {
    if(result.mixture_model?.converged===false)return [t('The mixture model did not converge. Its components and scores should not be treated as a settled fit; review the settings before drawing conclusions.')];
    const n=result.mixture_model?.components;
    if(count(n))output.push(tx('The fitted mixture uses {0} overlapping components. These are model distributions, not confirmed classes or separate populations.',[n]));
    else output.push(t('The mixture output describes overlapping distributions in the selected feature space; component assignments do not establish true classes.'));
    output.push(t('AIC and BIC compare compatible fits on the same observations and representation; smaller values favor that trade-off between fit and complexity, not proven predictive accuracy.'));
    return output;
  }
  if(embeddings.has(method)) {
    if(method==='pca') {
      const ratios=result.metrics.filter(item=>/^PC\d+ 설명 분산$/.test(item.label)&&available(item)&&finite(item.value)&&item.value>=0&&item.value<=1);
      const total=ratios.reduce((sum,item)=>sum+(item.value as number),0);
      if(ratios.length&&total<=1+1e-8)output.push(tx('The {0} reported principal components retain {1}% of variation in the standardized fitted features. This is information about feature variation, not prediction accuracy.',[ratios.length,percent(Math.min(1,total))]));
    }
    if(method!=='pca') {
      const components=metric(result,['Components']);
      const observations=metric(result,['Fitted observations']);
      if(count(components)&&components>0&&count(observations))output.push(tx('{0} fitted observations are represented by {1} component coordinates. These summarize patterns rather than predict an outcome.',[observations,components]));
      if(method==='truncated_svd') {
        const ratios=result.tables.find(table=>table.title==='Uncentered explained variance')?.rows.filter(row=>finite(row.ratio)&&row.ratio>=0&&row.ratio<=1) ?? [];
        const total=ratios.reduce((sum,row)=>sum+(row.ratio as number),0);
        if(ratios.length&&total<=1+1e-8)output.push(tx('The reported SVD components account for {0}% of variance in the scaled, uncentered representation; this differs from centered PCA.',[percent(Math.min(1,total))]));
      }
      if(method==='nmf') {
        const error=metric(result,['Reconstruction Frobenius error']);
        if(finite(error)&&error>=0)output.push(tx('Reconstruction error is {0} in the scaled representation. Smaller values mean a closer reconstruction when comparing the same data and scaling.',[format(error)]));
      }
    }
    if(!output.length)output.push(t('The component coordinates provide a lower-dimensional description of the fitted observations. A visible pattern is exploratory evidence, not a validated class or prediction.'));
    if(method==='tsne'||method==='umap')output.push(t('Nearby points can suggest local similarity, but distances between separated groups and their apparent sizes should not be read as direct measurements in the original data.'));
    return output;
  }
  if(anomalies.has(method)) {
    const flagged=metric(result,['이상치','Flagged observations']);
    if(count(flagged))output.push(tx('The selected rule flagged {0} observations as unusual. Review these observations; a flag is not a confirmed error or event probability.',[flagged]));
    else output.push(t('The anomaly output identifies observations unusual under the selected scoring rule; it does not confirm mistakes or assign calibrated event probabilities.'));
    return output;
  }
  if(method==='cusum'||method==='pettitt') {
    const split=metric(result,['분할 이전 유효 행 수']);
    if(count(split)&&split>0)output.push(tx('The largest change score occurs after ordered observation {0}. This is a candidate split in the selected series, not proof of a cause or a confirmed event.',[split]));
    else output.push(t('The change-score plot highlights candidate shifts in the ordered series. Its highest score alone does not confirm a change or explain its cause.'));
    return output;
  }
  if(method==='ruptures') {
    const n=metric(result,['Detected change points']);
    if(count(n))output.push(tx('The configured segmentation returned {0} change points. Their number and location depend on the chosen cost, penalty and minimum segment size; they do not identify causes.',[n]));
    else output.push(t('The segmentation describes candidate boundaries under the chosen settings; the plot alone does not establish statistically confirmed changes.'));
    return output;
  }
  if(forecasts.has(method)) {
    const error=metric(result,['Chronological one-step RMSE','Chronological holdout RMSE','Chronological holdout mean RMSE']);
    if(finite(error)&&error>=0&&result.evaluation?.evaluation_kind==='holdout')output.push(tx('Held-out forecast error (RMSE) is {0} in the series’ units. Future periods may have different errors.',[format(error)]));
    else output.push(t('Forecast output is available, but usable chronological validation evidence is not recorded. Future values are model estimates.'));
    const baseline=metric(result,['Last-value baseline RMSE','Last-observation baseline RMSE']);
    if(finite(error)&&error>=0&&finite(baseline)&&baseline>=0&&result.evaluation?.evaluation_kind==='holdout')output.push(error<baseline
      ? t('The recorded forecast RMSE is lower than the last-value baseline on this holdout period; this comparison may change in another period.')
      : t('The recorded forecast RMSE does not improve on the last-value baseline on this holdout period.'));
    if(method==='autoregression')output.push(t('Validation checked one-step predictions using observed history. The future path reuses predictions, so errors can accumulate.'));
    if(method==='garch')output.push(t('GARCH models changing conditional variance. The mean forecast error does not measure how well its volatility estimates are calibrated.'));
    return output;
  }
  if(method==='seasonal_decompose') {
    const period=result.decomposition?.period;
    if(count(period)&&period>0)output.push(tx('The series was separated into trend, a repeating seasonal pattern of {0} observations, and a remainder. The period is a modeling setting, not proof that this cycle exists.',[period]));
    else output.push(t('The decomposition separates the selected series into trend, seasonality and remainder under the specified settings; it is descriptive rather than a validated forecast.'));
    return output;
  }
  if(['association_rules','fpgrowth','eclat'].includes(method)) {
    const n=metric(result,['Matching rules','Association rules']);
    if(count(n))output.push(tx('{0} association rules met the configured thresholds in the selected transactions. This count depends on the thresholds and itemset limits.',[n]));
    const rows=result.tables.find(table=>table.columns.includes('antecedent')&&table.columns.includes('lift'))?.rows ?? [];
    const rules=rows.filter(row=>typeof row.antecedent==='string'&&typeof row.consequent==='string'&&finite(row.lift)&&row.lift>=0&&finite(row.confidence)&&row.confidence>=0&&row.confidence<=1).sort((a,b)=>(b.lift as number)-(a.lift as number));
    if(rules.length)output.push(tx('Among displayed rules, {0} → {1} has the highest lift ({2}); {3}% of transactions containing the first side also contain the second. This is co-occurrence, not causation.',[String(rules[0].antecedent),String(rules[0].consequent),format(rules[0].lift as number),percent(rules[0].confidence as number)]));
    else output.push(t('No usable rule details are recorded. Rule counts depend on the chosen thresholds and do not establish causation.'));
    return output;
  }
  if(method==='mutual_information') {
    const rows=result.tables.find(table=>table.title==='Mutual information feature scores')?.rows ?? [];
    const ranked=rows.filter(row=>typeof row.feature==='string'&&finite(row.mutual_information)&&row.mutual_information>=0).sort((a,b)=>(b.mutual_information as number)-(a.mutual_information as number));
    if(ranked.length)output.push(tx('{0} has the highest recorded dependence score with {1} ({2}). This estimates association in the selected observations, not predictive importance or causation.',[String(ranked[0].feature),target,format(ranked[0].mutual_information as number)]));
    else output.push(t('No usable feature-dependence score is recorded. These scores estimate association with the target, not predictive importance or causation.'));
    return output;
  }
  if(method==='mixed_effects') {
    const groups=metric(result,['Groups']);
    const between=metric(result,['Random intercept variance (standardized target)']);
    const residual=metric(result,['Residual variance (standardized target)']);
    if(count(groups)&&groups>0)output.push(tx('The model fitted {0} across {1} groups, allowing each group its own baseline level.',[target,groups]));
    if(finite(between)&&between>=0&&finite(residual)&&residual>=0)output.push(tx('Estimated between-group baseline variance is {0}, versus residual variance {1}, in standardized target units. These are fitted model estimates, not held-out accuracy.',[format(between),format(residual)]));
    if(!output.length)output.push(t('The fitted model allows group-specific baselines, but usable group or variance evidence is not recorded.'));
    return output;
  }
  if(method==='linear_programming'||method==='mixed_integer_programming') {
    const objective=metric(result,['Objective value']);
    const optimal=result.metrics.find(item=>item.label==='Proven optimal'&&available(item));
    const proven=optimal?.value===1 || (optimal?.value as unknown)===true;
    if(finite(objective))output.push(proven
      ? tx('The solver reports an optimal feasible solution with objective value {0}, within numerical tolerance and the stated constraints. This conclusion is conditional on the supplied model.',[format(objective)])
      : tx('A feasible solution has objective value {0}, but optimality was not proven. Review the solver status before using it as the best available decision.',[format(objective)]));
    else output.push(t('No usable objective value is recorded. Review the solver status for infeasibility, unboundedness or a time limit before treating any displayed output as a solution.'));
    return output;
  }
  return [];
}
