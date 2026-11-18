# 분석과 에이전트의 구현 계약

[개발 가이드](README.md)

## 분석 확장 계약

현행 기능과 제한은 [분석 가이드](../product/analytics.md)에 기록한다. `features/analytics`는 schema, supervised(학습/CV), forecast, association, survival, simulation(JSON 예측기), scenarios(저장 결과), service(분기)로 역할을 분리한다. 기존 analysis 작업 종류와 저장 실행·대시보드 경로를 재사용하며 새 큐 종류나 DB 마이그레이션은 없다.

`POST /api/analysis-runs/{id}/simulate`는 기존 실행 읽기 권한 검사를 거쳐 저장된 모델에 입력을 적용한다. 본문은 `values`(설명변수 이름→유한 수치), 선택적 `vary`, `lower`, `upper`, `points`(2~51)이다. 시나리오 저장은 기존 데이터셋 analysis API에 `scenario_run_id`, `scenario`, `persist_model:false`를 전송한다. 원본 실행의 데이터셋과 일치해야 하며 필터를 함께 적용하지 않는다. 공유 보드 projection에는 모델 상태를 포함하지 않는다.

예측 상태는 JSON이며 최대 8 MB다. scikit-learn과의 예측·확률 동등성 테스트를 유지한다. 내부 트리 구조를 변환하는 Histogram Gradient Boosting은 라이브러리 업그레이드 시 반드시 이 검사를 수행한다. 프로세스가 임의 pickle을 읽지 않는다. 별도 모델 라이브러리의 신규 데이터셋 추론 지원은 이 실행 결과 기반 시뮬레이션과 다른 계약이다.

검증: `PYTHONPATH=backend pytest backend/tests/analytics -q`. 실제 화면 검사는 프런트엔드 빌드 후 `python tools/analytics_acceptance.py`로 수행한다(Playwright·Chromium 필요). 임시 로컬 API/저장소와 합성 400행만 사용하고 문서의 분석 화면을 `.tools/acceptance/analytics/`에 저장한다. 가이드 갱신은 `--output docs/images/analytics`를 명시한다.

두 변수 시뮬레이션은 `scenario.surface` 객체를 추가로 받는다: `x`, `y`, `x_lower`, `x_upper`, `y_lower`, `y_upper`, `points`(축별 2~21), 분류의 `class_label`, `display`(heatmap/surface), `rotation`(0~360), `elevation`(15~75). 모든 범위는 유한하고 증가해야 하며 두 축은 다른 저장 설명변수여야 한다. `response_surface.py`가 최대 442개 예측을 계산하고 `plot.surface`와 결과 표에 저장한다. 모델 상태는 공유 응답에서 제외하고 격자 표시 데이터만 공개한다. 프런트엔드 `ResponseSurface.tsx`는 분석·시뮬레이션·일반/공유 보드에서 같은 SVG 렌더러를 사용한다.

## 메뉴·AI 분석 카탈로그

`backend/app/features/analytics/methodology.py`는 실행 가능한 각 방법을 한 주분류에 배치하고, 분야 안의 기본 표시 순서와 원문 기반 14개 중첩 방법론 facet을 정의한다. 생존 분석은 원문 taxonomy 밖의 확장이고, 인과·최적화·딥러닝/비정형·생성형 AI facet은 이 분석 방법 catalog에 실행 ID를 등록하지 않는다. 생성형 AI 기능은 분석 추정 알고리즘 등록과 별개인 앱 agent가 담당한다. 이 레지스트리를 수정한 뒤 `python scripts/update_analysis_catalog.py`로 `frontend/src/features/workbench/popularOrder.ts`와 `frontend/src/features/analytics/analysisCatalog.generated.json`을 갱신하고, `python scripts/update_analysis_catalog.py --check`로 생성 파일 동기화를 확인한다. 프런트엔드 UI와 `GET /api/analysis-runs/catalog`, agent의 `analysis_catalog`는 동일한 주분류·방법 순서 및 교차 방법론 메타데이터를 사용한다. 교차 facet은 API/agent용 메타데이터이며 UI 검색 필터가 아니다. `supported_features`는 개수·분야·상세 도구 포인터의 작은 개요를 반환해 카탈로그 중복으로 도구 응답 한도를 넘지 않게 한다. 프런트엔드 `features/navigation`은 로딩·실패/재시도·선택 상태를 담당하고 기존 statistics/mining page ID는 호환성을 위해 유지한다. 프로필의 기존 mining 시작 화면은 군집 분야로 연결한다.

`ScreenContext.analysis_category`와 `navigation_path`는 현재 위치를 전달하는 비신뢰 입력이며 권한 근거가 아니다. 데이터셋·컬럼·필터 검증은 기존 도구에서 계속 수행한다. 대시보드 필터를 다른 페이지의 agent 요청에 암묵적으로 승계하지 않는다. `AgentAnalysis`의 상세 열기는 실제 job ID·데이터셋·방법으로 이력 화면을 복원한다.

전체 시스템의 책임과 잔여 개선은 [서비스 아키텍처](../architecture/service.md)를 따른다. `contracts/test_architecture.py`는 runtime→tests/HTTP 진입점, 테스트 파일 간 import, 확장 시각화→구형 aggregator 역참조를 검사한다.

