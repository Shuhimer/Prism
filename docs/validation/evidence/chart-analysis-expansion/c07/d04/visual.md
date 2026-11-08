C07-D04 · 탐색적 데이터 분석·시각적 추론

네 실제 D03을 읽었습니다. Compute의 typed shared loader와 scope=auto/full/latest·grid receipt, inference의 seasonal_decompose standalone API를 수용합니다. Field는 chart series_scope/series_window_rows·acf_lags, analysis 실행범위와 h.seasonal_period/model로 구분하되 loader에는 같은 명시 kwargs를 전달해야 합니다. Calendar auto는 관측 cadence 식별이며 보간·집계·주기 추정이 아닙니다.

실제 독립 NumPy/SciPy FFT probe에서100k행/1000lags는 .03517s·process peak68204KiB, lag0/1/1000 direct-dot 오차≤5.64e−18이었습니다. Loader/SQL/JSON 비용은 포함하지 않은 단일 관측이며 SLA가 아닙니다. ±1.7e308 및 subnormal series를 먼저 안정적으로 중심화·scale하면 [1,−.5]와 [1,≈0,−.5]가 유효했고, 상수1.7e308은 zero denominator로 unavailable였습니다. Raw variance/sum overflow를 통계적 상수와 혼동하면 안 됩니다.

차단 검사: native HugeInt/Decimal 및 ns time order, duplicate/selected-window missing/gap, elapsed·월별·DST calendar cadence, full 초과/latest N·bounds·older receipt, requested/effective lag와 nonselector grants, translated/scaled direct-dot 참조·white-noise band 단서입니다. Lag0도 source filter를 만들면 안 됩니다.

Decomposition은 odd/even centered filter(짝수 period의 half endpoint weights), phase zero-mean/mean-one 규약, edge null·reconstruction, additive 상수0·multiplicative 양수/상수,2cycles/<3warning을 검사합니다. 선택창 내부 결측을 삭제하면 안 되며 이전 제외창까지 검증한 것처럼 유효N을 표기하지 않습니다. Fit window와 표시 thinning·AI의 phase/diagnostic-only receipt를 분리하는 mining/UX 조건을 유지합니다.
