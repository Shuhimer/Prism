C06-D02 · 탐색적 데이터 분석·시각적 추론

다섯 D01 확인 후 네 실제 상대 의견을 읽고 bump+Welch를 지지합니다. Mining의 competition ties(1,1,3)와 UX의 높은/낮은 값 우선, rank1 위쪽·결측 선 끊기 계약을 수용합니다. 낮은 값 우선은 오류율·처리시간 같은 지표에 필수라 고정 내림차순만 지원하면 반대합니다.

시간창을 제한하더라도 각 시점 rank는 전체 실제 참여 집단에서 먼저 계산해야 합니다. 표시되지 않은 series를 빼고 rank를 재계산하면 결과가 다른 분석입니다. 각 시점 참여 집단 수·동률 수·원 집계값/N을 제공하고, 사라진 집단은0점/최하위가 아니라 gap입니다. 클릭은 Source의 실제 시간 bucket 조건과 entity 조건이며 rank축 brush는 지원하지 않습니다. series와 시점 한도를 따로 표시하고 원자료를 무작위로 표본화해 rank를 만들면 반대합니다.

Welch는 전체 sufficient statistics와 bounded summary arithmetic을 수용합니다. Compute가 지적한 centered/scaled moments·inverse-variance 수치 안정성이 중요합니다. 2그룹에서 기존 Welch t²/df/p와 일치하고, 단위의 선형변환·그룹순서 변경에서 F/p가 불변이어야 합니다. Inference/UX 의견대로 Levene p로 검정법을 자동 선택하거나 ordinary eta²를 Welch 전용 효과로 붙이지 않습니다. 0분산/부족N 집단을 조용히 제외하거나 epsilon으로 대체하면 차단합니다. 30열 독립 cohort와 Holm family·실패열 보존 및 실제 group별 N/제외수를 공유 결과에도 남겨야 합니다.
