# 분석 방법론과 기본 표시 순서

현재 분석 catalog는 실행 가능한 97개 방법을 12개 주분야에 한 번씩 배치합니다. 각 분야 안의 기본 순서는 기초적이고 일반적인 방법을 먼저 보여 주는 편집 순서입니다. 실사용 횟수를 수집한 인기 순위가 아닙니다. 정규성 검정은 Shapiro–Wilk를 첫 항목으로 유지하고 대체 진단법은 뒤에 둡니다. 회귀는 선형·규제 회귀부터, 이상치는 단순 통계 기준부터, 차원축소는 PCA·SVD부터 시작합니다. 시계열의 탐색용 분해는 앞에, 전문적인 변동성 모형은 뒤에 배치합니다. Mutual Information은 임베딩이 아닌 피처 점수 기능이므로 차원축소 방법 뒤에 배치합니다.

## 실행 가능한 주분야

| 주분야 | 기본 표시 순서 |
| --- | --- |
| 기술통계·분포 (4) | 기술 통계 → 정규 Q–Q 그림 → 누적분포(ECDF) → 정규·감마·Weibull 최대우도 분포 적합 |
| 탐색적 분석·상관 (2) | 상관 분석(Pearson·Spearman) → Kendall tau-b |
| 통계적 추론·검정 (21) | Shapiro–Wilk 정규성 → 독립표본 t(Welch) → 대응표본 t → 단일표본 t → ANOVA → 카이제곱 → Levene → Mann–Whitney → Wilcoxon → Kruskal–Wallis → Welch ANOVA → Fisher 정확 → 두 표본 KS → McNemar → Friedman → Bootstrap 평균 신뢰구간 → Bartlett → D’Agostino–Pearson → Anderson–Darling → 베이지안 정규 평균 구간 → Hotelling T² |
| 회귀 (20) | 선형 → Ridge → Lasso → Elastic Net → 다항 → Decision Tree → Random Forest → KNN → Gradient Boosting → SVR → XGBoost → LightGBM → CatBoost → Huber → 분위수 → PLS → Bayesian Ridge → 가산 스플라인(GAM) → 혼합효과 → 회귀 모델 비교 |
| 분류 (10) | Logistic → Decision Tree → Gaussian Naive Bayes → KNN → Random Forest → SVM → Gradient Boosting → XGBoost → LightGBM → CatBoost |
| 군집 분석 (8) | KMeans → 계층적 군집(Agglomerative) → DBSCAN → Gaussian Mixture → MiniBatch KMeans → HDBSCAN → BIRCH → Spectral |
| 시계열 분석 (8) | 고전적 계절 분해 → 자기회귀 → ARIMA → Holt–Winters → SARIMA → ETS → Prophet → GARCH 조건부 변동성 |
| 이상·변화 탐지 (9) | IQR → Robust Z-score → Isolation Forest → LOF → HBOS → One-Class SVM → CUSUM → Pettitt → ruptures |
| 연관·패턴 분석 (3) | Apriori·FP-Growth·Eclat 연관 규칙 |
| 차원 축소·특징 (8) | PCA → Truncated SVD → t-SNE → UMAP → Kernel PCA → FastICA → NMF → Mutual Information(피처 점수) |
| 최적화·의사결정 (2) | 선형계획법 (LP)·혼합 정수 선형계획법 (MILP) |
| 생존 분석 (2) | Kaplan–Meier 생존 추정 → Cox 비례위험 회귀 |

## 원문의 중첩 방법론 분류

