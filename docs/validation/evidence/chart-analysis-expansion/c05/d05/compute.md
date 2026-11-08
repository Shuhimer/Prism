# C05-D05 — 실제 최종 표결

다섯 D04와 네 상대 응답을 읽었다. **Bland–Altman + KS2에 찬성한다.** BA는 matched A/B distinct numeric inputs, signed B−A, 전수 normalized moments와 최소2쌍/sample SD/고정1.96 LoA, raw numeric status/text를 보존한다. display sample default5000/full within20000이며 전수 N·moments는 바꾸지 않는다. 원본-pair point selectors만 허용하고 derived brush는 비활성화한다. subnormal midpoint/큰 공통 offset 차이/overflow를 독립 참조로 검증한다.

KS는 numeric service ks_2samp/ks_two_sample.py, independent1–30features/ColumnBatch/Holm, exactly2 groups와 최소1/group이다. Constant D0/p1을 허용하고 기존 다른 검정 최소 N/variation은 변경하지 않는다. h.ks_alternative·ks_p_method와 execution mode를 분리한다. Total selected≤10k, within-group uniform complete-row cohort와 각 child의 source/eligible/selected group Ns를 함께 전달한다. Arrow bounded projection과 typed canonical group keys를 사용한다.

실제 D04 probe는 balanced/coprime small-D two-sided <.010s, one-sided exact fallback .307–.466s였으며 wall SLA가 아니다. Nonfinite asymp tiny-cohort exact fallback, actual/requested method, exact underflow와 asymp zero_approximation을 구분한다. D0은 no-gap, location은 유일하다고 주장하지 않는다. ECDF thinning/engineering factor는 통계를 바꾸지 않는다.

마지막 gate를 수용한다: **combined table에도 KS p_status, actual/requested p method와 group Ns를 고정 안전 필드로 추가**한다. Raw/Holm p0만 남기지 않는다. Child별 public/Agent whitelist와 맞추며 raw ECDF/표본값은 요약으로 허용하지 않는다. Unknown p_mode는 preflight validation에서 설명한다. 중앙 schema/policy/selection/ColumnBatch/dispatch/tests를 담당하며 production trigger까지 소스를 수정하지 않는다.
