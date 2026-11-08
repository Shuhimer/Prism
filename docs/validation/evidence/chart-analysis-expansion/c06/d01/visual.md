C06-D01 · 탐색적 데이터 분석·시각적 추론

Bump/rank-over-time + Welch ANOVA를 제안합니다. 현재 multi_line은 원자료 값의 추이를 그리지만 같은 시점의 집단 순위 변화를 계산하지 않습니다(charts.py·catalog.ts). Bump는 typed time x + category group + numeric measure/의미 있는 집계를 받아 각 시점 집계값에서 rank를 계산합니다. tie 규칙·높은/낮은 값 우선·참여 집단 수를 명시하고 없는 집단을0점이나 최하위로 꾸미지 않습니다. 시간은 실제 간격, rank축은1이 위쪽이며 point tooltip에 집계값·rank·동률·N을 함께 보여야 합니다. 선택은 원래 시간 bucket과 group이며 rank brush를 원래 measure 범위로 바꾸면 반대합니다. series/시간 표시 한도와 전체 집계 범위를 구분합니다.

Welch 다집단 평균 검정은 기존 anova의 stats.f_oneway 등분산 가정과 ttest의 두 집단 Welch 사이의 공백입니다(analysis.py:184). Numeric features 독립배치+2–20 group, 각 n≥2와 양의 sample variance를 요구하고 전행 n/mean/variance 충분통계에서 F/df1/df2/p를 계산할 수 있습니다. 평균·분산은 극단 scale에서 안정화하고 그룹을 임의 제외하거나 분산0에 작은 epsilon을 넣지 않습니다. p metric/Holm·집단별 N·제외수·등분산 불필요하지만 독립성은 필요하다는 설명을 보존해야 합니다.

대안 ACF/STL은 정규시간 공백으로 다음 우선 후보에 남깁니다.
