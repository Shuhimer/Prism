# 분석 방법론과 전문가 카탈로그

[English](analysis-methodology.md) · **한국어**

[목적별 분석 가이드](analysis-guide.ko.md) · [통계·예측 입력 가이드](statistics-input-guide.ko.md)

초보자는 분석 이름 대신 질문, 결과 변수, 관측 설계부터 정리하는 [목적별 분석 가이드](analysis-guide.ko.md)에서 시작할 수 있습니다. 전문가 카탈로그는 실행 가능한 102개 방법을 12개 주분야에 한 번씩 배치하며 각 방법을 직접 선택할 수 있습니다. 분야별 순서는 기초적이고 일반적인 방법을 앞에 두는 편집 순서이며 사용량 순위나 자동 추천 순위가 아닙니다. 예를 들어 추론·검정 분야에는 Shapiro–Wilk 진단, 단일표본·Welch·대응 t 검정, ANOVA, 범주형 검정과 순위 검정이 함께 있습니다. 한 분석을 모든 목적의 선행 단계로 뜻하지 않습니다. 정규성 검정은 분석 질문과 가정 검토에 필요할 때 사용하는 진단 중 하나입니다. 회귀는 선형·다항·규제 회귀부터, 이상치는 단순 통계 기준부터, 차원축소는 PCA·SVD부터 시작합니다. 시계열의 탐색용 분해는 앞에, 전문적인 변동성 모형은 뒤에 배치합니다. Mutual Information은 임베딩이 아닌 피처 점수 기능이므로 차원축소 방법 뒤에 배치합니다.

## 실행 가능한 주분야

분야를 열면 방법 버튼이 바로 표시됩니다. 정규성·t 검정·ANOVA와 같은 기본 방법부터 선택하고, 이름이나 분석 목적을 입력해 검색할 수 있습니다. 표의 순서와 실제 버튼 순서는 같은 서버 카탈로그를 사용합니다.

| 주분야 | 기본 표시 순서 |
| --- | --- |
| 기술통계·분포 (4) | 기술 통계 → 정규 Q–Q 그림 → 누적분포(ECDF) → 정규·감마·Weibull 최대우도 분포 적합 |
| 탐색적 분석·상관 (3) | 상관 분석(Pearson·Spearman) → Kendall tau-b → 분산팽창계수(VIF) |
| 통계적 추론·검정 (24) | Shapiro–Wilk 정규성 → 단일표본 t → 독립표본 t(Welch) → 대응표본 t → ANOVA → Welch ANOVA → 정확 이항 → 카이제곱 독립성 → 카이제곱 적합도 → Fisher 정확 → Levene → 단일표본 부호 → Mann–Whitney → Wilcoxon → Kruskal–Wallis → McNemar → Friedman → 두 표본 KS → Bootstrap 평균 신뢰구간 → Bartlett → D’Agostino–Pearson → Anderson–Darling → 베이지안 정규 평균 구간 → Hotelling T² |
| 회귀 (21) | 선형 → 다항 → Ridge → Lasso → Elastic Net → Poisson → Decision Tree → Random Forest → KNN → SVR → Gradient Boosting → XGBoost → LightGBM → CatBoost → Huber → 분위수 → PLS → Bayesian Ridge → 가산 스플라인(GAM) → 혼합효과 → 회귀 모델 비교 |
| 분류 (10) | Logistic → Decision Tree → Gaussian Naive Bayes → KNN → Random Forest → SVM → Gradient Boosting → XGBoost → LightGBM → CatBoost |
| 군집 분석 (8) | KMeans → 계층적 군집(Agglomerative) → DBSCAN → Gaussian Mixture → MiniBatch KMeans → HDBSCAN → BIRCH → Spectral |
| 시계열 분석 (8) | 고전적 계절 분해 → Holt–Winters → ETS → 자기회귀 → ARIMA → SARIMA → Prophet → GARCH 조건부 변동성 |
| 이상·변화 탐지 (9) | IQR → Robust Z-score → Isolation Forest → LOF → HBOS → One-Class SVM → CUSUM → Pettitt → ruptures |
| 연관·패턴 분석 (3) | Apriori·FP-Growth·Eclat 연관 규칙 |
| 차원 축소·특징 (8) | PCA → Truncated SVD → NMF → FastICA → Kernel PCA → t-SNE → UMAP → Mutual Information(피처 점수) |
| 최적화·의사결정 (2) | 선형계획법 (LP)·혼합 정수 선형계획법 (MILP) |
| 생존 분석 (2) | Kaplan–Meier 생존 추정 → Cox 비례위험 회귀 |

