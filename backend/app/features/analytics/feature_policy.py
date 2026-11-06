"""Input semantics shared by execution, validation, recommendation and the catalog."""
INDEPENDENT={'ecdf','qq','normality','onesample_t','ttest','anova','mannwhitney','kruskal','levene'}
PAIRED={'paired_t','wilcoxon','kendall'}
ORDERED={'cusum','pettitt','autoregression'}
MULTI={'correlation','hotelling','association_rules','kmeans','pca','dbscan','isolation_forest','lof'}


def feature_policy(method):
    if method=='ruptures':return {'mode':'ordered_joint','minimum':1,'maximum':10,'description':'Joint offline change-point segmentation of 1–10 measured columns. Supply separate order columns; no random sampling or missing observations.'}
    if method=='descriptive':return {'mode':'descriptive','minimum':1,'maximum':None,'description':'Each selected column is summarized according to its data type. Select all columns without a 30-column limit.'}
    if method in INDEPENDENT:return {'mode':'independent','minimum':1,'maximum':30,'description':'Each selected column is analyzed separately. Results and invalid-column reasons are listed per column; test p-values include Holm correction.'}
    if method in PAIRED:return {'mode':'paired','minimum':2,'maximum':2,'description':'Exactly two columns form one paired or bivariate analysis; rows must refer to matched observations.'}
    if method in ORDERED:return {'mode':'ordered','minimum':1,'maximum':1,'description':'Select one measured column and a separate order column. Multiple measures require separate runs.'}
    if method=='kaplan_meier':return {'mode':'survival','minimum':0,'maximum':0,'description':'Uses duration and event columns only; no predictor selection is required.'}
    return {'mode':'joint','minimum':3 if method=='friedman' else 2 if method in MULTI else 1,'maximum':30,'description':'Selected columns form one joint multivariate analysis. Roles, complete observations and model assumptions are checked together.'}
