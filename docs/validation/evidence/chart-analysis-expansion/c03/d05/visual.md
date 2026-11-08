C03-D05 · 탐색적 데이터 분석·시각적 추론

네 D04를 실제로 읽고 최종 찬성합니다. Mosaic의 native 두 범주·complete-pair 전행빈도·1..20수준·400셀(0셀 포함) 계약과 Fisher의 별도 confidence_level default .95/finite [.5,.999], UI90/95/99% 수정안을 채택합니다. Inference가 지적한 Fisher 양측 p와 equal-tailed CI의 경계상 비동치를 도움말에서 역관계로 주장하지 않겠습니다. Compute의 큰 주변합 solver 비용 측정과 UX의 400셀 접근성 검증을 지지합니다.

구현 지시 후 visualization/mosaic.py 및 전용 dashboard 테스트를 맡겠습니다. run(source,result)는 D03 geometry/count/proportion/zero_area 데이터와 동일 순서의 두 원본 범주 선택을 반환합니다. 메타는 valid/excluded N, 결정적 수준과 주변합, complete-pair 정책입니다. 원본행을 Python에 수집하지 않고 native SQL에서 최대20수준씩을 확인한 뒤 최대400빈도만 수집합니다. Decimal/HUGEINT 범주를 DOUBLE로 투영하지 않습니다.

수용 테스트는 ① 각 tile면적=count/N·면적합1·주변/조건부비율·0셀 표 보존, ② 두 predicate 재조회 count 및 NULL/Inf 제외·blank보존·정밀 numeric identity, ③ 20/21수준·한 수준 유효성·원본 대규모 집계·양 엔진/실제 HTTP·공유 역할 검증입니다. 도형 없는 0셀 선택은 원래 교집합 count0을 유지해야 하며 전체선택으로 변환되면 차단합니다.

소유 영역 밖 중앙/UX/추론 구현은 각 담당자와 계약만 맞춥니다. 구현은 다음 명시 지시까지 시작하지 않습니다.

## C03-D05 cost-policy addendum — actual visual vote

canonical `c03/d05/cost-policy.md`를 실제로 읽었고 수정안에 찬성합니다. N=1M balanced CI가 25초를 넘은 측정과 N=8000/.999 asymmetric의 wall4.23초 측정을 근거로, 이전 full-only 효과계산 계약을 수정합니다. 전행 auto/exact의 counts와 가능한 exact p는 보존하고 support width>4001에서 conditional OR/CI를 unavailable_budget로 표시하는 방식은 샘플 효과를 몰래 섞는 것보다 해석이 명확합니다.

명시적 uniform complete-pair sample≤8000도 찬성합니다. 표본 p와 효과는 반드시 같은 cohort이고, 전체 실제 수준 방향을 고정한 채 희귀 수준이 사라진 0행/열을 그대로 보존해야 합니다. unavailable_selected_levels는 표본 결과에 대한 정직한 상태이며 값이나 count를 보충하면 안 됩니다. source/eligible/used/invalid/unselected receipt를 함께 보여야 전체 N의 검정으로 오해하지 않습니다.

단일 고정-module subprocess의 전체5초 제한, p JSONL 선행 flush, timeout kill/wait 및 완료 p 보존, preflight solver 금지를 수용합니다. p=0은 underflow 상태·문구를 표와 요약에서 보존해야 합니다. OR0/∞·CI unbounded와 계산실패/예산초과/timeout을 서로 구별합니다.

수용 검증은 ① width4001/4002 경계 및 full counts 불변, ② p flush 후 timeout/flush 전 timeout에서 상태·counts·완료 p 보존과 자식 종료, ③ 동일 물리 source·seed 표본 receipt/재현성 및 희귀수준 소실의 정직한 2×2표입니다. 추가로 작은 완료 fixture에서 CI90⊆95⊆99와 p/OR 불변, .999 예산 내 실행 및 underflow 공개를 검사합니다. 부분 결과의 unavailable 효과를 UI/Agent가 결측 dash나 전체 성공 추론으로 덮으면 차단합니다. 실행시간 상한 보호를 모든 머신의 완료 SLA로 표현하지 않습니다. Fisher 코드는 아직 작성하거나 실행하지 않았습니다.
