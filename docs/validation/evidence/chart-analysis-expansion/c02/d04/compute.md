# C02-D04 — 적대적 검토

남은 위험을 다음 gate로 제안한다.

1. **토큰은 해석만 한다.** positive token을 SQL expression/컬럼/허가값으로 사용하지 않는다. canonical decode 후 실제 pair-complete typed union과 비교한다. bool true, numeric 1, string '1'을 합치지 않고 int/float/Decimal의 동일 수치만 canonical numeric으로 맞춘다. 잘못된 JSON/비정규 token/선택 범위에서 사라진 positive는 422다. token/level payload에 명시 길이 예산을 두어 두 범주라도 매우 긴 문자열이 preflight를 무제한 키우지 않게 한다.
2. **발견 범위는 분석 범위다.** preflight.levels와 N은 unfiltered preflight임을 UI가 밝힌다. 실행 필터가 union을 한 상태로 줄이면 실행에서 다시 검증하고 실패해야 한다. 이전 preflight positive를 무조건 신뢰하지 않는다. 상수 열 하나는 허용하지만 전체 union은 exact2여야 한다. 모델링상 같은 subjects/같은 코딩은 데이터만으로 증명할 수 없으므로 가정 안내를 유지한다.
3. **수치 안정성:** dumbbell normalized mean은 ±1.7e308, 모든0, tiny subnormal, cancellation fixture를 통과해야 한다. Δ overflow는 endpoints를 숨기지 않고 null/status로 보존한다. 프런트가 null delta를 0으로 바꾸지 않아야 한다. mean 차이와 average paired differences의 overflow 동작을 혼동하지 않는다.
4. **출력과 권한:** 모든 source category(완전쌍0 포함) 201개 capped 검사 후 200 제한을 적용한다. 제외 category metadata에는 count와 범위를 명확히 적고 endpoint로 새 row predicate를 만들지 않는다. McNemar는 fixed analysis snapshot이며 shared dashboard가 positive token을 필터권한으로 해석하지 않는다.

중앙 회귀 gate는 baseline42를 고정하고 C01 chi-square를 별도 보호한다. 집계 four cells·bounded201 groups만 Python 수집하며 engine hash/spill 비용을 숨기지 않는다.
