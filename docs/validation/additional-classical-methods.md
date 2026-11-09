# 고전 통계·마이닝 분석 확장 검증

공유된 분석 방법론 분류를 기준으로 실행 가능한 45개 방법을 추가했다. 기존 52개와 합쳐 12개 실행 분야, 97개 방법이다. AutoML과 딥러닝은 추가하지 않았다. 기본·일반적인 방법을 각 분야 앞에 두며 별도 정렬 UI는 만들지 않았다.

## 구현 경로

- 회귀·분류: 다항 회귀, Gaussian additive spline 회귀(GAM), Bayesian Ridge, 의사결정나무, KNN, SVM 분류, Gaussian Naive Bayes, CPU XGBoost·LightGBM·CatBoost. 새 지도 모델 15종은 학습 전처리와 홀드아웃을 분리하고 저장 실행의 입력 변경 시뮬레이션·민감도 곡선·두 변수 응답 표면을 지원한다. JSON 예측 상태는 최대 8 MB이며 별도 전체 행 모델 자산은 만들지 않는다.
- 분포·추론: D’Agostino–Pearson, Anderson–Darling, Bartlett, 정규–역감마 사전분포 기반 평균 추정, 정규·Gamma·Weibull MLE 적합, random-intercept 혼합효과. 여러 독립 컬럼의 결과는 한 비교 표에서 확인한다. 추정된 분포에 표준 KS p-value를 잘못 적용하지 않는다.
- 군집·차원축소·이상치: MiniBatch KMeans, Spectral, BIRCH, Kernel PCA, ICA, NMF, SVD, t-SNE, UMAP, One-Class SVM, robust Z, IQR, HBOS, mutual information.
- 패턴: 기존 Apriori에 실제 FP-tree 기반 FP-Growth와 vertical transaction-set 기반 Eclat을 추가했다. 자원 한도를 넘으면 불완전한 규칙을 전체 결과처럼 반환하지 않는다.
- 시계열: ARIMA, SARIMA, Holt–Winters, ETS state space, GARCH, Prophet. 고유한 규칙 격자의 연속 창을 사용하며 무작위 표본이나 결측 삭제를 적용하지 않는다. Prophet은 실제 날짜/타임스탬프를 요구한다. GARCH는 수준 예측과 구분해 조건부 변동성을 표시한다.
- 최적화: 실제 HiGHS LP/MILP. 모든 제약행을 유지하고 목적함수·변수 경계·정수 여부를 명시한다. 실행 제한에 도달한 feasible 해와 optimal 증명을 구분한다.

요청 문자열로 임의 모듈을 import하지 않는다. 신뢰된 메서드 정의에서 역할, 컬럼 수, 주요 매개변수, 처리 한도를 공유한다. API·UI·에이전트가 같은 설정 정의를 사용한다. 에이전트 카탈로그는 전체 방법을 먼저 발견한 뒤 최대 8개 방법의 상세 설정을 조회하며 응답은 64 KB 미만으로 제한한다. 에이전트 결과에는 승인된 집계 표만 제공하고 개별 홀드아웃·이상치 행은 제외한다.

## 재현 가능한 검증

- `backend/tests/analytics/test_additional_algorithms.py`: 모든 새 방법의 실제 fit과 사전 검증, SciPy 수치 비교, LP/MILP 해, FP-Growth/Eclat support, 날짜 순서 예측, SQL/frame 경로 일치, 15개 지도 모델의 예측 상태 일치 검사를 포함한다. SVC 확률은 libsvm 결합 수치 허용오차 내에서 비교하고 클래스 예측은 정확히 비교한다.
- 기존 분석·컬럼 추천·시뮬레이션·에이전트 근거·대시보드 계약 검사를 함께 실행한다. 클라이언트 테스트는 생성 카탈로그와 컬럼 역할/상한, 분류 payload, 평가 대상 목록을 검사한다.
- `tools/column_selection_review.py --additional-only --output /tmp/...`: 실제 임시 API와 Chromium으로 12개 메뉴의 97개 방법 순서, 새 분류 모델 설정/실행/시뮬레이션/대시보드 전송, 다중 정규성 결과 표, 불완전한 MILP 설정의 실행 전 차단을 확인한다. API 응답을 mock하지 않는다.
- 의존성 잠금 검사와 `pip check`, 프런트엔드 프로덕션 빌드, Python wheel의 45개 정의 포함 여부를 확인한다. 원시 테스트 캡처·로그·wheel은 `/tmp`에만 보관한다.

작은 합성 fixture의 기능·계산 검증이며 1억 행의 학습 성능 벤치마크나 실제 업무 데이터에서의 모델 정확도 검증을 의미하지 않는다. 큰 원천 데이터는 방법별 유효 관측 표본 또는 연속 시간 창으로 제한한다. 선형 최적화에서는 제약을 표본화하지 않는다.

인과 추론의 처치·도구·패널 설계, 순차 패턴의 개체·이벤트 순서, 미래 외생변수를 받는 SARIMAX, 혼합형 군집 등은 추가 입력·가정 설계가 필요한 후속 범위다. 명칭만 실행 목록에 넣지 않는다. 운영 배포와 실제 AI 서버 호출은 이 검증에 포함하지 않는다.

## 실행 결과

2026-11-09 검증 결과다. 중복 범위가 있으므로 검사 수를 합산하지 않는다.

| 범위 | 결과 |
| --- | --- |
| 신규 알고리즘·예측 상태·SQL/frame 계약 | 전체 144개 통과 후, 큰 값·행 상한·날짜 범위 경계 검사 4개 추가 통과 |
| 97개 방법의 데이터 엔진·결측 조합 | 788개 통과 |
| API·작업·분석 결과·대시보드 투영 | 123개 통과 |
| 프런트엔드 | 80개 통과, TypeScript/Vite 프로덕션 빌드 성공 |
| 실제 Chromium 확장 수직 흐름 | 4개 통과, 브라우저 오류 없음 |
| 배포 소스 아카이브 | 계약 4개 통과, 임시 캡처·로그 미포함 |
| 문서 | 148개 Markdown의 로컬 링크 누락 없음 |
| 패키징 | 의존성 잠금 검사·pip check 통과, wheel에 45개 알고리즘 정의 포함 확인 |

기존 Fisher 검사는 병렬 실행 중 한 차례 5초 효과 계산 한도에 도달했다. 계산 제한·통계 로직을 변경하지 않았으며 단독 재검사에서 19개 검사가 모두 통과했다. 원래 제공하던 한도 초과 상태를 유지한다.
