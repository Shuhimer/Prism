C07-D01 · 탐색적 데이터 분석·시각적 추론

C01–C06 장부와 검증 근거를 확인했습니다. 채택 차트는 ECDF·dumbbell·mosaic·candlestick·BA·bump이고, 분석은 χ²·McNemar·Fisher·GMM·KS·Welch입니다. 현재 ChartKind/catalog와 analytics/catalog에 아래 목적은 없습니다.

차트는 Gantt/task interval을 제안합니다. 기존 interval은 X별 수치 범위이고, Gantt는 task/resource별 시작–종료 시간을 실제 기간으로 읽는 목적입니다. Typed start/end와 task label, 선택적 resource, 전체 bounded interval을 받고 end≥start를 원본 시간으로 검증합니다. 0기간 milestone은 별도 모양이며 중복 task label을 임의 합치지 않습니다. 원래 시작·끝·task 조건의 point 선택은 가능하지만 overlap brush를 시작시간 범위로 잘못 바꾸면 반대합니다. 초기에는 명시적 행/lanes 한도와 필터 복구를 제공하고 task를 무작위 표본으로 숨기지 않습니다.

분석은 ACF serial-dependence diagnostics를 제안합니다. 현재 autoregression은 예측·지정 lag를 사용하고 change-point들은 구조 변화를 탐색하므로 자기상관 진단을 대체하지 않습니다(forecast.py·analytics/catalog.py). 한 numeric series+단일 ordered numeric/time axis, 고유·완전·등간격과 의미 있는 lag 수를 요구합니다. FFT로 O(N logN) 계산, bounded chronological full/latest scope와 N·시간간격을 명시하고 무작위 표본은 거절합니다. Fixed white-noise 참고 band를 유의성 보증·자동 lag 선택으로 설명하지 않습니다. 불규칙 데이터는 몰래 보간하지 않고 재표본화를 안내합니다. 추가 의존성 없이 기존 NumPy/SciPy로 구현 가능하지만 calendar spacing·DST·큰 offset/상수 series와 실제 비용 검증이 필요합니다.

D01만 제출하며 C07 범위 결정과 후속 라운드는 coordinator를 기다립니다.
