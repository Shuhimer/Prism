C03-D01 · 탐색적 데이터 분석·시각적 추론

Mosaic + Fisher exact를 제안합니다. 현재 matrix_heatmap/percent_stacked/sankey는 있지만 두 범주 변수의 주변비율·조건부비율·공동빈도를 면적으로 동시에 표현하는 mosaic은 없습니다(charts.py; visualization/contracts.py; frontend/catalog.ts). x/group의 두 scalar 범주열, 전체 complete-pair 교차빈도, 최대20×20수준으로 한정합니다. X폭=P(X), 각 X 안 높이=P(Y|X), 면적=count/N인 tile을 만들고 count/주변합/N을 tooltip·표에 표시합니다. 선택은 해당 X와 Y의 교집합 원본조건입니다. 빈 셀은 표에서 보존하되 면적0을 클릭 가능한 타일로 꾸미지 않습니다. 색은 범주 식별부터 시작하고 residual 유의성 색으로 오인시키지 않습니다.

Fisher는 C01 categorical.SPARSE_WARNING의 실제 후속 기능으로 아직 분석 method에 없습니다(analysis.py; analytics/catalog.py). 같은 features 정확히2개, 관측표2×2, auto/exact 전체빈도, two-sided exact p를 사용합니다. 추론 관점의 조건부 OR와 같은 정의의 exact CI를 함께 채택하고 표본 ad/bc와 혼합하지 않습니다. infinite OR/CI를 JSON null로 바꿀 때 별도 bound status를 보존해야 합니다.

이 사이클 후 GMM·ACF/계절분해를 우선 재검토하겠습니다. Mosaic은 설명적 관계 구조, Fisher는 독립 표본 설계이며 McNemar와 혼용하지 않습니다. 검증은 면적합1·tile선택 count·비대칭 주변합, Fisher scipy/0셀/순열·희소표를 포함합니다.
