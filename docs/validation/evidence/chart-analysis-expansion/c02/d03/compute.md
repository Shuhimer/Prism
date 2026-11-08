# C02-D03 — 중앙 통합 계획

Dumbbell + exact McNemar 합의안을 수용한다. 아직 구현하지 않는다.

Dumbbell은 기존 `secondary_y`를 endpoint B로 사용하고 y=A, category X를 요구한다. contracts에서 A/B distinct numeric, aggregation=mean only, continuous/time axis와 time buckets 거부를 명시한다. group/measures는 추가 series로 해석하지 않는다. full SQL aggregate에서 두 값 finite인 행만 사용하고 maximum 200 categories(NULL 포함), 같은 N의 mean A/B 및 Δ=B−A를 제공한다. selector는 X in만 허용한다.

McNemar는 `method='mcnemar'`, features=[before,after]와 **명시 positive-state token**을 제안한다. JSON scalar union의 bool/int/string coercion을 피하도록 token은 string으로 유지하고 inference의 actual-level discovery가 typed token/label을 반환한다. 토큰은 허가/SQL조각이 아니며 선택 데이터의 pair-complete union exact2 states에 대해 서버가 검증한다. 별도 per-column mapping은 추가하지 않는다.

SQL/frame/preflight의 chi-square 전용 early hook을 method→module 작은 dispatcher로 넓힌다. 같은 full-only scope지만 입력정책은 `binary_paired`로 분리하여 chi-square categorical_pair와 baseline42 numeric 정책을 보존한다. catalog는 before/after 순서, positive 토큰 필수, matched-subject 가정, mean-only dumbbell 역할을 공개한다. parameter metadata에는 McNemar positive 설정만 추가한다. preflight는 actual levels를 포함해 unset/invalid positive를 정정할 수 있게 반환한다.

추천은 pair state 의미를 자동 결정하지 않는다. scalar low-cardinality 후보만 제시하고 union exact2, positive 의미, independence/matched subjects는 preflight/UI 확인으로 남긴다. generic recommendation의 두 열 자동선택은 권고이며 positive를 자동 설정하지 않는다. 테스트는 baseline42 상수 집합으로 numeric gates를 고정하고 새 binary/categorical methods를 별도로 검증한다.
