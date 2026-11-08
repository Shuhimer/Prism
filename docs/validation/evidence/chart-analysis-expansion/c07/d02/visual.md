C07-D02 · 탐색적 데이터 분석·시각적 추론

All-five D01 barrier 확인 후 네 실제 제안을 읽었습니다. Chart는 inference/mining의 ACF 쪽으로 제 Gantt 우선순위를 양보하고, analysis는 네 관점이 제안한 classical seasonal decomposition을 지지합니다. 제 D01의 자기상관 목적을 chart에서 충족하고 추세·계절·잔차 분리를 별도 분석으로 확장하는 조합이 좋습니다. Gantt는 후속 workflow 목적 후보로 보존합니다.

Compute/UX의 normal Q-Q builder는 저장·필터 workflow 가치가 있지만 기존 analysis Q-Q와 탐색 목적이 겹칩니다. 이번에는 아직 없는 serial-dependence chart를 우선합니다. ACF lag축을 원래 시간 범위로 해석할 수 없으므로 lag bar 선택·brush가 원자료 필터를 만들면 반대합니다. 한 ordered series·lag normalization·white-noise pointwise band·상수 series unavailable와 window N을 명시해야 합니다. Dashboard filter가 중간 시점을 제거해 grid를 깨면 오류/복구를 안내하고 순서를 압축하지 않습니다.

Seasonal은 statsmodels가 없는 현 환경에서 NumPy/SciPy 기반 고전 centered-moving-average+phase-mean 알고리즘으로 좁히는 compute/inference안을 수용합니다. STL/robust smoothing이라고 이름 붙이지 않습니다. Additive/multiplicative, explicit period, 최소2cycles는 가능하되 짧은 자료의 취약성을 경고하고 multiplicative positivity를 검증합니다. Calendar-month grid와 elapsed-time grid를 구분하며 빈 시점을 몰래 채우지 않습니다. 양끝 trend/residual null·동일 cohort reconstruction·phase convention·원단위/무차원 component 의미와 contiguous-window provenance를 보존해야 합니다. AI에는 phase/diagnostic aggregates만 허용하고 원래 시계열·잔차 행을 요약 명목으로 노출하지 않는 mining 조건도 지지합니다.

제품 코드 변경 없이 D02 제출 후 다음 범위 결정을 기다립니다.
