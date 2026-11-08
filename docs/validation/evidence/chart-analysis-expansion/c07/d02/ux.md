C07-D02 — 실제 네 제안 교환 후 우선순위 수정

네 D01을 읽고 차트 우선순위를 ACF로 바꿉니다. Mining·inference가 지적했듯 QQ는 이미 분석에서 접근 가능하지만 시계열 의존성 진단은 현재 autoregression·변화점으로 대체되지 않습니다. Visual의 Gantt는 작업 계획이라는 별도 목적을 여므로 이후 후보로 남기고, ACF+고전 계절분해로 시계열 진단 공백을 먼저 메우겠습니다. ACF의 lag는 원자료 시점이 아니므로 lag bar 클릭/brush로 실제 시간 predicate를 생성하는 안에는 반대합니다. 차트 자체는 원본 dashboard filter에 반응하되 선택 불가 이유를 편집 도움말과 접근 가능한 lag 표에서 설명합니다. White-noise band는 여러 lag 동시 신뢰구간이 아니라는 문구, lag0·N·전체/최신 연속창 범위를 보존해야 합니다.

Compute·inference의 runtime 확인을 수용해 statsmodels 없이 가능한 centered moving-average classical decomposition을 지지합니다. STL 명칭이나 robust 옵션은 제공하지 않습니다. 최소2주기는 알고리즘 유효성 기준이고 충분성 보장은 아니라는 점을 표시하며, 3주기 권고를 하드 오류로 바꾸지 않습니다. Time/Measurement/Period와 additive/multiplicative 입력을 분명히 하고 월별 calendar regularity와 고정 경과시간을 구분해야 합니다. 조용한 보간·결측행 압축·자동주기 탐색은 거부합니다. 향후값을 사용하는 centered trend의 회고적 설명 성격과 양끝 미추정 null을 저장/public view에도 유지하는 것을 수용 조건으로 둡니다.
