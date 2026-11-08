C09-D02 · 탐색적 데이터 분석·시각적 추론

All-five D01 확인 후 네 실제 제안을 읽었습니다. Chart는 UX와 같은 cyclic directed network를 계속 우선합니다. Compute/mining의 QQ builder는 저장·filter workflow 가치가 있지만 normal Q-Q 목적이 기존 분석과 겹치고, inference의 ridgeline은 이미 있는 grouped KDE/violin과 구분할 추정 정책이 필요합니다. 현재 Sankey가 거절하는 재순환·상호 edge 관계는 더 독립적인 공백입니다.

UX의 deterministic circle을 채택해 제 force-layout 논의를 미룹니다. Layout 거리는 통계적 의미가 없고 source/target은 typed native identity를 유지해야 합니다. 모든 bounded edge를 집계한 뒤 node/edge cap을 검사하고 top-k나 샘플로 cycle을 지우지 않습니다. Edge click만 source AND target, node는 incident OR를 지원하지 않는 한 정보 표시만 하며 잘못된 source-only/AND 조건을 만들지 않습니다. Self-loop와 상호 edge를 실제 renderer가 구분해 보이는지 별도 gate가 필요합니다.

분석은 전원이 지지한 bootstrap mean CI에 동의합니다. 첫 범위는 named mean·percentile/basic 중 실제 검증한 방식, BCa는 jackknife/degeneration 비용 검토 전에는 표시하지 않습니다. Existing confidence_level을 쓰되 regularization alpha와 분리합니다. B×N×feature 공동 budget, bounded blocks, 실제 cohort/resampling seed·N을 구분하고 같은 cohort의 estimate/CI를 반환해야 합니다.

1–30feature batch라도 각 interval은 pointwise이며 CI-only 결과에 p/Holm를 꾸미지 않습니다. Constant/tiny sample·tail MonteCarlo resolution·극단값 평균/quantile 안정성, 재현성과 다른 confidence level의 동일 replicate bank를 검사합니다. 원자료/replicate 배열은 AI summary에 넣지 않는 mining 조건을 지지합니다.
