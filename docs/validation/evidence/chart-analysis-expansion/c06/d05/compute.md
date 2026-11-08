# C06-D05 — 실제 최종 표결

다섯 D04와 네 응답을 읽었다. **Bump + Welch ANOVA에 찬성한다.** rank_order high/low,20entities×500periods≤10000cells, competition1,1,3, full bounded period universe를 확정한다. 숨은 latest/top-k/rerank·zero fill은 없고 명시 filter/coarser grain으로 복구한다. Native numeric/time period 좌표 충돌은 거부하며 원래 period+entity 선택/시간축 brush만 허용한다. Visual의 실제 BIGNUM SUM 지원/1M cap probe를 수용하고 표시 float rounding이 rank tie가 되지 않게 한다.

Welch는 full numeric-summary hook after independent batching, auto/exact 전체 filtered data, no sample/latest/model/scenario/tuning이다. 2–20 source groups의 n0/short/zero variance까지 descriptives를 남기고 test_status computed/unavailable_group_size/unavailable_zero_variance/unavailable_numerical을 구분한다. 구조상 valid이면 preflight는 descriptives 실행을 허용한다. 각 feature의 source/eligible/test N·group Ns·raw/Holm p/status를 보존하고 all-unavailable batch도 family_size와 명시 no-available-p 정책을 유지한다.

Centered/scaled group moments+Decimal80/fused mean reconstruction은 실제 offset/subnormal/mixed-scale 참조를 통과해야 한다. 1M engine rows→20 summaries probe는 .294s였지만 서비스 SLA/1억행 검증은 아니다. 원자료는 Float64 projection, 원단위 표시 overflow/null은 status/text로 보존하며 table-first plot=None으로 둔다.

중앙은 numeric summary dispatch/feature guards/scope/combined summaries/contracts/tests를 담당한다. Mining의 authorized column_index overview/detail은 실제 column_results 길이로 검사하고30×20 aggregates가64k를 넘으면 전체 status행을 유지한 overview+명시 details omission을 제공한다. 모든 gate/역할을 수용하며 C05 UI와 명시 trigger까지 소스 수정 없이 중지한다.
