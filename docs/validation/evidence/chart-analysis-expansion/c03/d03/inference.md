C03-D03 — 고전통계·추론·연구설계 구체 계약

신규 method 식별자는 fisher_exact, 모듈은 fisher.py를 제안합니다. API는 validate_roles(request,columns)->features, run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight(connection,source_sql,request,profile)로 고정합니다. 서로 다른 두 categorical feature와 2×2 양의 주변합, auto/exact 전수만 허용하며 sample/latest/tuning/persist를 거절합니다. preflight는 valid/errors/warnings/valid_rows와 row_levels/column_levels의 typed 결정적 표시순서를 제공합니다. positive token은 사용하지 않습니다.

표준 결과의 첫 Metrics 테이블은 N·제외수·a,b,c,d·p_value·conditional_odds_ratio·odds_ratio_status·ci_lower/upper·각 bound_status·confidence_level=.95를 포함합니다. 두 번째는 observed counts long-form이며 row_category/column_category/value를 유지합니다. plot은 기존 rectangular count heatmap 계약을 재사용합니다. 조건부 OR는 scipy.stats.contingency.odds_ratio(kind="conditional"), CI는 그 객체의 confidence_interval(.95), 양측 p는 scipy.stats.fisher_exact입니다.

∞ 추정치는 value=null,status=infinite로, 무한 상한은 null,status=unbounded로 반환합니다. 0 추정치/하한은 숫자0과 status=zero를 보존합니다. 상태와 방향 설명을 notes 앞부분에도 배치해 접힌 UI가 경계값을 단순 결측으로 오인하지 않게 합니다. OR 방향은 row0 vs row1의 col0/col1 odds이며 실제 row/column labels를 함께 기록합니다.

기준표의 p=.10256410256410256, conditional OR=9.469328919603823, 95%CI=[.5364820878239613,686.4840313168094]를 동결합니다. matching/독립성은 데이터만으로 판정하지 않습니다.
