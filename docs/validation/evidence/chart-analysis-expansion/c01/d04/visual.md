C01-D04 · 탐색적 데이터 분석·시각적 추론

총 (group,value)≤5,000점으로 예산을 정정합니다. 그 이상은 전집단 공통 경계의 근사 모드로 수용합니다. 다음 세 검증은 차단 조건입니다.

1. 정밀도·극단 경계: DECIMAL의 인접값, 2^53±1, HUGEINT, ±1.7e308, ±Inf/NULL을 섞어 valid/excluded와 집단별 마지막 CDF=1을 확인합니다. DOUBLE 투영으로 합쳐진 동률은 count에 모두 포함해야 합니다. 근사 경계가 finite·단조인지, 내부경계 동률은 다음 bin에 포함되어 그 경계의 prefix에서는 제외되는지 검사합니다. 각 선택의 재조회 count가 cumulative_count와 정확히 같아야 합니다. low==high는 단일 exact 점으로 처리하고 중복 경계를 만들면 실패입니다.

2. 그룹·분모: 그룹 NULL, 문자열 '(결측)', 빈문자열, 문자열 'null'을 함께 넣고 집단이 합쳐지지 않아야 합니다. NULL을 포함하는 계약이면 typed predicate가 해당 NULL만 선택해야 합니다. 각 집단의 sum(count)=valid_rows, cumulative_count/valid_rows=value, 마지막1을 확인하고 dashboard 필터 후 다시 확인합니다. JSON의 group 라벨은 presentation일 뿐 선택 키로 재사용하면 안 됩니다.

3. 예산·χ² 진입: 5,000/5,001 총점과 12/13집단, 큰 N·작은 cardinality에서 bounded 결과와 원본행 무샘플 집계를 확인합니다. χ² 숫자코드·bool·공백문자·'NA' literal은 범주로 유지하고 실제 NA/Inf만 제외합니다. sample/latest는 실행 전에 거절하며 결과/agent/UI preflight의 n과 exclusions가 같아야 합니다.

최종 변경 필요: 공통 service에서 typed 그룹값으로 먼저 선택을 만들고 display_categories는 마지막에 적용해야 합니다(charts.py:display_categories). NULL 그룹을 조용히 제거하면 안 되며 포함/제외 정책을 메타에 기록합니다. 0 anchor는 합성점으로 표시하고 선택을 비우거나 disabled 처리해야 합니다. 자동근사 배지를 dashboard에서도 보존하고 tooltip의 < / ≤, 분모 n, prefix 선택 설명을 출력합니다. χ²는 adaptive·numeric gate 이전 전용 라우트, expected<1/20%초과<5 경고 및 correction:false를 필수로 합니다.
