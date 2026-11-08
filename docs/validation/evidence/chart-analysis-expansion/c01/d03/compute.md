# C01-D03 — 中央 통합 계약

ECDF + Pearson chi-square에 동의한다. Fisher/Yates, significance 설정은 현재 추가하지 않고 raw p-value와 가정 경고를 제공한다. 기존 alpha는 변경하지 않는다.

**소유권 제안:** visual은 `visualization/ecdf.py`와 모듈 단위 테스트, inference는 `analytics/categorical.py`와 통계 단위 테스트를 독점한다. 나는 charts.py/analysis.py/sql_analysis.py, visualization contracts/service dispatch, analytics catalog/feature_policy/preflight/scope/adaptive/feature_candidates를 통합한다. UX는 frontend, mining은 Agent/shared/cross-feature 테스트, root는 locale/docs를 담당한다. 공통 파일 수정은 담당자에게 요청해 충돌을 피한다.

**Chi-square hook:** SQL dispatcher는 feature 기본값을 임의 numeric 8열로 채우기 전에 categorical_pair를 판별하여 정확히 features=[a,b]만 요구한다. profile의 전체 열 존재 검증은 유지한다. 필터를 적용하고 population을 계산한 뒤, adaptive.prepare_sql 호출 **앞에서** categorical.run_sql(connection,source,request,profile)로 분기한다. 두 열 projection과 bounded GROUP BY만 엔진에서 실행하며 fetchdf/raw fallback을 타지 않는다. frame dispatcher도 adaptive와 numeric gate 앞에서 동일 validator/run_frame으로 분기한다. preflight도 공통 categorical validation/aggregate receipt를 호출한다. helper가 table/result payload를 만들고 중앙은 기존 outer provenance/basis/evaluation 저장 경로를 유지한다.

scope는 full/streamed, auto/exact 허용, explicit sample/latest 및 persist_model/tuning을 거부한다. adaptive guard에도 같은 거부 계약을 두되 전용 hook이 generic finite-row 샘플을 호출하지 않는다. 양 축별 2–20 observed categories, pairwise complete rows, 빈 cell을 포함한 ≤400 contingency cells와 기대빈도를 제공한다. 원본 label을 문자열로 변환해 집계하지 않는다.

**추천:** categorical_pair min=max=2를 catalog에 공개한다. feature_candidates는 numeric_required를 이 method에 한해 제외하고 persisted count/cardinality/coverage만 사용한다. numeric spread는 categorical 점수에 넣지 않는다. 2–20 cardinality를 우선하고 approximate cardinality는 잠정 추천임을 표시한다. 실제 pair completeness·축별 cardinality는 preflight가 결정한다.

**ECDF:** exact≤5,000 distinct, 초과 O(N) arithmetic histogram CDF; ≤12groups에 동일 edge를 사용한다. exact click은 finite min≤v≤value, approximate는 min≤v<upper(마지막≤max)이며 group predicate를 결합한다. brush는 실제 측정값 range만 사용한다. selection_roles는 y range와 실제 group in만 노출한다. 원본 numeric gate와 shared column ACL은 그대로 유지한다.
