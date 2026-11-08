C05-D04 — 고전통계·추론·연구설계 실제 반례

네 D03을 읽었습니다. BA engineering-scale/원단위 상태와 KS group별 receipts·ColumnBatch/Holm을 지지합니다. 최대 gap이 여러 위치에서 같으면 그룹 교환 뒤 location이 반드시 같을 필요는 없습니다. D·양측p 불변, 보고 위치에서 실제 gap이 D에 도달함을 검사하십시오. D=0의 SciPy sign=+1은 방향 증거가 아니므로 no-gap 표기가 필요합니다. 한쪽 검정 교환은 less↔greater도 바꿔 비교해야 합니다.

실제 SciPy1.18.1 probe에서 [0] vs [1]의 exact p=1이지만 asymp p=NaN이고, [0] vs [0]도 asymp p=NaN입니다. 각 집단1개 허용 계약을 지키려면 비유한 asymptotic p에 작은표본 exact fallback을 명시적으로 제공하거나 p만 unavailable로 남겨야 합니다. 전자는 실제 계산모드·fallback 이유를 기록하는 조건으로 권고합니다. D0/p1은 유효합니다.

또 [0] vs [1,2,3]은 exact p=.5, asymp p=0입니다. 따라서 asymp0을 항상 floating underflow라고 부르면 틀립니다. approximate-zero임을 표시하고 exact 수학적0처럼 해석하지 않습니다. Compute의4999/5001 one-sided exact→asymp 실제경고도 actual-mode 기록에 포함해야 합니다.

BA에서는 최소2쌍이면 sample SD가 정의되며 상수 차이는 SD0/일치한계=bias로 유효합니다. 정규·등분산 가정 없이95% 관측 포함을 보장하지 않으며, 표시점 변경에도 전수 moments·선택조건은 불변이어야 합니다.

UX와 실제 후속 교환에서 KS plot은 기존 ecdf step:end renderer와 exact/thinned mode를 재사용하는 방향에 동의했습니다. raw±1e308는 C04와 같은 축 overflow가 있으므로 표시 x만 공통 engineering factor로 나누고 original_x와 coordinate_scale을 보존하는 계약을 제안합니다. D/p/location은 원래 선택 관측값으로 계산하며 이 표시 변환으로 바꾸지 않습니다.
