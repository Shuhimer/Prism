# C06-D03 — 중앙 API와 전체 집계 계획

Welch method=welch_anova, module=welch_anova.py의 validate_roles/run_sql/run_frame/preflight를 제안한다. Categorical registry는 그대로 두고 numeric-summary handler를 INDEPENDENT batch 분기 **뒤**에 연결하여 한 feature+group씩 처리한다. auto/exact 모두 전체 filtered data이며 C06에서는 불필요한 sample 모드를 거부하자. Source/eligible/descriptive/test N을 분리하고 부족 n·zero variance에서도 모든 group descriptive를 유지하며 test_status/p_status를 unavailable로 반환한다. Epsilon·집단 제외·고전ANOVA fallback은 없다. Scenario/model/tuning은 global shortcut 전에 거부한다.

Source group 수준은 nonmissing scalar labels에서 정하고, 측정값이 모두 missing인 group도 n0 descriptive로 보존하는 편이 조용한 제외를 막는다. 엔진의 per-group anchor-centered/scaled moments만 ≤20개 native fetch하고 Decimal80 summary arithmetic으로 F/df를 조합한다. raw Float64 측정과 summary 고정밀 연산은 별개다. Preflight는 role/count/variance-status만 확인하고 가용성 경고를 제공한다.

Bump는 typed time 또는 numeric period X, group entity, numeric Y/aggregation; rank_order high/low, competition ties 고정이다. 제안 cap은12 entities×최대400 표시 periods≤5000 cells이며 overflow 시 명시 filtering/coarser bucket 안내부터 제공한다. 숨은 latest window/top-k를 기본값으로 넣지 않는다. Rank는 모든 eligible entity/period에서 먼저 계산하며 missing periods는 gap, 원래 bucket+entity 선택만 공유한다. Numeric/time period의 실제 간격을 보존하고 rank brush는 금지한다. D04에 K2 reference와 extreme-offset moment 실측/반례를 확인한다.
