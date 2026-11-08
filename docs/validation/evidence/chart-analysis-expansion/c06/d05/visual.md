C06-D05 · 탐색적 데이터 분석·시각적 추론

다섯 D04 확인 후 네 실제 응답을 읽고 최종 찬성합니다. Bump는 rank_order='high'|'low', fixed competition ties1,1,3, 20entities/500periods/10000cells, 전체 bounded 기간 표시·숨은 latest/top-k 없음으로 동결합니다. 표시 round 전에 전체 참여 cohort로 rank하고, 없는 entity는null gap이며 numeric/time coordinate 충돌은 거절합니다.

구현 지시 후 bump.py와 전용 dashboard 테스트를 맡겠습니다. Native Integer/Decimal 집계의 순위 정밀도를 우선하고 원단위 value text/status·집계 N·tie/participant count를 제공하겠습니다. 선택은 원래 period/bucket AND entity입니다. Metric-invalid 원행이 있으면 선택은 그 기간·집단의 원행까지 포함할 수 있으므로 valid count와 제외수를 구분해야 합니다. Rank축 brush를 measure range로 만들지 않습니다.

수용 검사: high/low·1,1,3·missing gap·NULL/literal entity, cap 경계와 filter/grain 복구, native HugeInt/Decimal rank와 overflow 상태, numeric/time/DST/coordinate collision, 두 조건 재조회 및 실제HTTP/양 엔진·공유 역할입니다. 1M shape probe는 기술적 근거일 뿐 SLA가 아닙니다.

Welch의 centered/scaled+Decimal summaries, table-first/plotNone, n0/short/zero를 포함한 descriptives/unavailable와 모든30열 Holm family를 지지합니다. 큰 offset은 원래Float64의 Decimal 참조로 검사하고 입력값 자체가 합쳐진 변환까지 불변을 요구하지 않습니다. Bounded overview+권한 확인 후 실제 batch길이로 검증하는 column_index detail 계약에도 찬성합니다. 승인된 C05 residue 수치 정제는 이 투표 후 별도로 수행하겠습니다.
