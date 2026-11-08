C02-D01 · 탐색적 데이터 분석·시각적 추론

차트는 dumbbell을 우선 제안합니다. 현재 grouped/interval/bullet은 있으나 두 측정의 연결된 차이를 범주별로 읽는 전용 출력은 없습니다(charts.py ChartKind; visualization/contracts.py). x=범주, y/secondary_y=서로 다른 수치 두 열, 공통 complete-pair 행만 집계해 두 끝점과 Δ=second−first, n을 반환하면 비교 분모가 명확합니다. category sort와 최대200집단을 명시하고 누락 집단을 조용히 잘라내지 않습니다. count 집계는 두 끝점이 항상 같아 목적이 없으므로 제외합니다. tooltip/접근성 표에 두 열 이름·값·차이·n, 클릭은 해당 범주 원본조건을 제공합니다. 대안 Bland–Altman은 개인별 일치도라는 별도 목적이므로 이후 순서가 적합합니다.

분석은 Fisher exact 2×2를 우선합니다. C01 chi_square의 희소 셀 경고를 받은 사용자가 같은 범주 역할로 유효한 대안을 실행할 수 있습니다(analytics/catalog.py에 미존재; C01 categorical.py 전행 교차빈도 재사용 가능). features 정확히2개, 각 관측수준 정확히2개, auto/exact 전행, sample/latest 거절, alternative는 첫 릴리스 two-sided 고정. 관측표·행/열순서·표본 odds ratio·정확 p·제외 n을 반환하고 0셀의 무한 OR을 일반 null 결측과 구별해야 합니다. p는 SciPy 정의를 명시하며 효과크기와 분리합니다. McNemar는 대응 이진 자료의 대칭성으로 과학적 공백이 있지만 paired 의미·긍정수준 정의가 추가로 필요하므로 뒤로 미룹니다.

검증은 dumbbell 불균형 결측의 complete-pair 분모·부호·범주 선택, Fisher scipy 대조·0셀·대각/행열 순열·단일수준/2×3 거절입니다.
