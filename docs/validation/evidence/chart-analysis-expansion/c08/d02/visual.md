C08-D02 · 탐색적 데이터 분석·시각적 추론

All-five D01 확인 후 네 실제 제안을 읽고 Gantt+agglomerative를 지지합니다. Compute의 bounded task/filter 복구와 UX의 숨은 latest/random 금지를 채택합니다. Gantt는 기본 전체 bounded intervals를 보이며 native end≥start·milestone·중복 label의 개별 lane을 보존해야 합니다. 구간을 잘라 표시한다면 explicit viewport와 원래 범위 receipt가 필요하고 임의 최신 task subset을 전체 일정이라고 부르면 반대합니다.

Overlap brush는 첫 범위에서 끄는 mining안을 우선합니다. 닫힌 구간 교집합으로 지원할 경우 start≤window_end AND end≥window_start 두 조건과 경계 접촉 포함 의미를 명시해야 합니다. Point는 원래 start/end/task(+resource) 조건의 일치 집합입니다. 가능하면 native timestamp의 lossless membership 조건을 써서 ns projection tie를 실제 다른 작업과 혼동하지 않고, 완전히 동일한 중복은 모두 선택한다고 설명해야 합니다. Lane ordinal은 원자료 row ID가 아닙니다.

Agglomerative는 source/fit/display N과 표준화·linkage·metric·cut을 기록합니다. Ward=Euclidean을 강제하고 N²×features budget과 거리 배열 메모리를 실제 측정합니다. 균등 표본이 드문 집단과 merge topology를 바꿀 수 있으므로 전수 hierarchy로 확대하지 않습니다. 한 feature/한 cluster baseline은 수학적으로 가능하며 기존 k≥2를 무조건 재사용하면 반대합니다. Duplicate/tied distances에서 유일한 tree나 확정된 집단이라는 표현도 피합니다.

Fit/merge aggregates와 제한된 hierarchy 진단은 필요하지만 raw leaf/assignment를 AI summary에 넣지 않는 inference/mining 조건을 유지합니다. Persistence·prediction·confidence는 범위 밖이며, reference 비교는 같은 cohort에서 label permutation·tie 비유일성을 고려해야 합니다.
