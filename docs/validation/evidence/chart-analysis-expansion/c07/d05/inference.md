C07-D05 — 고전통계·추론·연구설계 최종 찬성

네 실제 D04를 읽고 ACF chart + classical seasonal_decompose를 승인합니다. 추가 statsmodels/STL 의존성 없이 shared regular_series adapter와 standalone seasonal_decomposition.py 네 API를 사용합니다. 초기 one-feature/one-order이며 random adaptive·기존 summary registries를 우회합니다.

최종 analysis fields는 h.series_window_rows(default/max100000), h.series_grid=auto|elapsed|calendar, h.series_time_zone=UTC, 기존 execution_mode auto/exact/latest→loader auto/full/latest입니다. sample_size를 재해석하지 않습니다. h.seasonal_period(default12,2–10000)는 observations/cycle, seasonal_model=additive|multiplicative이며 최소2cycles·<3경고·양수 multiplicative·constant baseline·centered edge null을 보존합니다.

Display-only h.seasonal_component_view=observed_trend|seasonal|residual, 기본observed_trend를 수용합니다. Plot은 한 단위맥락만 담고 모든 성분은 명시 component table에서 볼 수 있습니다. Multiplicative season/residual은 무차원, trend/observed는 원단위이며 additive는 원단위입니다. View 변경은 decomposition/cohort를 바꾸지 않습니다.

ACF chart는 series_scope/window_rows/grid·기존time_zone·acf_lags40(cap1000,실제N−1 clamp), zero-padded biased FFT·lag0=1·상수 unavailable·qualified marginal white-noise band·no selectors입니다. Window/source/display provenance와 native cadence를 보존합니다.

담당 seasonal module/tests에서 known even/odd filter·phase/reconstruction·edge null·월별/DST·short/constant/positive·scope와수치상태를 검증하겠습니다. AI는 bounded phase/diagnostic aggregates와 omitted-phase receipt만, public explicit artifact는 선택한 table/plot만 제공합니다. 구현 trigger를 기다립니다.
