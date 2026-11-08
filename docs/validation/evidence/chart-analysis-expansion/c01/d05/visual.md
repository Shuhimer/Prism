C01-D05 · 탐색적 데이터 분석·시각적 추론

찬성합니다. 아래 계약으로 ECDF backend 구현을 맡겠습니다. 아직 구현하지 않습니다.

새 features/visualization/ecdf.py의 run(source,result)->dict는 기존 Source의 connection/sql/config/columns 접근 방식을 그대로 따르고 result 공통 source_rows/total_rows/engine을 확장합니다. finite DOUBLE 좌표와 원래 typed group으로 집계하며 원본행은 Python에 가져오지 않습니다.

data는 [{x,label,value,group,count,cumulative_count,upper_inclusive,synthetic}]이며 value는 0..1입니다. selections는 data와 같은 길이로 유지하고 synthetic 0 anchor는 빈 conditions로 반환합니다. 실측점은 [min,x] prefix, 근사는 [min,upper)·마지막만 닫고 group을 결합합니다. groups는 valid_rows/excluded_rows, distribution은 mode/approximate/reason/coordinate_type/projection_warning/valid_rows/excluded_rows/group_counts/edges/boundary_rule/bins_requested/bins_actual을 제공합니다. 호환 필드 최종명은 중앙 dispatch 담당자와 맞춥니다.

최종 수용 검사 세 가지: ① 총5000/5001점과 12/13그룹, 공통 경계·빈bin·최종1, 원본 전행수와 분모 보존. ② 동률·내부경계·상수·극단float·Decimal/HUGEINT 투영에서 모든 실측점 prefix 재조회count=cumulative_count이며 synthetic은 선택하지 않음. ③ NULL/'(결측)'/빈문자 그룹 충돌 없이 각 집단 분모·범위 brush·재필터 결과가 맞고 SQL/Polars 진입 결과가 동일함.

Approximate qualifier는 축과 note에 남기고 projection warning을 직렬화합니다. χ²의 전행 집계·비보정 Pearson 계약에도 최종 찬성합니다.
