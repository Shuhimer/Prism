# C02-D01 — 실행·정확성·규모

소스 확인: `charts.py`의 35종에 dumbbell이 없고, `analysis.py`의 43종에 McNemar/Fisher가 없다. `feature_policy.py`의 paired는 현재 numeric 검정이며 새 binary-pair 계약이 필요하다.

**우선 chart: dumbbell.** category X + numeric y/secondary_y endpoint 역할을 명시한다. 두 endpoint가 모두 finite인 같은 행만 집계하여 결측 비대칭으로 거짓 변화가 생기지 않도록 한다. C02는 category 축과 mean 중심으로 제한하고 최대 200그룹, 그룹별 complete-pair N을 제공한다. 점을 클릭해 endpoint 수치를 원본행 predicate로 오해하지 않도록 selector는 category만 허용한다. 반대: interval/combo와 구별되는 paired-complete denominator 설명이 없으면 렌더 증설에 그친다.

**우선 analysis: exact McNemar.** 정확히 두 0/1 또는 boolean paired 열의 네 cell을 서버 집계하고 discordant b+c에 exact two-sided binomial test를 적용한다. 1억행에도 Python은 네 count만 받는다. 전부 concordant이면 p=1을 반환한다. 원본 matched-observation 가정과 missing/nonfinite 제외를 표시한다. auto/exact만 허용하고 sample/tuning/model 저장은 거부한다.

대안 Fisher는 현재 chi-square sparse-warning의 자연스러운 후속이나 independent 2×2이며 McNemar와 서로 대체할 수 없다. Fisher를 택하면 이분화·범주 순서·odds-ratio 무한대 직렬화 계약을 먼저 고정해야 한다. 검증은 scipy exact reference, b/c swap invariance, null/NaN/Inf, zero discordance, filter후 N, SQL/frame/양chart진입점 동등성이다.