[참조 대화의 분석 방법론 정리](https://chatgpt.com/s/t_6af1c633ce6c8191adcf518fb7c381e2)는 `분석 목적 → 분석 방법론 → 알고리즘/모델 → 결과물`의 계층을 제안하고, 기술통계, EDA, 통계적 추론, 회귀, 분류, 군집, 시계열, 이상 탐지, 연관 패턴, 인과 추론·실험, 차원 축소·특징 추출, 최적화·의사결정, 딥러닝·비정형 데이터, 생성형 AI·지능형 분석의 14개 방법론을 나눕니다. 원문은 이 분류가 서로 겹칠 수 있다고 명시합니다.

앱은 이 14개를 그대로 실행 메뉴로 복제하지 않습니다. 겹치는 목적 분류는 API와 분석 agent가 사용하는 카탈로그 메타데이터에 제공합니다. UI는 위의 12개 주분야를 사용하며, 교차 분류를 검색할 추가 필터는 없습니다.

| 원문 방법론 facet | 현재 카탈로그와의 관계 |
| --- | --- |
| 기술통계 분석 | 기술 통계, Q–Q, ECDF, 분포 적합 |
| 탐색적 데이터 분석(EDA) | 기술 통계, Q–Q, ECDF, 정규성, 상관, Kendall, PCA |
| 통계적 추론 및 검정 | 추론·검정 주분야의 21개 방법 |
| 회귀 분석 | 회귀 주분야의 GAM 포함 및 Cox 비례위험 회귀 |
| 분류 분석 | 분류 주분야의 10개 방법 |
| 군집 분석 | 군집 주분야의 8개 방법 |
| 시계열 분석 및 예측 | AR·ARIMA·SARIMA·Holt–Winters·ETS·Prophet, GARCH 변동성, ruptures, CUSUM, Pettitt |
| 이상 탐지 | Isolation Forest·LOF·One-class SVM·강건 Z 점수·IQR·HBOS, ruptures, CUSUM, Pettitt |
| 연관 및 패턴 분석 | Apriori·FP-Growth·Eclat 연관 규칙 |
| 인과 추론 및 실험 분석 | 실행 가능한 방법 없음. 예측·시뮬레이션·최적화 결과는 인과 효과가 아님 |
| 차원 축소 및 특징 추출 | PCA·Kernel PCA·FastICA·NMF·Truncated SVD·UMAP·t-SNE·상호정보량 점수 |
| 최적화 및 의사결정 | LP·MILP. 사용자가 정의한 목적계수와 제약식에 대한 최적화이며 인과 분석은 아님 |
| 딥러닝 및 비정형 데이터 분석 | 실행 가능한 방법 없음. CPU 부스팅·UMAP은 딥러닝으로 분류하지 않음 |
| 생성형 AI 및 지능형 분석 | 분석 추정 method ID는 없음. 앱의 AI agent 기능은 별도이며 통계 모델로 등록되지 않음. AutoML도 제공하지 않음 |

정규성 검정은 통계적 추론·검정에 주배치하고, 분포 탐색 목적으로도 쓰일 수 있어 EDA facet에 포함합니다. 차원축소와 피처 점수는 차원 축소·특징에 주배치하며, PCA는 EDA facet에도 포함합니다. 변화점 방법은 이상·변화 탐지에 주배치하고 시계열 분석 facet에도 포함합니다. 생존 분석은 원문 14개 분류에 직접 속하지 않아 별도 확장 주분야로 둡니다. 인과 추론·실험, 딥러닝·비정형 데이터, 생성형 AI 분석은 계속 미지원입니다.

## 구현 기준

주분야, 분야 안의 순서, 교차 facet은 `backend/app/features/analytics/methodology.py`의 catalog가 기준입니다. 서버 분석 catalog와 agent catalog는 이 메타데이터를 함께 제공합니다. 방법을 추가하거나 순서를 바꿀 때에는 이 목록에 위치를 명시합니다. 매개변수 정의의 등록 순서는 표시 순서에 영향을 주지 않습니다. 원본 목록을 수정한 뒤에는 저장소 루트에서 `python scripts/update_analysis_catalog.py`를 실행하고, `python scripts/update_analysis_catalog.py --check`로 동기화 여부를 확인합니다. [작업 흐름과 메뉴 안내](navigation.md)에는 현재 UI의 실행 분야가, [분석 가이드](analytics.md)에는 분석 절차와 제한이 설명되어 있습니다.
