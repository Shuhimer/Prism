C05-D01 · 탐색적 데이터 분석·시각적 추론

Bland–Altman agreement + two-sample KS를 제안합니다. 현재 scatter/dumbbell/interval 및 paired_t는 있지만 같은 단위를 측정한 두 방법의 일치도와 개별 차이 범위를 보여주는 전용 기능은 없습니다(charts.py; visualization/contracts.py; analytics/catalog.py). BA는 서로 다른 numeric A/B 열의 같은 행 쌍, x=(A+B)/2, y=B−A, 전행 bias와 sample-SD 기반 limits=bias±1.96·SD를 제시합니다. 이는 평균 CI가 아니라 개별 차이의 근사 일치한계이며 정상성·독립성·동일 단위 가정을 표시해야 합니다. 표시점만 제한하고 summary는 전체 유효쌍에서 계산합니다. 점 클릭은 원래 A/B 값의 두 조건이고, 파생좌표 rectangle brush는 기존 CrossFilter로 표현되지 않으므로 허위 범위 필터를 만들면 반대합니다.

KS 두 표본은 MW·정규성·상관과 다른 전체 분포 차이 공백입니다(analysis.py/exploratory.py에 없음). measured feature + 정확히 두 group, finite 독립 관측, D/p와 최대 차이의 값·방향·두 ECDF를 보여줍니다. 동률/이산형 p가정과 각 집단 n·제외수·표본범위를 공개합니다. SciPy exact/asymp 선택과 계산량을 명시하고, 통계량은 표시점 thinning에 의존하면 안 됩니다. 자동 표본 시 두 집단의 selected N과 모집단 N을 구분합니다.

대안 Welch ANOVA는 등분산 검정의 실제 공백이나 분포형태 비교와 시각적 추론 연결은 KS가 먼저입니다. 시계열 분해·ACF는 다음 사이클에서 정규간격 계약을 우선 검토하겠습니다.
