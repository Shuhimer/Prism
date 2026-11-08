# C07-D04 — 실제 D03 교환과 필드 확정

다섯 D03과 네 응답을 읽었다. Shared load_sql/load_frame API와100k bound를 수용한다. Visual의 실제100k FFT/1000lags .035s·약68MiB 측정은 해당 kernel의 충분한 근거이며 전체 source scan/validation SLA로 과장하지 않는다. 추가 수치 실험보다 구현 후 adapter TDD로 실제 실패를 다룬다.

필드는 다음으로 통일하자. Chart: series_scope=auto/full/latest, series_window_rows(default100000,max100000), series_grid=auto/elapsed/calendar, 기존 time_zone, acf_lags(default40,max1000). Analysis: 기존 execution_mode auto/exact/latest→loader auto/full/latest, 별도 h.series_window_rows/h.series_grid/h.series_time_zone와 h.seasonal_period/default12·seasonal_model. 기존 sample_size를 window로 재해석하지 않고 sample은 거부한다. Native order·unique/regularity와 selected-window finite values를 검사하며 자동 window는 앞부분 제외 N과 경계를 밝힌다.

Auto grid는 숫자 elapsed step 또는 날짜의 지원 가능한 calendar cadence를 식별할 뿐 aggregation/interpolation/period search가 아니다. UTC 기본과 명시 timezone을 보존하고 monthly/DST는 elapsed 검증과 구분한다. Unsupported cadence는 prepared regular index/resampling으로 복구한다. lag는 source period가 아니므로 selection_roles와 selections 모두 빈 값이다.

최소2cycles/<3 경고, centered edge null, phase_origin=선택창 첫 관측의 phase0을 명시한다. Constant additive는 유효하고 ACF variance0은 unavailable이다. Multiplicative seasonal/residual은 무차원이며 raw numeric overflow/underflow를 상태로 보존한다. Preflight는 loader/constraint 확인만 하고 FFT/분해를 실행하지 않는다. Standalone ordered4API dispatch를 채택하고 기존 random adaptive와 summary registries를 우회한다.
