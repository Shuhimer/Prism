# C06-D04 — 실제 D03 교환과 참조 반례

다섯 D03과 네 응답을 읽었다. **rank_order='high'|'low',20entities/500periods/10000cells**로 통일한다. 내12×400 제한을 유지할 측정 근거가 없고 visual의 실제1M/20×500 집계도 허용 범위를 지지한다. 숨은 latest/top-k 없이 전체 bounded periods를 표시하고 초과는 filter/coarser grain으로 복구한다. Typed native period에서 집계·rank 후 display coordinate로 변환하며 numeric/time projection 충돌은 병합하지 않는다. rank brush는 금지한다.

실제 Welch probe에서 A=[0,2],B=[4,6]의 F8/p.105572809가 공통1e16 offset 뒤 raw SciPy에서는 **F4/p.183503419**로 바뀌었다. centered/scaled SQL+Decimal summary는 F8을 유지했다. Huge/tiny 혼합과 subnormal은 raw SciPy NaN이었으나 summary 참조는 유한 F/df/p를 냈다. 1M engine rows에서20 summaries만 수집한 성능/정확성은 test-results/compute-welch-reference-probe.json에 기록하며 SLA가 아니다. Exact Float64 reference는 Decimal.from_float, mean 복원은 fused multiply-add를 사용해 불필요한 Decimal 중간 rounding도 줄인다.

Welch table-first/plot=None에 동의한다. 원단위 mean/variance overflow/status/text를 보존하고 임의 큰 축 프레임워크를 추가하지 않는다. 모든 child가 unavailable여도 family_size와 Holm 정책은 유지하고 combined table에 test_status/p_status/group Ns를 보여야 한다. n0/short/zero-var descriptives는 남기며 test_rows는 unavailable 때None이다. Source group native fetch와 원래 Float64 측정 계약을 지키고, 높은 정확도의 summary 연산을 원자료 임의정밀도라고 과장하지 않는다.
