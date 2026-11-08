# C01-D02 — 실행 관점 실제 교환

Root의 **ECDF + chi-square**를 조건부 수용한다. Visual의 ECDF와 inference/UX의 chi-square가 합쳐져 구현면에서도 full-source aggregate 두 종류에 집중할 수 있다.

ECDF에서 strict 422만 제공하자는 D01 주장을 수정한다. 사용자의 행수 초과 오류 회피 요구를 반영하여 distinct≤5,000은 exact ECDF, 초과는 **전체 유효 행으로 만든 bounded histogram CDF estimate**를 제공하자. 기존 bins≤60을 그대로 쓰면 해상도와 최대 bin 폭을 결과에 기록한다. API kind가 ecdf여도 제목/범례/notes는 근사 누적분포임을 명시하고 approximate=true, approximation_method, valid_rows, bin_edges를 반환해야 한다. 정확 곡선과 근사 곡선은 연결 보간도 다르게 표시한다. min/max/count 1회와 CASE bucket+group count 1회로 O(N×bins), bins 고정≤60이며, N×5,000 comparison이나 Python raw materialization을 금한다. 세부 구현에서는 산술 bucket index로 O(N)을 선호한다. 상수/최대값/부동소수 경계가 동일 빈을 유지해야 한다.

Chi-square는 numeric-only 공통 gate를 통째로 완화하지 않는다. method-specific categorical-pair helper가 두 원본열 존재·서로 다름·null 제외를 검증하도록 만들고 frame/SQL dispatcher와 preflight가 공용 helper를 사용한다. feature_policy에 categorical mode를 추가하고 catalog/Agent parameter roles를 함께 반영한다. STREAMED full-aggregate method로 등록해 auto/exact/sample 모두 **implicit stratification 없이** 명확한 정책을 적용한다. explicit sample은 지원하지 않거나 full로 조용히 바꾸지 말고 명시 오류로 구분한다. 20×20 cap은 축별 최대 21개만 확인한 뒤 422; 400-cell count 집계만 수집한다. correction과 significance_level은 별도 parameter이며 기존 alpha(회귀 규제강도)를 재해석하지 않는다.

다른 후보 반론: mosaic은 contingency의 좋은 후속 시각화이나 첫 cycle에서 chi-square 결과표의 cell/expected/residual 정의부터 고정해야 한다. Bland–Altman과 KS는 paired-unit/missingness 및 큰 N의 실질차이 해석이 필요하다. OHLC/seasonal/ACF는 시간 간격·중복 timestamp·gap 계약이 아직 크고, GMM은 모델 저장/샘플 범위가 추가된다. Missingness는 후속 full-aggregate 후보로 높게 유지한다. Welch는 작은 구현비로 좋은 차선이다.

최종 수용 조건은 범위 receipt, null-category collisions, sparse expected cells, 양 진입점/SQL-frame 동등성, shared ACL selector의 의미 검증이다. 구현은 D05 이후 명시 위임까지 보류한다.
