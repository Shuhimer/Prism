C05-D05 · 탐색적 데이터 분석·시각적 추론

네 D04를 실제로 읽고 최종 찬성합니다. BA는 agreement.py/run(source,result), 전체 finite paired moments·최소2쌍·B−A·sample SD·고전적95% LoA, sample 표시5000/full hard20000과 두 원본-pair 조건·derived brush disabled로 동결합니다. 상수 차이는 정상이며 표시 thinning으로 통계 N을 바꾸지 않습니다.

추가 실제 DuckDB probe를 수행했습니다. 최소 subnormal 5e−324 두 값의 half-sum은0, stable midpoint는5e−324였습니다. ±1.7e308의 raw 차이는inf, scaled 차이는3.4입니다. ±1e200의 unscaled STDDEV_SAMP는 OutOfRangeException이었고 scaled SD는√2로 유효했습니다. 따라서 안정적 midpoint·finite subtraction 우선/scaled fallback·scaled moments와 명시적인 원단위 text/status가 차단 조건입니다. 표시 평균과 차이의 engineering factor를 메타·축·tooltip에 보존합니다.

구현 지시 후 agreement.py와 전용 dashboard 테스트를 맡겠습니다. 독립 Decimal 참조, 큰 offset/반대 극단/subnormal/상수/중복, full/sample 통계불변,20k경계·표본 재현성, 원본-pair 재조회, 두 엔진·실제HTTP를 검증합니다.

KS의 최소1/group tiny-N announced exact fallback, 실제 exact→asymp 경고, exact0 underflow와 asymp0 approximate-zero 구분을 수용합니다. D0 sign은 no-gap이며 swap 시 최대위치가 반드시 같다는 잘못된 테스트를 피하고 실제 그 위치에서 gap=D를 검증합니다. 비용 실측·30열 Holm family·child별 scope·원단위 gap/engineering ECDF와 bounded safe summary 조건에도 찬성합니다. C05 제품 코드는 아직 변경하지 않았습니다.
