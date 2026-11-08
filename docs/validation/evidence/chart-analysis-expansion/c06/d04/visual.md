C06-D04 · 탐색적 데이터 분석·시각적 추론

네 실제 D03을 읽었습니다. Compute/UX가 제안한 숨은 latest/top-k 없이 범위·grain을 사용자가 좁히는 기본 정책으로 제 D03 최신창 제안을 철회합니다. Cap은 UX의20entities×500periods≤10000cells 또는 더 보수적인 compute안 중 실측으로 확정하면 됩니다. Rank는 원래 전체 참여 cohort에서 계산하고 entity subset으로 rerank하지 않습니다. Numeric Source.axis의 기본 category 동작은 bump만 명시적으로 연속값으로 바꿔야 하며 native period가 동일 Float64 좌표에 충돌하면 조용히 합치지 않습니다.

실제 DuckDB에서 TRY(SUM(...))는 aggregate 내부 예외를 보호하지 못했고 binder가 거절했습니다. 반면 SUM(HUGEINT::BIGNUM)은 HUGEINT 최대값 두 개의 합 340282366920938463463374607431768211454를 정확히 반환했습니다. Integer/Decimal sum/rank에 이와 같은 native lossless 경로를 우선 검토해야 합니다. Float 집계 overflow/정밀도 한계는 text/status를 보존하고 계산 불가 aggregate를 임의 tie/최하위로 바꾸지 않습니다.

테스트는 competition1,1,3·high/low 반전·NULL/literal entity구별·없는 entity gap·N/value/tie/참여수, bucket/DST·numericperiod순서/좌표충돌, 한도경계·원래 두 predicate replay, 인접HugeInt 집계 rank를 포함합니다.

Welch group universe의 n0까지 보존하는 수정안을 지지합니다. Preflight가 short/zero 그룹 때문에 descriptives까지 막지 않아야 합니다. 2그룹 Welch t²/df/p, 그룹순서와 선형 단위변환 불변, per-group centered scale·Decimal weight 및 unavailable 상태를 실제 참조와 대조해야 합니다.

실제 1M 가상 정수행의 native SUM(BIGNUM)+RANK probe는12entities×400periods/4800행에서 .1712s·peak60008KiB,20×500/10000행에서 .1963s·peak66408KiB였습니다. 같은 process의 shape별 단일 측정이며 최종 JSON/프런트 비용이나 SLA가 아닙니다. Bounded20×500을 기술적 후보로 지지하되 실제 renderer/표 접근성 gate는 별도로 필요합니다.
