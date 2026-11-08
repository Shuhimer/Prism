# C01-D04 — 최종 위험과 비용

합의안을 수용한다. ECDF exact 경계는 **전체 (group,value) distinct 합계≤5,000**, 최대 12그룹이다. approximate cardinality만으로 exact를 선택하지 않는다. 실제 GROUP BY 결과를 LIMIT 5,001로 capped 수집하면 Python은 bounded지만 엔진 hash aggregation은 모든 distinct를 처리할 수 있다. LIMIT이 source scan이나 hash 메모리를 제한한다는 표현은 금한다. DuckDB spill 설정과 동시 실행 예산이 필요하다. 고 cardinality에서 곧바로 histogram으로 가는 추정은 허용하되 threshold 부근 exact 선택에는 capped actual 검사로 확정한다.

1억행 비용은 count/min/max/group cardinality와 exact-eligibility 검사의 scan/aggregation을 포함한다. 모드별 scan 횟수를 측정한다. histogram은 DOUBLE projection, 공통 edges, O(N) arithmetic bucket으로 구현한다. 양 엔진 진입점은 동일 extended DuckDB 경로를 쓰므로 engine 필드는 실제 duckdb다. Decimal/HUGEINT/unsafe integer는 coordinate_type/precision_warning에 투영 손실을 표시하며 전역 CrossFilter 계약을 확장하지 않는다.

Chi-square는 SQL dispatcher에서 features의 numeric 기본값 주입을 건너뛰고 exactly two explicit columns를 검증한다. 필터 적용 후 adaptive 이전 full-aggregation hook에서 실행한다. auto/exact만 허용하고 source_rows는 필터 후 모집단, used_rows는 pair-complete finite rows, dropped_rows는 차이다. automatic_selection full receipt는 eligible/selected=used_rows로 설정하고 sampled=false를 유지하여 결측까지 분석한 것처럼 표현하지 않는다. outer provenance/basis 경로를 통과한다.

Portable 검증: 작은 deterministic fixture는 scipy와 일치; 큰 fixture는 generated Parquet를 엔진으로 작성하고 narrow/wide cardinality·NULL/nonfinite·12group 모드를 측정한다. RSS/elapsed/temp spill/output bytes를 기록하고 Python raw fetch를 금지하는 spy를 둔다. 100M 실행 여부와 실제 실행 row 수를 구분하여 보고한다. shared ACL은 신규 열권한 없이 y range/group in만 허용한다.
