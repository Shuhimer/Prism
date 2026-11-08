# C06-D02 — 네 실제 D01 검토 후

다섯 D01과 네 관점을 읽었다. Bump + Welch ANOVA에 동의한다. Mining의 competition ties(1,1,3), UX의 rank1 상단·rank≠value 크기와 missing-period gap을 수용한다. 표시 entity/time cap을 적용하더라도 rank는 해당 period의 **전체 eligible entities**에서 먼저 계산해야 한다. top/선택 series만 다시 rank하면 결과가 달라진다. 원래 bucket+entity predicates만 공유하고 rank brush는 금지한다. 방향은 숨은 sort 의미를 재활용하기보다 명시 higher/lower control을 권한다.

Welch는 full-source summaries가 가장 적절하다. INDEPENDENT/Holm 뒤 단일 numeric feature+group의 전수 sufficient-statistics SQL hook을 두고, categorical registry의 역할을 억지로 늘리지 않는다. 2–20 groups, 각 n≥2/positive variance가 필수며 epsilon 치환·조용한 제외는 금지한다. Levene로 자동 전환하거나 고전 eta²를 Welch 효과크기라고 붙이지 않는다.

수치 반론: 단일 전역 scale이나 단순 exp-normalized inverse weights는 극단 group scale에서 작은 그룹을0으로 만들고 w·mean²의 유한 기여를 잃을 수 있다. 각 group의 anchor-centered/scaled moments를 엔진에서 계산하고 ≤20개 summary만 고정 고정밀 Decimal arithmetic으로 조합하는 편을 제안한다. raw source Float64 projection 계약과 고정밀 summary 연산은 구분한다. K2의 t²/p/df, group순서·단위변환·큰 offset·매우 다른 분산을 독립 참조로 검증하자. SciPy equal_var=False는 moderate reference이며 극단 raw mean/variance 자체의 오류까지 정답으로 취급하지 않는다. source/eligible/group N과 raw/Holm p·정밀도/overflow 상태를 보존한다.
