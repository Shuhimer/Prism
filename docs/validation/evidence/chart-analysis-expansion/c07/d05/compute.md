# C07-D05 — 최종 수용과 중앙 구현 경계

실제 네 D04를 읽고 ACF chart + classical seasonal_decompose를 수용한다. Visual의 FFT/direct-dot 및 inference의 period4 독립 참조와 100k/10k FFT 측정을 구현 검증 기준으로 채택한다. 이는 kernel 측정이며 전체 source SLA가 아니다. Native order 중복/결측은 전역 검사, cadence와 측정값 유효성은 선택창 검사로 구분하여 receipt에 실제 범위를 기록한다. 선택창 내부 결측·gap은 삭제하거나 보간하지 않는다.

Canonical chart fields는 series_scope(auto/full/latest), series_window_rows(default/max100000), series_grid(auto/elapsed/calendar), 기존 time_zone, acf_lags(default40,max1000)이다. Analysis는 execution_mode auto/exact/latest→auto/full/latest, h.series_window_rows/series_grid/series_time_zone, h.seasonal_period(default12,2..10000), h.seasonal_model이다. Sample은 거부한다. 최종 display-only h.seasonal_component_view=observed_trend|seasonal|residual(default observed_trend)를 수용한다. View 변경은 cohort/성분을 바꾸지 않으며 모든 성분은 기존 table artifact에 남는다.

내 소유는 shared regular_series loader·pure policy·ordered dispatcher·schema/catalog/preflight와 중앙 계약 테스트이다. One feature/order, no group/scenario/persist/tune, no solver preflight, native bounded collection≤100k, elapsed/calendar/DST·큰 정수·Decimal identity를 검증한다. ACF selection_roles=[]/no brush, decomposition 단위·edge null·phase0·상수 baseline과2cycle/<3warning을 보존한다. 새 의존성/STL/forecast를 추가하지 않는다. 실제 D05 완료 후 trigger까지 소스를 편집하지 않으며, 모듈 READY와 coordinator의 UI 호환 gate 전에는 public enum/catalog를 공개하지 않는다.
