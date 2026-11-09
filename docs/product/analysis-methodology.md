# 분석 방법론과 기본 표시 순서

현재 분석 catalog는 실행 가능한 52개 방법을 11개 주분야에 한 번씩 배치합니다. 각 분야 안의 기본 순서는 기초적이고 일반적인 방법을 먼저 보여 주는 편집 순서입니다. 실사용 횟수를 수집한 인기 순위가 아닙니다.

## 실행 가능한 주분야

| 주분야 | 기본 표시 순서 |
| --- | --- |
| 기술통계·분포 (3) | 기술 통계 → 정규 Q–Q 그림 → 누적분포(ECDF) |
| 탐색적 분석·상관 (2) | 상관 분석(Pearson·Spearman) → Kendall tau-b |
| 통계적 추론·검정 (17) | 정규성 검정 → 독립표본 Welch t 검정 → 대응 t 검정 → 일표본 t 검정 → 일원 ANOVA → Levene/Brown–Forsythe → 카이제곱 독립성 검정 → Welch ANOVA → Mann–Whitney U → Wilcoxon 부호순위 → Kruskal–Wallis → Fisher 정확 검정 → 2표본 Kolmogorov–Smirnov → McNemar → Friedman → 평균 Bootstrap 신뢰구간 → Hotelling T² |
| 회귀 (11) | 선형 회귀 → Ridge → Lasso → Elastic Net → Random Forest 회귀 → Gradient Boosting 회귀 → SVR → Huber 강건 회귀 → 분위수 회귀 → PLS 회귀 → 공통 홀드아웃 회귀 비교 |
| 분류 (3) | Logistic 분류 → Random Forest 분류 → Gradient Boosting 분류 |
| 군집 분석 (5) | K-Means → 계층적 군집 → DBSCAN → Gaussian mixture → HDBSCAN |
| 시계열 분석 (2) | 자기회귀 예측 → 고전적 계절 분해 |
| 이상·변화 탐지 (5) | Isolation Forest → Local Outlier Factor → 다중 변화점(ruptures) → 회고적 CUSUM → Pettitt 변화점 |
| 연관·패턴 분석 (1) | Apriori 연관 규칙 |
| 차원 축소·특징 (1) | PCA |
| 생존 분석 (2) | Kaplan–Meier 생존 추정 → Cox 비례위험 회귀 |

## 원문의 중첩 방법론 분류

[참조 대화의 분석 방법론 정리](https://chatgpt.com/s/t_6af1c633ce6c8191adcf518fb7c381e2)는 `분석 목적 → 분석 방법론 → 알고리즘/모델 → 결과물`의 계층을 제안하고, 기술통계, EDA, 통계적 추론, 회귀, 분류, 군집, 시계열, 이상 탐지, 연관 패턴, 인과 추론·실험, 차원 축소·특징 추출, 최적화·의사결정, 딥러닝·비정형 데이터, 생성형 AI·지능형 분석의 14개 방법론을 나눕니다. 원문은 이 분류가 서로 겹칠 수 있다고 명시합니다.

앱은 이 14개를 그대로 실행 메뉴로 복제하지 않습니다. 겹치는 목적 분류는 API와 분석 agent가 사용하는 카탈로그 메타데이터에 제공합니다. UI는 위의 11개 주분야를 사용하며, 교차 분류를 검색할 추가 필터는 없습니다.

| 원문 방법론 facet | 현재 카탈로그와의 관계 |
| --- | --- |
| 기술통계 분석 | 기술 통계, Q–Q, ECDF |
| 탐색적 데이터 분석(EDA) | 기술 통계, Q–Q, ECDF, 정규성, 상관, Kendall, PCA |
| 통계적 추론 및 검정 | 추론·검정 주분야의 17개 방법 |
| 회귀 분석 | 회귀 주분야 및 Cox 비례위험 회귀 |
| 분류 분석 | 분류 주분야의 3개 방법 |
| 군집 분석 | 군집 주분야의 5개 방법 |
| 시계열 분석 및 예측 | 시계열 주분야와 ruptures, CUSUM, Pettitt |
| 이상 탐지 | Isolation Forest, LOF, ruptures, CUSUM, Pettitt |
| 연관 및 패턴 분석 | Apriori 연관 규칙 |
| 인과 추론 및 실험 분석 | 실행 가능한 방법 없음 |
| 차원 축소 및 특징 추출 | PCA |
| 최적화 및 의사결정 | 실행 가능한 방법 없음 |
| 딥러닝 및 비정형 데이터 분석 | 실행 가능한 방법 없음 |
| 생성형 AI 및 지능형 분석 | 분석 추정 method ID는 없음. 앱의 AI agent 기능은 별도이며 통계 모델로 등록되지 않음 |

정규성 검정은 통계적 추론·검정에 주배치하고, 분포 탐색 목적으로도 쓰일 수 있어 EDA facet에 포함합니다. PCA는 차원 축소에 주배치하고 EDA에도 포함합니다. 변화점 방법은 이상·변화 탐지에 주배치하고 시계열 분석 facet에도 포함합니다. 생존 분석은 원문 14개 분류에 직접 속하지 않아 별도 확장 주분야로 둡니다. 미지원 방법론 facet은 실행 가능한 메뉴가 아니며 이 분류 작업에서 새 알고리즘을 추가하지 않습니다.

## 구현 기준

주분야, 분야 안의 순서, 교차 facet은 `backend/app/features/analytics/methodology.py`의 catalog가 기준입니다. 서버 분석 catalog와 agent catalog는 이 메타데이터를 함께 제공합니다. 프런트엔드의 생성 파일을 바꾼 뒤에는 저장소 루트에서 `python scripts/update_analysis_catalog.py`를 실행하고, `python scripts/update_analysis_catalog.py --check`로 동기화 여부를 확인합니다. [작업 흐름과 메뉴 안내](navigation.md)에는 현재 UI의 실행 분야가, [분석 가이드](analytics.md)에는 분석 절차와 제한이 설명되어 있습니다.
