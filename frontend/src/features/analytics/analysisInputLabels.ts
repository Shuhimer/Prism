/** Display copy only: roles and column eligibility remain owned by their policies. */
export function analysisFeatureLabel(method:string,predictors=false):string{
 if(predictors||method==='vif')return 'Predictor columns (X)';
 if(method==='descriptive')return 'Columns to summarize';
 if(['normality','dagostino_normality','anderson_normality','qq','ecdf','distribution_fit'].includes(method))return 'Measurements to inspect';
 if(['onesample_t','ttest','paired_t','anova','welch_anova','binomial_test','chi_square','chi_square_gof','fisher_exact','levene','sign_test','mannwhitney','wilcoxon','kruskal','mcnemar','friedman','ks_2samp','bootstrap_mean_ci','bartlett','bayesian_mean','hotelling'].includes(method))return 'Measurements to compare';
 return 'Columns to analyze';
}
