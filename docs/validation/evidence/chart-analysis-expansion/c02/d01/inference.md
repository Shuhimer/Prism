C02-D01 — 고전통계·추론·연구설계

현재 charts.py·frontend catalog와 analytics/catalog에 dumbbell/Fisher/McNemar가 없음을 확인했습니다. C02는 dumbbell + Fisher exact를 우선 제안합니다.

Dumbbell은 범주별 두 수치열의 집계 endpoint를 연결하여 변화 방향·크기를 보여줍니다. 두 측정열은 같은 완전쌍 행집합으로 집계해야 합니다. 각 endpoint를 독립적으로 결측제외하면 연결선이 서로 다른 모집단을 비교하므로 차단해야 합니다. 기본 mean, 공통 n·A/B·B−A tooltip, 추론 CI/p 없이 기술적 비교로 계약합니다. 그룹 평균 연결선은 개체별 대응 변화를 뜻하지 않습니다.

Fisher는 C01에서 희소 2×2 결과에 권고하지만 실행할 수 없는 공백을 닫습니다. C01 canonical contingency를 재사용하고 정확히 2×2, 전수 auto/exact, two-sided 기본으로 scipy.stats.fisher_exact를 호출합니다. OR는 scipy.stats.contingency.odds_ratio(kind="conditional")와 같은 정의의 정확 CI로 제공합니다. fisher_exact 반환 OR의 unconditional 정의와 섞으면 안 됩니다. 0셀의 무한 OR/CI는 JSON-safe null과 명시적 status로 표현합니다. McNemar는 대응 설계에 별도 positive-label 계약이 필요해 다음 후보로 유지합니다.

반론: Fisher도 관측 독립성은 필요합니다. 같은 대상의 전후 두 범주열에 Fisher를 적용하면 안 됩니다. McNemar를 우선한다면 대응 목적을 UI에서 분명히 표시하는 조건으로 동의할 수 있습니다.
