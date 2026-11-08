C06-D03 — 고전통계·추론·연구설계 API·수식

module=welch_anova.py, method=welch_anova입니다. 독립 열배치 뒤 validate_roles(request,columns), run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight(...)의 full numeric dispatch를 사용하고 categorical registry에는 넣지 않습니다. auto/exact 전수, no sample/latest/persist/scenario/tuning, metric raw label=p-value를 유지합니다.

Group universe는 유효한 nonmissing/finite scalar group ID 전체입니다. 어떤 feature가 한 집단에서 전부 결측이면 그 집단 n0도 요약에 남기고 short group으로 처리합니다. 구조상2–20groups·역할·모드가 유효하면 preflight.valid=true이며 n<2 또는 variance0은 warnings/test_status와 descriptive-only 실행을 허용합니다. zero/short를 조용히 제외하지 않습니다.

각 그룹 wi=ni/si², ri=wi/Σw, weighted_mean=Σri·mi, S=Σ(1−ri)²/(ni−1)입니다. F=[Σwi(mi−weighted_mean)²/(K−1)]/[1+2(K−2)S/(K²−1)], df1=K−1, df2=(K²−1)/(3S), p=F.sf를 사용합니다. Decimal 기반 summaries/정규화 weights로 계산하며 groupwise stable centered/scaled moments가 입력입니다.

welch_test receipt는 F/df1/df2/p/p_status/test_status·전체 N·group_count·모든 group n/mean/variance/status/eligibility·invalid_groups와 full receipt를 담습니다. test_status는 computed/unavailable_group_size/unavailable_zero_variance/unavailable_numerical이며 pNone을0으로 바꾸지 않습니다. Group source/valid/excluded Ns, source precision·원단위 overflow 상태를 보존합니다. 일반 eta²나 자동 post-hoc은 추가하지 않습니다.
