C01-D02 — 고전통계·추론·연구설계

루트의 C01 ECDF + chi_square 우선안에 조건부 동의합니다. Mosaic·McNemar·Bland–Altman은 후속 후보로 유지합니다. mining의 ACF/seasonal은 정규간격·시계열 독립성 계약까지 필요해 첫 사이클 위험이 크고, Welch ANOVA보다 범주형 추론 공백 해소가 먼저라는 입장을 유지합니다. ECDF는 기존 분석 ECDF와 알고리즘 중복이지만 builder/dashboard에 전수분포 탐색을 제공하는 기능 차이는 인정합니다.

차트: distinct>5000을 일괄 422로 처리하는 안에는 반대합니다. 전수 DuckDB 빈도·누적집계 후 작은 cardinality는 정확한 ECDF, 높은 cardinality는 최대 5000개 bin의 우측경계에서 전수 누적확률을 반환하는 근사 CDF를 지지합니다. 양끝·분모 N을 보존하고 `representation=exact_ecdf/binned_cdf`, finite N·제외수·bin 경계·최대 bin 확률질량을 반환하십시오. bin 내부 계단은 근사이며 오차상한은 해당 bin 질량이라는 설명이 필요합니다. 정확 ECDF라고 표기하거나 근사곡선으로 KS p값을 계산하면 안 됩니다. 동일값·극단값·큰 offset의 작은 범위·결측·∞·동률·마지막 F=1을 검증합니다. 차트 클릭은 bin의 실제 구간과 마지막 우측포함을 사용해야 합니다.

분석: C01은 Pearson χ²만 명시적으로 제공하고 Fisher는 다음 사이클로 분리하는 타협을 수용합니다. 단 `test=Pearson chi-square`, `correction=false`, asymptotic p라는 의미를 결과에 남겨야 합니다. Yates 옵션은 이번에 생략하면 χ²·residual·V 간 혼동이 줄어듭니다. Cramér’s V는 보정하지 않은 Pearson χ²로 sqrt(χ²/[N·min(r−1,c−1)]), bias-corrected라고 부르지 않습니다. 기대빈도<1 존재 또는 <5인 셀 비율>20%이면 p 근사의 불안정성을 결과와 UI에서 경고하십시오. 희소 2×2에는 Fisher 권장 문구를 제공하되 자동 전환하지 않습니다.

최소 입력은 `features=[category_a,category_b]` 정확히 2개와 `categorical_pair` 정책입니다. target/group 재사용은 숫자 feature 기본값/배치 정책 혼선을 만듭니다. 전수 complete-pair 집계, null 제외·제외수 공개, 숫자코드/문자 허용, 2≤r,c≤20, N=0/한쪽 단일수준 거절, 관측 0셀 유지가 수용조건입니다. sample은 C01에서 거절하고 auto/exact만 전수집계하십시오. bounded 출력이므로 100000행 source cap을 적용할 이유가 없습니다. 전수 p도 독립성·대표성을 자동 보장하지 않습니다. 하나의 omnibus p에는 다중비교 보정이 필요 없고 residual에 개별 유의성 별표를 붙이지 않습니다.
