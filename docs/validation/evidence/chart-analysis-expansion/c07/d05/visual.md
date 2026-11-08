C07-D05 · 탐색적 데이터 분석·시각적 추론

All-five D04 barrier 후 네 실제 응답을 읽고 ACF chart+classical seasonal decomposition에 최종 찬성합니다. Compute의 chart series_scope/window_rows/grid/time_zone/acf_lags와 analysis execution_mode→같은 loader scope·h.series_*·h.seasonal_period/model 필드 계약을 채택합니다. Auto는 cadence 식별과 bounded latest 전환을 명시하며 보간·주기 추정·random sampling을 하지 않습니다.

구현 지시 후 acf.py/run(source,result)와 전용 chart/backend 테스트를 맡겠습니다. Shared loader의 values/native_order/receipt만 사용하고 정규성 검증을 복제하지 않습니다. Stable centering/scaling·zero-padding FFT·biased normalization, lag0=1, requested/effective≤1000 및 N−1, white-noise marginal reference의 한계를 담습니다. Constant variance는 unavailable이며 seasonal constant baseline과 구분합니다. selections와 shared selection_roles는 lag0을 포함해 빈 값이고, 원자료 brush는 없습니다.

수용 gate는 direct-dot 전체 lags/lag clamp·FFT circular-padding 반례, ±max/large offset/subnormal/translation-scale, constant/unavailable, nativeHugeInt/ns/time/calendar/DST·window/grid loader연동, 실제API/양 엔진/nonselector permissions입니다. 100k kernel probe는35ms 수준의 관측일 뿐 source scan·검증·서비스 SLA가 아닙니다.

Seasonal의 actual even-period4 known-component 참조 [7,9,11,13]×2→trend10/phase[−3,−1,1,3]/interior residual0, edge null과 additive/multiplicative 단위·정규화·2cycles warning을 수용합니다. Reconstruction만으로 알고리즘을 인증하지 않고, bounded phase/AI omission receipt와 raw component 비노출도 유지합니다. C07 제품 코드 변경은 아직 없으며 다음 명시 trigger를 기다립니다.
