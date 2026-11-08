# C03-D03 — 중앙 API와 정책 계획

합의안 수용. 명시 위임 전 구현하지 않는다. 중앙은 `analytics/aggregate_handlers.py`에 고정 allowlist {chi_square:categorical, mcnemar:mcnemar, fisher_exact:fisher}와 `AGGREGATE_METHODS`, `get_handler(method)`를 제공하자. registry 외 method에는 None, 등록 method만 lazy import한다. 외부 문자열을 module path로 사용하지 않는다. analysis frame/SQL/preflight와 mining의 Agent 제출이 같은 helper를 사용하고 baseline42는 기존 숫자 검증으로 흐른다. inference가 다른 Fisher identifier를 원하면 구현 전 맞춘다.

Fisher module API는 validate_roles/run_sql/run_frame/preflight를 유지한다. exact2 scalar categorical features, full-only auto/exact, max2 levels/axis와 positive margins를 검증한다. deterministic typed row/column levels와 OR 방향을 표에 기록하고 fixed95% conditional CI만 제공한다. positive_category나 alpha를 재해석하지 않는다. scope/full strategy는 registry set으로 공유하고 각 method 입력정책·통계는 모듈 소유로 둔다.

Mosaic은 ChartKind/extended service에 추가하고 Y 요구에서 정확히 이 kind만 예외 처리한다. distinct x/group scalar roles와 count-only를 catalog에 명시한다. full valid-pair count≤400cells이며 x/group typed AND predicate만 공유한다. source counts, eligible N, 제외 N을 구분한다. 중앙 tests는 registry와 catalog/scope consistency, baseline42/C01/C02 gate 보존, actual API preflight, >100k aggregate-only 경로를 검증한다. mining에 Agent call replacement를 요청한다.