## 한 번에 선택할 수 있는 컬럼 수

표는 분석 설정의 **분석 대상·설명변수** 수를 나타냅니다. 목표값(Y), 그룹, 시간·순서, 사건 여부처럼 별도로 지정하는 역할은 이 수에 더하지 않습니다. 예를 들어 1,000열 데이터에서 다항 회귀를 실행한다면 전체에서 수치 후보를 평가하고, 원하는 설명변수 1~8개를 학습에 넣을 수 있습니다. 상호작용, 성분 수, 결측치로 인한 공통 관측 수 등은 선택한 조합으로 다시 확인합니다.

| 분야 | 직접 선택 범위와 예외 |
| --- | --- |
| 기술통계·분포 | 기술통계는 전체 또는 원하는 열을 선택합니다. Q–Q, ECDF, 분포 적합은 1~30개입니다. |
| 탐색적 분석·상관 | Pearson·Spearman 상관과 VIF는 2~30개, Kendall은 정확히 2개입니다. |
| 통계적 추론·검정 | 정확 이항·카이제곱 적합도는 1개, 대응 t·Wilcoxon·카이제곱 독립성·Fisher·McNemar는 2개입니다. Friedman은 3~30개, Hotelling은 2~30개, 나머지 검정은 1~30개입니다. 여러 열을 개별 검정하는 실행에서는 비교할 가설의 범위를 먼저 정하세요. |
| 회귀 | 다항 회귀 1~8개, GAM·혼합효과 1~10개, Poisson 1~20개, 나머지는 1~30개입니다. |
| 분류 | 10개 분류 모델 모두 설명변수 1~30개와 별도의 목표 클래스 열을 사용합니다. |
| 군집 | 가우시안 혼합은 1~10개, 계층적 군집·HDBSCAN은 1~20개, 나머지는 1~30개입니다. |
| 시계열 | 측정값 1개와 별도의 순서 열을 지정합니다. |
| 이상·변화 탐지 | CUSUM·Pettitt는 측정값 1개, ruptures는 1~10개, 나머지는 1~30개입니다. |
| 연관·패턴 | Apriori·FP-Growth·Eclat 모두 항목 열 2~30개입니다. |
| 차원 축소·특징 | 상호정보량은 전체 수치형 후보 또는 원하는 개수를 직접 선택합니다. Truncated SVD는 2~30개, t-SNE·UMAP은 1~20개, PCA·NMF·FastICA·Kernel PCA는 1~30개입니다. |
| 최적화 | 선형계획·혼합 정수 선형계획은 의사결정변수 1~30개와 별도의 제약 우변을 사용합니다. |
| 생존 | Kaplan–Meier는 기간과 사건 열만 지정합니다. Cox 회귀는 여기에 설명변수 1~30개를 추가합니다. |

