"""Input semantics shared by execution, validation, recommendation and the catalog."""
INDEPENDENT={'sign_test','bootstrap_mean_ci','welch_anova','ks_2samp','ecdf','qq','normality','onesample_t','ttest','anova','mannwhitney','kruskal','levene'}
PAIRED={'paired_t','wilcoxon','kendall'}
ORDERED={'seasonal_decompose','cusum','pettitt','autoregression'}
MULTI={'correlation','hotelling','association_rules'}


def feature_policy(method):
    from .additional.catalog import get_spec
    spec=get_spec(method)
    if spec:
        modes={'independent':'independent','grouped':'independent','forecast':'ordered','feature_selection':'screening'}
        return {'mode':modes.get(spec['family'],'joint'),
                'minimum':spec['minimum_features'],'maximum':spec['maximum_features'],'description':spec['description']}

    if method in {'kmeans','pca','dbscan','isolation_forest','lof'}:
        return {'mode':'joint','minimum':1,'maximum':30,'description':'One or more numeric features form a joint model. A single plotted coordinate uses a display-only zero strip, not an invented second feature. PCA component count cannot exceed selected features.'}
    if method=='hdbscan':return {'mode':'joint','minimum':1,'maximum':20,'description':'1–20 numeric features in a fixed standardized Euclidean density model; bounded complete rows, explicit min-samples convention and visible noise. Membership strength is not calibrated confidence.'}
    if method=='agglomerative_clustering':return {'mode':'joint','minimum':1,'maximum':20,'description':'1–20 numeric features, fixed standard scaling and 1–20 clusters; a bounded complete-row cohort under quadratic work/distance-memory budgets. Ward requires Euclidean; cosine rejects centered zero vectors.'}
    if method=='vif':return {'mode':'joint','minimum':2,'maximum':30,'description':'Select 2–30 numeric predictor columns. Each factor uses the same complete observations across all selected columns.'}
    if method=='gaussian_mixture':return {'mode':'joint','minimum':1,'maximum':10,'description':'1–10 numeric features form one standardized mixture model; 1–8 components, settings-specific complete-row budget and model-relative responsibilities.'}
    if method in {'binomial_test','chi_square_gof'}:return {'mode':'categorical_single','minimum':1,'maximum':1,'description':'One scalar categorical column; exact full-source counts. Declare the success state and null proportion for a binomial test, or the complete null support and probabilities for goodness-of-fit.'}
    if method=='fisher_exact':return {'mode':'categorical_pair','minimum':2,'maximum':2,'description':'Exactly two independent categorical columns with two observed levels per axis; full counts or an explicit uniform complete-pair sample, fixed two-sided Fisher p and conditional odds ratio/CI with component budgets.'}
    if method=='mcnemar':return {'mode':'binary_paired','minimum':2,'maximum':2,'description':'Ordered before/after columns from matched observations, two shared typed states and an explicit positive_category token; same coding is required.'}
    if method=='chi_square':return {'mode':'categorical_pair','minimum':2,'maximum':2,'description':'Exactly two distinct scalar categorical columns; full pairwise-complete contingency counts, at most 20 observed categories per axis.'}
    if method=='ruptures':return {'mode':'ordered_joint','minimum':1,'maximum':10,'description':'Joint offline change-point segmentation of 1–10 measured columns. Supply separate order columns; no random sampling or missing observations.'}
    if method=='descriptive':return {'mode':'descriptive','minimum':1,'maximum':None,'description':'Each selected column is summarized according to its data type. Select all columns without a 30-column limit.'}
    if method in INDEPENDENT:return {'mode':'independent','minimum':1,'maximum':30,'description':'Each selected column is analyzed separately. Results and invalid-column reasons are listed per column; test p-values include Holm correction.'}
    if method in PAIRED:return {'mode':'paired','minimum':2,'maximum':2,'description':'Exactly two columns form one paired or bivariate analysis; rows must refer to matched observations.'}
    if method in ORDERED:return {'mode':'ordered','minimum':1,'maximum':1,'description':'Select one measured column and a separate order column. Multiple measures require separate runs.'}
    if method=='kaplan_meier':return {'mode':'survival','minimum':0,'maximum':0,'description':'Uses duration and event columns only; no predictor selection is required.'}
    return {'mode':'joint','minimum':3 if method=='friedman' else 2 if method in MULTI else 1,'maximum':30,'description':'Selected columns form one joint multivariate analysis. Roles, complete observations and model assumptions are checked together.'}


def numeric_features(request,numeric):
    """Preserve legacy omitted selections and the survival duration role."""
    if request.method=='kaplan_meier':
        return [request.target]
    if request.method=='vif':
        return request.features
    names=request.features if 'features' in request.model_fields_set else numeric[:8]
    return list(dict.fromkeys(names))


def numeric_feature_count_error(method,features):
    """Check the selection before dispatching or collecting observations."""
    if method=='kaplan_meier':
        return None
    policy=feature_policy(method)
    minimum,maximum=policy['minimum'],policy['maximum']
    if minimum<=len(features) and (maximum is None or len(features)<=maximum):
        return None
    if policy['mode'] in {'paired','ordered'}:
        return policy['description']
    kind='column' if method=='descriptive' else 'numeric feature'
    if len(features)<minimum:
        return f'Select at least {minimum} {kind}{"s" if minimum!=1 else ""}.'
    return f'Select at most {maximum} {kind}s.'
