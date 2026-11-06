# 단변량·다변량·회귀·변화 탐지 확장

> **시점 기록:** 아래 검토·설계·측정 수치와 당시 미구현 항목은 작성 시점의 근거를 보존한다. 현재 기능·운영 계약은 [현행 문서 목록](../../README.md)을 기준으로 확인한다.


현재는 [ruptures 기반 다중 변화점 탐지](../../product/change-points.md)도 제공합니다. 아래의 “여러 변화점은 다음 설계 범위”는 당시 기록입니다.

기존 15개에서 **33개 분석 방법**으로 확장했다. 알고리즘 수와 모든 통계 방법론의 완전한 구현은 다르다. 아래는 실제 구현 계약이다.

| 목적 | 추가 방법 | 입력/주요 결과 |
|---|---|---|
| 단변량 평균 추론 | 일표본 t | 첫 변수와 기준 평균, 양측 p-value, 평균 95% t 신뢰구간 |
| 대응 관측 비교 | 대응 t, Wilcoxon 부호순위 | 같은 행에 짝지어진 두 변수; 독립 집단 비교와 구분 |
| 반복측정 비교 | Friedman | 동일 대상 한 행, 조건별 열 3개 이상, 완전한 대상 10개 이상 |
| 분산 동질성 | 중앙값 중심 Levene/Brown–Forsythe | 범주 집단별 첫 변수, 2~20집단·유효값 각 3개 이상 |
| 다변량 평균 | 일표본 Hotelling T² | 변수별 공통 기준 평균, 비특이 표본 공분산, T²·F·p-value |
| 순위 연관 | Kendall tau-b | 두 변수의 완전한 쌍, 동률 고려 |
| 규제 선형 회귀 | Ridge, Lasso, Elastic Net | alpha 설정; Elastic Net l1_ratio=0.5 |
| 강건·조건부 분포 회귀 | Huber, 분위수 회귀 | Huber epsilon 기본값 1.35; 분위수 q 설정·pinball loss |
| 비선형 회귀 | Random Forest, Histogram Gradient Boosting, RBF SVR | 트리 깊이/반복 수 고정 상한; SVR C 설정 |
| 잠재성분 회귀 | PLS | 최대 2개 성분, 입력 변수 수 이내 |
| 변화 후보 탐지 | 회고적 중심화 CUSUM, Pettitt | 단일 수치 측정·고유 수치/시간 순서 열, 경계 전후 평균·후보 위치·점수 |

## 가정과 제한

회귀는 최소 20개 완전한 행, 무작위 seed=42 75/25 홀드아웃이다. StandardScaler를 학습 집합에만 적합하여 전처리 누출을 방지한다. R²·RMSE·MAE, 실제/예측 그림을 제공한다. 선형 계수는 표준화 공간 기준이며 유의성 추론이 아니다. Random Forest 불순도 중요도는 카디널리티 등의 편향이 있다. 수렴 경고는 결과에 표시한다. 튜닝·교차검증·시계열 분할·예측구간은 포함하지 않으므로 그룹/시계열 의존 자료에 무작위 분할을 적용하지 않는다. 새 회귀 모델은 결과 저장/대시보드 연결을 지원하고, 기존 안전한 추론 모델 저장 포맷을 확장하지 않았다.

Hotelling은 독립·다변량 정규성과 가역 공분산을 요구한다. 현재 기준 평균은 모든 변수에 같은 값을 적용한다. Wilcoxon은 차이 분포의 대칭성을 검토해야 하며 영차이 제외, 연속성 보정 점근 양측 검정이다. Friedman의 카이제곱 근사는 작은 표본/조건 수에서 제한되며 사후 검정을 제공하지 않는다. Levene 기각 실패는 등분산성의 증명이 아니다.

변화 탐지는 순서 열로 정렬하며 순서 결측·중복·무한대를 거절한다. 측정 결측은 제외하고 보고한다. Pettitt는 rankdata의 평균 순위를 사용한 단일 변화 검정이며 `min(1,2 exp(-6 K²/(n³+n²)))` 근사 p-value를 제공한다. 동률·자기상관에 대한 보정은 없다. CUSUM은 전체 표본 평균으로 중심화한 누적합의 절대 최대점이며 온라인 기준선/임계값이나 유의확률을 제공하지 않는다. 양쪽 모두 후보를 확정된 사건으로 표현하지 않는다. 여러 변화점·주기성·추세 제거·온라인 경보는 다음 설계 범위다.

기존 전체 분석 100,000행 상한/명시적 표본 정책을 유지한다. SVR·분위수 회귀는 유효 관측 10,000개 이하를 요구한다. 변화 탐지는 시간 순서 왜곡 방지를 위해 표본 모드를 거절한다. 1억 행을 dataframe으로 수집하지 않는다. 그림은 최대 5,000점, 테이블은 최대 1,000행이다.

## 근거 자료

기존 조사에 더해 다음 공식 API/사용자 가이드와 고전 방법을 참고했다. 최신 웹 문서와 설치 라이브러리 버전의 차이는 실제 계산 기준값 시험으로 검증한다.

- [SciPy 통계 검정 목록](https://docs.scipy.org/doc/scipy/reference/stats.html): ttest_1samp, ttest_rel, wilcoxon, levene, friedmanchisquare, kendalltau
- [scikit-learn 선형 모델](https://scikit-learn.org/stable/modules/linear_model.html): 규제·강건·분위수 회귀
- [앙상블 회귀](https://scikit-learn.org/stable/modules/ensemble.html), [SVR](https://scikit-learn.org/stable/modules/svm.html#regression), [PLS](https://scikit-learn.org/stable/modules/cross_decomposition.html)
- [데이터 누출과 전처리](https://scikit-learn.org/stable/common_pitfalls.html#data-leakage)
- Pettitt (1979), A Non-Parametric Approach to the Change-Point Problem, Applied Statistics 28(2), 126–135, DOI: 10.2307/2346729.
- Hotelling (1931), The Generalization of Student's Ratio, Annals of Mathematical Statistics 2(3), 360–378, DOI: 10.1214/aoms/1177732979.

검증은 모든 신규 방법의 API 투영/요청 경로, SciPy 검정 기준값, Hotelling 독립 계산, 인위적인 변화 경계, 행 순서 변경 불변성, 잘못된 순서/표본 거절을 포함한다.
