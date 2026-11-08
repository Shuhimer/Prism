# C02-D05 — 최종 표결

**찬성.** dumbbell + exact McNemar를 C02로 선택한다. 다섯 실제 round 후의 합의이며 명시 구현 위임 전까지 소스를 수정하지 않는다.

중앙 backend 소유권을 유지한다: ChartKind/visual contracts/service dispatch, AnalysisConfig positive_category string field와 method Literal, SQL/frame/preflight early hooks, scope/adaptive/feature_policy/catalog/parameters, feature candidate guards, 중앙 회귀 테스트. visual은 dumbbell.run(source,result), inference는 mcnemar.validate_roles/run_sql/run_frame/preflight 모듈을 소유한다. inference API는 확인 완료다. positive_category는 canonical JSON[kind,value] opaque token이며 preflight는 category_levels[token,label,type]를 반환한다. unset positive일 때도 discovery와 valid_rows를 보존한다.

수용 gate: dumbbell은 distinct numeric endpoints와 mean-only, 동일 complete pairs의 별도 normalized means, 모든 category 200 cap(NULL/zero-valid 포함), zero-valid 제외 metadata, X-only selectors, Δ overflow null/status다. McNemar는 ordered before/after, union exact2 typed states, 같은 코딩의 명시 positive membership, full-only four-cell aggregation이다. fixture a4,b1,c9,d6에서 N20, Δ−0.4, exact p=0.021484375를 확인한다. 필터 후 실제 membership을 재검증하며 token을 SQL로 해석하지 않는다.

baseline42 numeric gates는 고정 집합으로 보호하고 C01 categorical/ECDF 계약은 별도 회귀 검증한다. 향후 사이클의 GMM·시간 분석 등 다른 설계도 같은 aggregate-only 원칙을 기계적으로 강요하지 않고 각 알고리즘의 bounded/streaming 예산을 별도로 판단한다.
