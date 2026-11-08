# C01-D01 — 실행 아키텍처·정확성·데이터 규모·QA

현재 소스 읽기만 수행했다. 34 차트와 42 분석의 선언·라우팅·범위 정책을 확인했다. 다음 네 후보는 다른 관점과의 실제 D02–D05 토론 전 제안이다.

## 차트 우선 후보

1. **ECDF chart**: 값별 count와 누적합을 서버에서 계산하여 전체 모집단을 표현한다. 기존 분석 ECDF는 bounded analysis 입력이라는 차이가 있다. C01 구현 경계는 distinct≤5,000 exact 곡선, 초과는 명시 422로 제안한다. 자동 histogram approximation을 exact ECDF로 표시하지 않는다. 1억 행 전체를 Python으로 가져오지 않고 값별 집계를 수행한다. 누적 확률의 끝점 1, ties, null/NaN/Inf 제외 수, 선택 predicate의 범위 의미를 검증한다. 반대: 높은 cardinality에서 제한이 크다. 대안은 이후 approximate=true와 명확한 binned CDF 계약을 별도 추가하는 것이다.
2. **Lollipop**: 기존 category aggregate 계약과 200개 출력 bound를 재사용한다. x/value sorting, typed null predicate, full server aggregation을 보존한다. 양 엔진 진입점에서 동일 config가 같은 의미를 가져야 한다. 반대: bar의 렌더 변형에 가까워 분석적 신규성이 약하다. 낮은 비용 후보로 유지한다. Candlestick 대안은 OHLC 네 역할, 동일 timestamp tie, bucket open/close 순서 계약이 필요해 C01 범위가 더 크다.

## 분석 우선 후보

1. **Chi-square independence**: categorical 두 열의 contingency count만 서버에서 수집한다. 최대 20×20=400 cell, full-population exact aggregation으로 1억 행 입력에도 Python 자료량을 제한한다. scipy chi2_contingency의 correction 정책, expected count<5 경고, Cramér V를 명시한다. 반대: 현재 공통 features numeric gate를 무조건 완화하면 회귀·검정 입력 정책이 흔들린다. method-specific categorical feature policy로 정확히 두 열만 예외 처리하고, categorical pair의 full aggregate 경로를 별도로 제공한다. 빈 cell, 1범주, 결측, 희소 기대빈도, 문자열/수치 코드 일관성을 검증한다.
2. **Welch ANOVA**: anova의 full aggregate 경로를 재사용하여 group n/mean/var_samp만 수집한다. 2–20그룹, 그룹별 최소 2개, 0분산·nonfinite 사전 차단, Welch-Satterthwaite 자유도와 p를 반환한다. 반대: 기존 ANOVA와 중복으로 보일 수 있다. 이분산을 허용한다는 가정 차이를 UI와 문서에 명시한다. Brown–Forsythe는 기존 levene와 중복 가능성이 있어 우선순위가 낮다. 독립 scipy/reference fixture와 심한 이분산·불균형 그룹·큰 offset/작은 scale를 검증한다.

## 구현 경계와 현재 계약

- `backend/app/charts.py`: ChartKind, ChartConfig.
- `backend/app/features/visualization/contracts.py`: validate/catalog/selection_roles. `service.py`: extended chart dispatch. `aggregates.py`: bounded server aggregate.
- `backend/app/polars_charts.py`와 `sql_charts.py`: extended chart는 공통 visualization service의 DuckDB로 위임한다. **양 진입점의 등가 계약**을 검증하며 native Polars 구현이라고 주장하지 않는다.
- `backend/app/analysis.py`와 `sql_analysis.py`: frame/SQL dispatcher와 현재 numeric feature gate.
- `backend/app/features/analytics/catalog.py`, `scope.py`, `adaptive.py`, `preflight.py`, `feature_policy.py`: method taxonomy, STREAMED/full 정책, SQL/frame selection, 입력 검증을 함께 맞춰야 한다. dispatch 한쪽만 추가하지 않는다.

## 예산과 통합 검증

전체 데이터 scan은 엔진에서 수행하고 결과는 chi-square≤400 cells, Welch≤20 groups, ECDF≤5,000 distinct values, lollipop≤200 rows로 제한한다. timing/RSS/spill benchmark는 실제 수치를 기록한다. 100M-row pandas fixture는 만들지 않는다. large-input 구조 검증은 raw fetch 금지와 bounded aggregate 결과를 확인한다.

공통 QA는 양 chart 진입점 같은 config, null과 literal '(결측)' 충돌, NaN/Inf, 필터 후 population count, snapshot/version provenance, 시간축을 지원할 경우 timezone·DST·half-open predicate를 포함한다. Dashboard/shared ACL은 selection_roles에서 허용한 원본열 predicate만 노출하고 aggregate 값으로 필터권한을 만들지 않는다. Agent catalog의 required roles/limits와 preflight·실행이 일치해야 한다. 분석 저장물은 dashboard 필터에 자동 재적합되지 않는 fixed snapshot 의미를 보존한다.
