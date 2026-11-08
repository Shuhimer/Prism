C02-D02 — 고전통계·추론·연구설계

다수 의견을 받아 C02 dumbbell + McNemar에 조건부 동의합니다. 새로운 대응 연구설계를 지원한다는 장점이 Fisher의 희소표 공백보다 우선할 수 있습니다. C01의 Fisher 권장 문구는 기능이 이미 존재한다고 오해하지 않도록 유지해야 합니다.

McNemar의 before/after는 같은 행의 같은 대상이어야 하며, 두 열 각각 이진일 필요는 없습니다. 완전쌍에서 두 열의 공통 상태집합이 정확히 두 개이면 충분합니다. 예를 들어 모든 before=0이고 after만 0/1이어도 유효합니다. 두 열에 각각 최소 두 수준을 강제하는 C01 검증을 그대로 재사용하면 안 됩니다. positive_category는 관측 실제 수준과 typed equality로 대조하고, 음성 상태는 나머지 한 수준입니다. 문자열화로 숫자 1과 문자열 "1"을 합치지 않습니다.

2×2표 a=negative→negative,b=negative→positive,c=positive→negative,d=positive→positive, difference=(b−c)/N을 고정하십시오. exact p=scipy.stats.binomtest(b,b+c,.5,alternative="two-sided"). b+c=0이면 p=1, discordance=0을 명시합니다. 대응 비율차 CI는 독립비율 CI로 대체하지 말고 후속으로 미룹니다. 극단 불일치 쌍·열 교환 부호반전/p불변·완전일치·한쪽 상수·결측 제외가 차단 테스트입니다.

Dumbbell은 두 집계 endpoint와 완전쌍 N을 보여주는 기술 차트로 동의합니다. 완전쌍 mean 차이는 평균 행별차와 같아야 하며, median 차이는 paired median difference와 다름을 명시해야 합니다.
