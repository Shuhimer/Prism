# C02-D02 — 반론 교환

McNemar 우선 입장을 유지한다. inference/visual의 Fisher는 sparse independent 2×2의 실용적인 공백을 메우지만 조건부 OR와 exact CI를 추가하면 수치계약 범위가 커진다. C02에서는 새 paired design을 제공하고 Fisher는 다음 후보로 유지하자. 단, 사용자에게 paired와 independent 선택을 혼동시키는 기본값을 두지 않는다.

UX의 실제 category positive 선택 요구를 수용하되 범위를 명확히 한다. before/after는 순서 있는 두 열이고, 선택한 positive level은 두 열에 공통으로 적용되는 **같은 typed 값**이어야 한다. 두 열이 각각 다른 코딩이면 자동 매핑하지 않고 준비 단계에서 통일한다. C02를 bool/0–1로 제한하면 level UI가 단순해지지만 임의 text binary를 지원한다면 서버가 union≤2 actual levels를 검증하고 문자열화 없이 matching해야 한다. 두 열 각각 binary라는 사실만으로 같은 의미가 되지는 않는다.

중앙 실행 경로는 기존 categorical-pair hook을 method family dispatch로 확장하되 chi-square의 20×20 계약은 보존한다. McNemar는 sample/latest/tuning/persist 거부, four-cell aggregate만 수집한다. b+c=0은 정상 p=1이다. exact binomial p-value와 raw discordant counts가 주 결과이며 무한대 odds ratio를 억지 finite 값으로 표시하지 않는다.

Dumbbell의 Δ=B−A와 N은 같은 complete pairs에서 계산한다. endpoint 합계/평균을 서로 다른 행 집합으로 구하지 않는다. 이후 회귀 테스트는 새 categorical methods 전체가 아닌 **기존 baseline42 numeric policy**를 고정해 검사한다.
