# C07-D03 — 공유 ordered cohort API

중앙 regular_series.py에 load_sql(connection,source,profile,*,order,measure,scope,window_rows,max_rows=100000,grid='auto',time_zone='UTC')와 load_frame(frame,동일kwargs)를 제안한다. 반환은 values(Float64 array), native_order, receipt의 작은 typed object다. scope=auto/full/latest이며 auto는 한도 이내 full, 초과 latest contiguous window를 명시한다. 중복·결측 order와 selected-window missing/nonfinite measure를 거부하고 행을 삭제하지 않는다. Native bounded fetch는 UHUGEINT/Decimal 순서를 보존한다. Receipt는 source/selected/older N, start/end 원래 label, applied grid/step/timezone와 precision policy를 담는다.

두 기능은 이 adapter를 직접 사용한다. Seasonal_decompose는 one-feature ordered policy와 single order_column, standalone validate_roles/run_sql/run_frame/preflight 4APIs로 연결하고 generic random adaptive를 우회한다. 기존 numeric-summary/categorical registry에 넣지 않는다. h.seasonal_period≥2, seasonal_model additive/multiplicative, 최소2cycles와 <3 경고, no sample/model/scenario/tuning이다. Preflight는 grid/window/positivity만 검사하고 분해하지 않는다.

ACF chart는 x=order/y=measure, acf_lags default40/cap1000(실제≤N−1), series_scope/series_window_rows를 명시하고 lag selector/brush는 없다. Biased FFT ACF와 white-noise marginal reference만 제공한다. Grid auto/elapsed/calendar와 timezone 필드 위치는 네 D03 교환에서 확정하자. Auto-grid는 cadence 식별일 뿐 보간·집계·주기추정이 아니다. 새 runtime dependency는 없다. Public enum/catalog/hooks는 module-ready 및 coordinator UI gate 뒤에만 공개한다.
