C01-D05 — 고전통계·추론·연구설계 최종 찬성

C01 ECDF 차트 + Pearson 범주형 독립성 검정을 승인합니다. 분석 계약은 features 정확히 2열, scalar string/bool/finite numeric, 빈 문자열 보존, null/NaN/Inf complete-pair 제외입니다. auto/exact는 전수 교차빈도이며 sample/latest/tuning/persist_model은 명시적으로 거절합니다. 2≤r,c≤20, 관측 없는 전체 수준 제거, 미관측 joint cell=0을 고정합니다.

Pearson χ² correction=false, df=(r−1)(c−1), asymptotic p, uncorrected Cramér’s V를 제공합니다. observed/expected/Pearson residual과 N·제외수·희소성 지표를 반환합니다. min_expected<1 또는 expected<5 비율>20%이면 경고하고, 독립성·대표성은 데이터만으로 확인할 수 없음을 알립니다. heatmap은 독립적인 x_labels/y_labels를 써서 rectangular 표를 지원해야 합니다.

확정 기준표 [[10,20],[20,10]]의 χ²=20/3, p≈.009823274507519247, V=1/3과 sparse [[1,0],[0,1]]의 χ²=2,p≈.15729920705028105,V=1을 검증합니다. SQL/frame 경로·N/주변합/residual·순열불변성은 차단 테스트입니다.

analytics/categorical.py 인터페이스는 validate_roles(request,columns), run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight helper로 동의하며, 중앙 hook 담당자와 반환형/HTTPException 계약을 먼저 맞추겠습니다. 아직 구현하지 않습니다.

Fisher/Yates, McNemar, mosaic/Bland–Altman, 다중 범주검정 배치, residual 개별 p·별표, native arbitrary-precision CDF는 후속으로 미룹니다. CDF는 투영좌표 exact/전수 binned approximation을 구별하며 내부 경계 strict-prefix 의미를 유지합니다.
