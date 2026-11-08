# C03-D01 — 실행·규모·정확성

소스상 36종 ChartKind에 mosaic이 없고 44종 AnalysisConfig에 Fisher가 없다. 특히 `analytics/categorical.py`는 sparse 2×2에 Fisher를 권고하지만 현재 실행할 수 없다.

C03 우선 후보는 **mosaic + Fisher exact**다. Mosaic은 x/group 두 categorical 열의 full count 집계만 필요하며 가짜 numeric y를 강제하지 않아야 한다. 최대 20×20 셀, 넓이=count/N, typed 두 범주 predicate만 노출한다. 분석과 동일한 pairwise nonmissing 범위를 기본으로 잡고 제외 N을 밝히자. NULL을 별도 범주로 포함한다면 검정 모집단과 다름을 명시해야 한다.

Fisher는 independent 2×2 full count만 수집한다. auto/exact, 네 cell이며 paired McNemar와 구분한다. p-value는 two-sided Fisher, 효과는 conditional odds ratio와 그에 대응하는 exact CI를 일관되게 제시한다. 기존 alpha(규제강도)는 재해석하지 않는다. 행/열 actual typed level 순서와 OR 방향을 반환하고 0/∞/undefined를 JSON finite 값으로 위장하지 않는다.

반대: 세 사이클 연속 categorical 입력에 치우친다. C04 이후 GMM/ACF·seasonal처럼 다른 목적을 반드시 검토해야 한다. GMM은 bounded complete-row sample과 seed/model 범위를, 시간 분해는 정렬·중복·불규칙 간격 계약을 먼저 고정해야 한다. 지금 Fisher는 C01의 실제 빈틈을 닫는 작은 full-aggregate 후속이다.