## ruptures 분석 모듈

`features/analytics/change_points.py`는 `ChangePointSettings`, 사전 검증·행 한도와 실제 구간 분할을 담당합니다. `AnalysisConfig.change_points`가 API·Agent 도구 스키마의 단일 원본이며, `catalog`, `scope`, `feature_policy`, `feature_candidates`와 연결됩니다. 프런트엔드 `ChangePointOptions`는 알고리즘에 맞는 설정을 표시하고 공통 순서 편집기·결과·대시보드 위젯을 재사용합니다. 경계 표와 구간 요약은 역할을 구분하며 Agent에는 구간 집계만 전달합니다. [사용·처리 한도](../product/change-points.md), [모듈·브라우저 재현 검사](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/change-points.md)를 참고하세요.

추가 진단은 기존 `result.plot`을 기본값으로 유지하고 `result.diagnostics`의 고정 키로 보관한다. 대시보드는 `diagnosticKey`, Python 도구는 `diagnostic_key`로 선택하며 승인된 완료 실행·실제 자식·방법·진단 상태·선택 표를 검증한다. UI 선택은 재적합하지 않고 공유 응답은 선택한 결과와 최소 근거만 반환한다. 진단 보기만을 위한 중복 알고리즘 ID를 만들지 않는다.

`features/analytics`의 mean_inference·hotelling·partial_autocorrelation·classifier_diagnostics·residual_diagnostics는 과학 커널이고, sql_mean_summary·streamed_residual_diagnostics는 원천 행을 수집하지 않는 SQL 어댑터다. `features/datasets/profile_numeric.py`는 예외적인 숫자 통계의 안정적 복구를 공통화하며 정상 프로파일의 기존 경로는 유지한다. 원인 없는 옛 통계 NULL은 `statistics.ensure`에서 한 번 보강하고, 명시된 overflow/underflow는 재시도하지 않는다. PostgreSQL 연결은 같은 실행 소유자의 중첩 범위에서 savepoint를 사용하고 다른 스레드·자식 task·만료 lease는 공유하지 않는다.

사용법·실제 입력·범위는 [진단 가이드](../product/diagnostics.md), 토론·역할·시험은 [추가5라운드](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-followup.md)를 참고한다. 신규 런타임 패키지나 서비스·DB 스키마 마이그레이션은 추가하지 않았다.

## 차트·분석의 수치·저장 계약

현재 [재검토 가이드](../product/chart-analysis-reassessment.md)와 [라운드별 증거](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-reassessment.md)는 차트 선택, 실행, Agent, 저장·공유를 함께 검증한다. 기능 수를 늘리기 위해 진단을 별도 분석 ID로 만들지 않는다.

- `visualization/forest.py`, `distributions.py`, `numeric_aggregates.py`: 원본 행별 입력 구간, 단위·집단을 유지하는 분포, 정확한 집계·생략·수치 상태. 실제 원본 필터와 표시 좌표를 분리한다.
- `analytics/stable_coordinates.py`, `sql_preprocessing.py`: 큰 원점·작은 단위를 먼저 정규화한 뒤 평균·분산을 계산한다. 학습·CV 내부에서만 적합하고 저장 상태로 같은 변환을 적용한다. K-means 사전 검증도 처리 좌표의 고유 벡터 수를 확인한다.
- `analytics/streamed_ols.py`, `classical_anova.py`, `welch_contrasts.py`: bounded sufficient statistics를 공유한다. 프레임 OLS의 기존 무작위 평가 분할·학습 중앙값과 SQL OLS의 해시 분할·학습 평균 기준값은 각각 유지한다. 삭제된 미사용 `linear_state` 생산자 대신 같은 OLS 계산 경로를 재사용한다.
- `analytics/portable_linear.py`, `finite_affine.py`: 검증된 정규화 모델과 유한 결과를 유지하는 아핀 계산을 제공한다. 표현할 수 없는 예측은 원본 행을 보존한 채 명시적 상태·NULL로 기록한다.
- 새 저장 모델의 좌표 전처리는 아티팩트 **v2**이며 기존 v1을 계속 읽는다. 새 시나리오는 `preconditioned_v2` 봉투에서 버전·실제 모델 종류·변환을 검증한다. 구버전 소비자는 새 의미를 조용히 무시하지 않고 지원 불가로 종료한다. JSON/HMAC·워크스페이스 권한·선택 결과만 공유하는 경계는 유지한다.

전체 suite와 부분 suite는 중복 집계하지 않는다. 새 전처리 상태를 검사할 때 원래 단위의 평균을 복원하고 학습 분할의 경계·행 수를 독립적으로 확인한다. 같은 helper를 호출하는 테스트만으로 학습 누수나 수치 정확성을 주장하지 않는다.

## Agent 실행 API 타입 계약

새 실행 API의 응답은 `backend/app/features/agent_support/run_contracts.py`에서 검증한다. 변경 후 저장소 루트에서 `python tools/generate_agent_contract.py`로 프런트엔드 타입을 생성한다. CI는 `python tools/generate_agent_contract.py --check`로 생성물이 최신인지 검사한다. 기존 대화 payload의 상세 타입은 별도 계약을 유지한다.
