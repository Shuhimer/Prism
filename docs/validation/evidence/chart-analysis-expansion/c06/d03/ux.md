C06-D03 — BI UI/UX 계약

Bump는 목적 검색 “시간별 순위 변화”와 Time/Period X, Entity group, 집계 대상 Y를 분명히 노출합니다. 높은 값 우선/낮은 값 우선만 선택하고 competition 동률(1,1,3)은 도움말로 고정합니다. 기본은 날짜면 일 단위, 숫자 period면 raw이며 기존 timezone/grain 계약을 재사용합니다. 숫자 period를 날짜처럼 표시하지 않습니다. 전체 기간·entity를 집계하고 해당 시점 참가자 전체로 순위를 계산한 뒤 표시해야 합니다. 제안 cap은 entity20, period500, 총10,000점이며 초과 시 시간/숫자 범위를 좁히거나 날짜 grain을 크게 하라는 구체 오류를 제공합니다. top-k 자동 축소와 rerank는 하지 않습니다. 결측 gap, 원래 집계값·유효N·동률 수를 tooltip/공유 가상표에 보존하고 period+entity 클릭 또는 시간축 brush만 지원합니다.

Welch ANOVA는 숫자열1–30 독립 배치와 group 하나, full cohort 전용입니다. 각 열의 N·표본분산 적합성을 실행 전 표시하고 불충분/상수 집단이 있으면 해당 열의 검정만 unavailable로 둡니다. 집단 기술통계는 그대로 접근 가능해야 하며 실행 버튼을 전체 비활성화해 설명까지 막지 않습니다. combined table은 F/df1/df2/raw·Holm p와 검정 상태를 인접 배치하고 null을0으로 바꾸지 않습니다. 저장/public 선택표·summary에서도 unavailable 이유와 전체 사용N을 공개된 receipt 범위 안에서 유지합니다. 원자료 행을 프런트로 가져오지 않습니다.
