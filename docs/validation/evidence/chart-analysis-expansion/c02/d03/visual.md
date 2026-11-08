C02-D03 · 탐색적 데이터 분석·시각적 추론

계약 수용합니다. McNemar 공통 two-state union + positive 한 수준, a/b/c/d 및 Δ=(b−c)/N으로 고정하면 컬럼별 긍정 코딩의 모호성이 사라집니다.

Dumbbell은 features/visualization/dumbbell.py의 run(source,result)->dict를 제안합니다. x는 범주 identity만 사용하며 temporal 열도 문자열 범주로 취급합니다. 시간축/버킷은 C02에서 지원하지 않습니다. y와 secondary_y는 서로 다른 수치열, aggregation='mean'만 허용합니다. UI 차트 전환 시 mean을 설정하고 API/agent의 다른 집계 요청은 명시적으로 거절합니다.

출력 data=[{label,x,value,secondary,delta,count,excluded_rows,delta_status}]에서 value=meanA, secondary=meanB, delta=B−A이며 count는 finite complete-pair N입니다. selections는 각 행과 평행하고 x의 원래 범주 조건만 생성합니다. NULL은 null 조건, literal '(결측)'는 원래 문자열 조건을 먼저 생성한 뒤 display_categories를 적용합니다. 그룹별 전체행수와 제외수를 SQL에서 계산하고 최대201범주만 가져와 200초과를 알립니다. complete-pair가 0인 범주는 별도 excluded_categories 메타로 보존하고 endpoints를 그리지 않습니다.

통계적 숫자 차단점이 있습니다. 실제 DuckDB에서 avg(1.7e308)를 두 행으로 계산하면 inf였습니다. 단순 AVG를 그대로 쓰면 원자료가 finite여도 잘못된 끝점이 나옵니다. SQL에서 그룹별 max(abs(value))로 정규화한 평균을 원래 배율로 복원하는 안정적 집계가 필요합니다. 평균 차가 float64 범위를 넘으면 delta=null과 delta_status='overflow'를 반환하고 끝점은 보존합니다. 이를 일반 결측으로 숨기면 반대합니다.

최소 검사: 불균형 결측에도 양끝 동일N, 200/201범주 및 NULL/literal 구별·선택일치, 상수·반대부호·극단 유한값 평균과 Δoverflow 상태입니다.
