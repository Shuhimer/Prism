"""Bounded distribution diagnostics, rank tests and local density outliers."""
import warnings
import numpy as np
import pandas as pd
from scipy import stats
from fastapi import HTTPException
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler
from .analysis import table


def run(frame, request, features, result):
    method = request.method
    values = frame[features[0]].replace([np.inf, -np.inf], np.nan)
    valid = values.dropna().to_numpy()
    result.update(used_rows=len(valid), dropped_rows=len(frame)-len(valid))
    result['notes'] = ['독립 관측과 표본 추출을 확인하세요. 표본 모드의 결과는 표본에 한정됩니다.']
    if method in {'ecdf', 'qq', 'normality'}:
        if len(valid) < 3 or np.ptp(valid) == 0:
            raise HTTPException(422, '분포 진단에는 변동이 있는 유효 관측값이 3개 이상 필요합니다.')
        ordered = np.sort(valid)
        if method == 'ecdf':
            x, counts = np.unique(ordered, return_counts=True)
            probabilities = np.cumsum(counts) / len(valid)
            # Preserve right-continuous ECDF semantics; never silently thin steps.
            if len(x) > 5000: raise HTTPException(422, 'ECDF 그림은 고유값 5,000개 이하를 지원합니다. 표본 크기를 줄여 주세요.')
            result['plot'] = {'kind':'line','x_axis_type':'value','step':'end','x_label':features[0],'y_label':'누적확률 P(X≤x)','data':[{'x':float(a),'label':str(a),'value':float(b)} for a,b in zip(x,probabilities)]}
            result['notes'].append('X=관측값, Y=P(X≤x). 동일값의 빈도를 합산한 우연속 계단 함수입니다. 관측 범위의 누적확률을 표시합니다.')
        elif method == 'qq':
            theoretical, observed = stats.probplot(valid, fit=False)
            indexes = np.linspace(0,len(valid)-1,min(5000,len(valid)),dtype=int)
            result['plot'] = {'kind':'scatter','x_label':'표준 정규 이론 분위수','y_label':features[0],'data':[{'x':float(theoretical[i]),'y':float(observed[i]),'group':'정규 Q-Q','size':1} for i in indexes]}
            result['notes'].append('X=표준 정규 이론 분위수, Y=관측 분위수. 직선에서 벗어나는 모양으로 꼬리·비대칭을 검토합니다. 그림은 최대 5,000점이며 검정이 아닙니다.')
        else:
            if len(valid)>10000: raise HTTPException(422, 'Normality testing supports at most 10,000 valid observations. Select an explicit sample of up to 10,000 rows.')
            if len(valid)>5000:
                from .features.analytics.scope import NORMALITY_WARNING
                result['notes'].append(NORMALITY_WARNING)
            with warnings.catch_warnings():
                warnings.filterwarnings('ignore',message='scipy.stats.shapiro: For N > 5000.*',category=UserWarning)
                test=stats.shapiro(valid)
            result['metrics']=[{'label':'Shapiro–Wilk W','value':test.statistic},{'label':'p-value','value':test.pvalue}]
            result['notes'].append('귀무가설: 정규분포에서 추출되었습니다. 큰 p-value는 정규성의 증명이 아닙니다. Q-Q 그림과 함께 판단하세요.')
    elif method in {'mannwhitney','kruskal'}:
        if request.group not in frame or pd.api.types.is_numeric_dtype(frame[request.group]): raise HTTPException(422,'범주형 집단 열을 선택해 주세요.')
        groups=[]; labels=[]; excluded=[]
        parts=frame.loc[frame[request.group].notna()].groupby(request.group,sort=False,observed=True)
        if method=="kruskal" and parts.ngroups>20: raise HTTPException(422,"Kruskal–Wallis supports at most 20 input groups.")
        for label, part in parts:
            group=part[features[0]].replace([np.inf,-np.inf],np.nan).dropna().to_numpy()
            if method=='kruskal' and len(group)<5:
                excluded.append({'group':str(label),'valid_rows':len(group),'reason':'Fewer than 5 valid rows'})
                continue
            if len(group)<(5 if method=='kruskal' else 2): raise HTTPException(422,'각 집단에는 Kruskal–Wallis 5개, Mann–Whitney 2개 이상의 유효값이 필요합니다.')
            labels.append(str(label));groups.append(group)
        if method=='kruskal' and len(groups)<2: raise HTTPException(422,'Kruskal–Wallis requires at least two groups with 5 or more valid rows after exclusions.')
        if not 2<=len(groups)<=20 or (method=='mannwhitney' and len(groups)!=2): raise HTTPException(422,'Mann–Whitney는 정확히 2집단, Kruskal–Wallis는 2~20집단이 필요합니다.')
        if np.ptp(np.concatenate(groups))==0: raise HTTPException(422,'모든 관측값이 같아 순위 검정을 계산할 수 없습니다.')
        test=stats.mannwhitneyu(*groups,alternative='two-sided',method='asymptotic') if method=='mannwhitney' else stats.kruskal(*groups)
        result['metrics']=[{'label':'검정 통계량','value':test.statistic},{'label':'p-value','value':test.pvalue}]
        if method=='mannwhitney': result['metrics'].append({'label':'P(A>B)+0.5P(A=B)','value':test.statistic/(len(groups[0])*len(groups[1]))})
        result['tables']=[table('집단별 순위 검정 요약',pd.DataFrame([{'group':label,'count':len(g),'median':np.median(g)} for label,g in zip(labels,groups)]))]
        if method=='kruskal':
            result['group_selection']={'minimum_valid_rows':5,'included_groups':labels,'excluded_groups':excluded}
            if excluded:
                result['tables'].append(table('Excluded groups',pd.DataFrame(excluded)))
                result['notes'].append('Groups with fewer than 5 finite observations were excluded: '+', '.join(f"{g['group']} ({g['valid_rows']})" for g in excluded)+'. Results apply only to the included groups, not all original groups.')
        result['used_rows']=sum(map(len,groups));result['dropped_rows']=len(frame)-result['used_rows']
        result['notes'].append('분포·순위를 비교하며 분포 모양 가정 없이 단순한 중앙값 차이 검정으로 해석할 수 없습니다. 동률 보정 사용; Mann–Whitney는 연속성 보정 점근 양측 검정입니다. Kruskal 유의 결과만으로 차이가 있는 집단 쌍을 특정할 수 없습니다.')
    else:
        complete=frame[features].replace([np.inf,-np.inf],np.nan).dropna()
        if len(features)<2 or not 5<=len(complete)<=10000 or (complete.nunique()<2).all(): raise HTTPException(422,'LOF는 수치 변수 2개 이상, 변동이 있는 완전한 행 5~10,000개가 필요합니다.')
        from .features.analytics.estimators import neighbor_options,record as record_estimator
        model=LocalOutlierFactor(n_neighbors=min(request.hyperparameters.neighbors,len(complete)-1),contamination=request.contamination,**neighbor_options(request.hyperparameters))
        labels=model.fit_predict(StandardScaler().fit_transform(complete))
        record_estimator(result,model)
        result.update(used_rows=len(complete),dropped_rows=len(frame)-len(complete))
        result['metrics']=[{'label':'이상치','value':int((labels==-1).sum())},{'label':'이웃 수','value':model.n_neighbors_}]
        result['tables']=[table('LOF 점수 (처음 1,000행)',pd.DataFrame({'source_row':complete.index.to_numpy()+1,'label':labels,'LOF':-model.negative_outlier_factor_}))]
        indexes=np.linspace(0,len(complete)-1,min(5000,len(complete)),dtype=int)
        result['plot']={'kind':'scatter','data':[{'x':float(complete.iloc[i,0]),'y':float(complete.iloc[i,1]),'size':1,'group':str(labels[i])} for i in indexes]}
        result['notes'].append('표준화한 전체 선택 변수로 밀도를 계산합니다. LOF가 클수록 국소 이상 가능성이 큽니다. -1=이상치. 그림은 첫 두 변수의 최대 5,000점입니다. novelty 예측용 모델이 아닌 현재 데이터의 이상치 탐지입니다.')
    return result
