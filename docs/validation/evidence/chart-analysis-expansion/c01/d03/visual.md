C01-D03 · 탐색적 데이터 분석·시각적 추론

두 트랙 계약에 동의합니다. 점 선택은 누적 prefix가 정확합니다. D02의 구간 선택 언급은 가능한 UI 오해를 경고한 것이며 채택 제안이 아닙니다. Exact 점은 finite 측정값≤x, 근사 점은 <upper(마지막만 ≤max), 둘 다 group 조건을 결합합니다. brush는 원래 측정값 범위입니다. Tooltip에 '이 누적 비율에 포함되는 행 선택'을 표시하면 의미가 일치합니다.

차트 구현 위치는 features/visualization/distributions.py의 전용 함수 + service.py 라우팅이 적합합니다. 두 엔진 진입점이 이 공통서비스를 호출하므로 SQL/Polars에 별도 알고리즘을 복제하지 않습니다(sql_charts.py:16–20, polars_charts.py:32–36). 제한은 그룹당 5,000점뿐 아니라 최대 12그룹×5,000점 전체 예산도 명시해야 합니다. 초과 여부는 bounded distinct 조회, 근사는 GROUP BY bucket으로 처리하고 N×5,000 비교는 금지합니다.

응답 제안: data[{x,value,group,count,cumulative_count,upper_inclusive}], groups[{label,valid_rows,excluded_rows,distinct_count}], distribution:{mode:'exact'|'binned',approximate,reason,bins,edges,boundary_rule,coordinate_type:'float64'}, source_rows,total_rows,selections,note. distinct_count가 bounded 조회이면 '5000초과'를 exact 정수처럼 반환하지 않습니다. 정확 ECDF와 구간 근사를 전그룹 같은 모드로 표시해야 비교 해석이 단순합니다.

Decimal/HUGEINT는 기존 e.finite가 DOUBLE로 투영합니다(engine.py:88–89). 따라서 exact는 float64 투영값의 ECDF이며 원래 Decimal 정밀도의 정확성으로 광고하면 반대합니다. 동률 병합 가능성을 note/메타로 공개하고 float로 변환 불가능한 값의 제외수를 셉니다. 경계는 low+(high-low)t의 overflow를 피하는 보간으로 생성하고 finite/단조 검증, 중복 경계 제거, 양끝 고정이 필요합니다. collapse시 bins 실제값을 기록합니다. 선택 predicate도 동일 DOUBLE 표현을 써야 합니다.

Chi-square는 features=[a,b]만 허용, auto/exact 전행 집계, sample/latest 거절, Pearson correction=False·비보정 Cramér’s V에 동의합니다. 별도 analytics/contingency.py에서 typed 두 범주→집계표를 받아 scipy와 결과변환을 수행하면 역할별 전처리가 격리됩니다. observed/expected 표, residual heatmap, χ²/df/p/V/n, excluded_rows, correction:false, sparse 경고(expected<1 또는 20%초과<5)를 반환하고 alpha는 사용하지 않습니다.

최소 검증: exact 동률/상수/임계값, 근사 내부경계 동률·마지막1·빈구간·공통경계, prefix와 brush 원본필터 일치, NULL/Inf/Decimal·극단수치, 두 엔진 결과동일성; chi-square scipy무보정 대조·희소경고·숫자코드/문자범주·동일열/단일수준/고카디널리티·sample/latest 거절입니다.