[전체 후보 평가와 상위 N개 적용](statistics-input-guide.ko.md#1000개-후보-열에서-설명변수-좁히기) · [모델별 행 처리 범위](analysis-scope.ko.md)

## 방법·컬럼 사전 이용 가능성

전문가 카탈로그의 102개 방법은 계속 표시됩니다. 선택한 데이터셋에 대해 102개 방법의 상태를 확인합니다. 필요한 입력 역할을 맡을 호환 컬럼이 하나도 없거나 서버에서 방법을 실행할 수 없다고 확인되면 방법을 숨기지 않고 실행 선택만 막아 사유를 보여 줍니다. 입력 컬럼 목록도 숫자·범주·날짜/시간 자료형, 유효값·범주 수, 중복 역할처럼 확인된 비호환 사유를 표시하되 항목을 목록에서 제거하지 않습니다.

분석 길잡이에는 분포 진단과 기준값 비교를 위한 선택적 경로가 있습니다. 이 경로에서 안내하는 정규성 진단은 다음 분석을 고르거나 실행할 수 있는지를 자동 판정하지 않습니다. 전문가는 12개 분야의 102개 방법을 카탈로그에서 직접 선택할 수 있습니다.

데이터셋 전체 행 수와 카탈로그의 방법별 최소 행 하한만으로 불가능성을 입증할 수 있을 때에만 행 수 안내가 실행을 막습니다. 하한은 검정력이나 충분한 표본을 보장하지 않습니다. 최소 개수 이상의 행이 있어도 결측, 그룹별 관측, 완전한 대응 쌍, 열 rank, 클래스 균형, 시간 순서, 매개변수 설정에 따라 실행이 불가할 수 있습니다. 미리 계산된 컬럼 통계가 없거나 근사·미확인 정보라면 사용 불가로 단정하지 않고 상태를 미확인으로 남깁니다. 이 상태는 선택을 막지 않습니다. 현재 행 통계를 만들기 위해 전체 데이터를 다시 훑지 않습니다.

사전 이용 가능성은 자료형, 컬럼별 유효 개수·고유값, 전체 행 하한, 입력 역할 배정, 서버 지원처럼 저장된 메타데이터로 입증 가능한 차단 조건만 알려줍니다. 현재 메서드의 필수 역할에 맞춘 컬럼별 상태를 표시하며, 전체 방법 상태는 적합 컬럼을 배정할 수 있는지 요약합니다. 선택한 행의 joint completeness와 그룹별 count, 설정값, 방법 가정은 기존 분석 사전 검증이 계속 확인합니다. 이를 통과해도 독립성·대표성·정규성·검정력·인과성 같은 연구 가정이 검증된 것은 아닙니다. 기술통계는 상수 컬럼도 요약할 수 있으며, 다른 분석에는 변동성 등 별도 조건이 적용될 수 있습니다.

필수 결과·그룹·순서·사건 컬럼의 의미는 사용자가 명시적으로 정합니다. 저장된 메타데이터가 없거나 불완전하면 컬럼을 계속 선택할 수 있지만, 확인된 자료형·역할 충돌·변동성 위반은 입력 검증에서 안내합니다. 역할 매핑과 컬럼별 주변 통계는 짝지음이나 여러 컬럼의 공동 유효성을 입증하지 않으며, 선택한 설정의 사전 검증이 해당 조건을 확인합니다.

## 원문의 중첩 방법론 분류

[참조 대화의 분석 방법론 정리](https://chatgpt.com/s/t_6af1c633ce6c8191adcf518fb7c381e2)는 `분석 목적 → 분석 방법론 → 알고리즘/모델 → 결과물`의 계층을 제안하고, 기술통계, EDA, 통계적 추론, 회귀, 분류, 군집, 시계열, 이상 탐지, 연관 패턴, 인과 추론·실험, 차원 축소·특징 추출, 최적화·의사결정, 딥러닝·비정형 데이터, 생성형 AI·지능형 분석의 14개 방법론을 나눕니다. 원문은 이 분류가 서로 겹칠 수 있다고 명시합니다.

앱은 이 14개를 그대로 실행 메뉴로 복제하지 않습니다. 겹치는 목적 분류는 API와 분석 agent가 사용하는 카탈로그 메타데이터에 제공합니다. UI는 위의 12개 주분야를 사용하며, 교차 분류를 검색할 추가 필터는 없습니다.

| 원문 방법론 facet | 현재 카탈로그와의 관계 |
| --- | --- |
| 기술통계 분석 | 기술 통계, Q–Q, ECDF, 분포 적합 |
| 탐색적 데이터 분석(EDA) | 기술 통계, Q–Q, ECDF, 정규성, 상관, Kendall, PCA |
| 통계적 추론 및 검정 | 추론·검정 주분야의 24개 방법 |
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

정규성 검정은 통계적 추론·검정에 주배치하고, 분포 탐색 목적으로도 쓰일 수 있어 EDA facet에 포함합니다. 이 카탈로그 위치는 평균 비교 전 자동으로 정규성 검정을 통과해야 한다는 뜻이 아닙니다. 차원축소와 피처 점수는 차원 축소·특징에 주배치하며, PCA는 EDA facet에도 포함합니다. 변화점 방법은 이상·변화 탐지에 주배치하고 시계열 분석 facet에도 포함합니다. 생존 분석은 원문 14개 분류에 직접 속하지 않아 별도 확장 주분야로 둡니다. 인과 추론·실험, 딥러닝·비정형 데이터, 생성형 AI 분석은 계속 미지원입니다.

## 구현 기준

주분야, 분야 안의 순서, 교차 facet은 `backend/app/features/analytics/methodology.py`의 catalog가 기준입니다. 서버 분석 catalog와 agent catalog는 이 메타데이터를 함께 제공합니다. 방법을 추가하거나 순서를 바꿀 때에는 이 목록에 위치를 명시합니다. 매개변수 정의의 등록 순서는 표시 순서에 영향을 주지 않습니다. 원본 목록을 수정한 뒤에는 저장소 루트에서 `python scripts/update_analysis_catalog.py`를 실행하고, `python scripts/update_analysis_catalog.py --check`로 동기화 여부를 확인합니다. [작업 흐름과 메뉴 안내](navigation.ko.md)에는 현재 UI의 실행 분야가, [목적별 분석 가이드](analysis-guide.ko.md)에는 초보자 경로와 대표 선택 사례가, [분석 가이드](analytics.ko.md)에는 분석 절차와 제한이 설명되어 있습니다.

포아송 회귀의 자동 선택은 후보 컬럼을 함께 사용했을 때 0건인 관측이 완전히 분리되는지도 표본에서 확인합니다. 수동 선택에서도 같은 문제가 있는지 학습 데이터로 다시 검사합니다. 이 경우 설명변수를 바꾸면 추정 가능한 조합을 찾을 수 있습니다.

## 기초 방법의 근거와 범위

기본·일반적인 방법을 앞에 두는 기준은 분석 질문의 기본 형태와 입력 설계를 설명하기 쉬운 순서입니다. 외부 사용량을 측정한 인기 순위는 아닙니다. 기존 Pearson·Spearman 설정, Welch 독립표본 t 검정, 단순·다중 선형 회귀를 별도 이름으로 다시 세지 않습니다. 정확 이항, 단일표본 부호, 카이제곱 적합도, Poisson 회귀는 기존 방법이 받지 못하던 한 모집단의 비율·중앙값·범주 분포와 횟수 결과를 위한 실제 실행 방법입니다. AutoML·딥러닝은 추가하지 않았습니다.

- [UCLA: Choosing the Correct Statistical Test](https://stats.oarc.ucla.edu/other/mult-pkg/whatstat/) — 결과 자료형과 독립·대응 설계에 따른 대표적 검정을 비교하는 일반 지침입니다. 한 모집단의 중앙값·이항·적합도 검정을 기존 평균 검정과 구분하는 근거로 사용했습니다.
- [SciPy: binomtest](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.binomtest.html) — 성공 수·시행 수에 대한 정확 검정과 비율 신뢰구간의 API를 확인했습니다. 앱은 사용자가 성공 상태와 대립가설을 지정하게 합니다.
- [statsmodels: sign_test](https://www.statsmodels.org/stable/generated/statsmodels.stats.descriptivestats.sign_test.html) — 기준 위·아래 관측을 세고 동률을 제외하는 부호 검정 정의를 확인했습니다. 앱은 같은 원리의 정확 이항 계산을 사용하며 양의 부호 확률 구간을 중앙값 구간으로 표현하지 않습니다.
- [SciPy: chisquare](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chisquare.html) — 지정한 확률의 다항분포에 대한 적합도 검정, 기대빈도와 자유도 조건을 확인했습니다. 앱은 전체 범주와 확률을 미리 받으며 분포 매개변수를 자료에서 적합하지 않습니다. 작은 기대빈도의 p값 처리 방식은 [입력 가이드](statistics-input-guide.ko.md#한-모집단의-비율중앙값범주-분포)를 따릅니다.
- [SciPy: monte_carlo_test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.monte_carlo_test.html) — 지정한 귀무분포에서 통계량을 모의 생성해 관측값과 비교하고 수치적 동률을 고려하는 원리를 확인했습니다. 앱의 적합도 경로는 원본 행 대신 다항 빈도를 생성하며 반복 횟수·난수 시드·계산 허용오차와 Monte Carlo 오차를 기록합니다.
- [UCLA: Poisson Regression](https://stats.oarc.ucla.edu/r/dae/poisson-regression/) 및 [statsmodels: GLM](https://www.statsmodels.org/stable/generated/statsmodels.genmod.generalized_linear_model.GLM.html) — 횟수 자료, 조건부 평균·분산, log link와 노출량 offset의 의미를 확인했습니다. 현재 앱은 같은 노출량의 횟수 회귀만 제공하고 offset 입력은 제공하지 않습니다.

공식 라이브러리의 전체 기능이 앱에서 모두 지원된다는 뜻은 아닙니다. 실제 컬럼 역할, 처리 범위, 신뢰구간·예측 평가·시나리오 제한은 [통계·예측 입력 가이드](statistics-input-guide.ko.md)에 명시합니다.
