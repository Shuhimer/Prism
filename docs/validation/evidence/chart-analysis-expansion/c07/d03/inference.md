C07-D03 — 고전통계·추론·연구설계 계약

method=seasonal_decompose, module=seasonal_decomposition.py, 초기 one-feature+단일 order 역할을 제안합니다. validate_roles(request,columns), run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight(...) 네 API가 shared regular-series loader를 사용하며 random adaptive sampling을 우회합니다. no group/persist/scenario/tuning입니다.

Shared loader는 native order·Float64 values·source/window/cadence receipt를 반환합니다. full/auto-latest/explicit-latest와 최대100k 연속 관측을 구분하고 numeric constant-step·calendar frequency를 검증합니다. 중복·선택창의 결측·비유한 값을 제거/보간하지 않습니다. Scope/window field의 최종 명칭은 compute와 D04에 맞춥니다.

h.seasonal_period 기본12, observations/cycle이며 ge2; 상한10k는 비용 측정 후 확정할 제안입니다. h.seasonal_model=additive|multiplicative, 기본additive입니다. 최소2cycles,3cycles 미만 경고, multiplicative 양수 조건, constant additive의0season/residual을 허용합니다.

seasonal_test/분해 receipt에는 period/model/cadence/phase_origin/window bounds/N·component support·edge-null count·reconstruction error·numeric status를 제공합니다. Trend/residual 양끝 null을 보존하고 전수 선택창 fit와 bounded display를 구분합니다. Component table/plot과 phase 집계만 제공하며 p값·STL·forecast 의미를 붙이지 않습니다. Raw 시점별 관측은 Agent summary에 넣지 않습니다.

ACF chart max_lags40/상한1000, lag0=1·biased FFT와 constant unavailable, lag는 observed interval 단위로 cadence와 함께 표시합니다. Lag bar의 원본행 필터는 없습니다.
