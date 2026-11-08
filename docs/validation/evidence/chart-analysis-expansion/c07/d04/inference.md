C07-D04 — 고전통계·추론·연구설계 실제 검토

네 실제 D03을 읽고 shared loader와 one-feature 네 API를 수용합니다. Analysis execution_mode의 exact→loader full, auto/latest를 대응시키고 random sample은 거절합니다. Chart series_scope/series_window_rows·acf_lags와 분석 window 필드는 같은 helper 의미를 사용해야 합니다. Scope/window/grid/timezone의 최종 필드명은 compute와 맞추며 별도의 보간·자동 period 추정은 없습니다.

실제 SciPy fftconvolve probe에서 N100000/period10000의 centered even filter+phase 집계는 .018824초, peak102520KiB/직전high-water증분4628KiB였습니다. 이는 그 작은 probe의 관측이며 SLA가 아닙니다. O(N×period) naive convolution 대신 FFT 또는 검증된 O(N) 경로를 지지합니다.

독립 even-period4 기준은 observed=[7,9,11,13,7,9,11,13], filter=[.125,.25,.25,.25,.125]에서 interior trend=[10,10,10,10], 양끝2개씩 null, seasonal phase=[−3,−1,1,3], interior residual0입니다. 단순 reconstruction만 검사하면 residual을 정의한 식을 반복하는 약한 테스트가 되므로 이 known-component 참조를 함께 사용해야 합니다.

Additive 모든 성분은 원래 단위지만 multiplicative seasonal/residual은 무차원입니다. Edge null을0으로 바꾸거나 단위가 다른 성분을 한 축에 무설명 중첩하면 안 됩니다. Constant positive multiplicative baseline도 유효합니다. ACF는 zero-padding FFT로 circular correlation을 피하고, constant series의 정의되지 않은 nonzero lags를0으로 꾸미지 않아야 합니다.
