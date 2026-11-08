C08-D05 · 탐색적 데이터 분석·시각적 추론

All-five D04 확인 후 네 실제 응답을 읽고 Gantt+agglomerative에 최종 찬성합니다. Gantt는 x=start/y=end/group=task/resource, full2000 intervals·숨은 latest/random 없음, typed native end≥start와 missing/reversed endpoint 오류·정제 복구로 동결합니다. Same-column milestone·중복 task의 개별 lane, native positive인데0폭으로 투영된 collapsed interval은 별도 표시합니다.

구현 지시 후 gantt.py와 전용 backend/chart 테스트를 맡겠습니다. Native CAST VARCHAR task/start/end/resource IN 조건으로 정확한 tuple 중복을 모두 선택하고, lane ordinal을 row ID로 부르지 않습니다. Overlap brush는 없으며 viewport scroll은 전체 bounded data를 유지합니다. Native ns replay·2000/2001·timezone/DST/DATEUTC·NULL/literal labels·missing/reversed·milestone/collapsed·API/양 엔진/선택 권한 및 payload를 검증하겠습니다. UX의 prototype500/2000 비용은 최종 production renderer 검증을 대체하지 않는다는 조건도 수용합니다.

Agglo는 canonical agglomerative_clustering/agglomerative.py, numeric1–20features·별도 cluster1–20·fixedstandard·지원10 linkage/metric 조합, Ward Euclidean·cosine centered-zero 거절로 확정합니다. Fitcap2000·N²D≤100M·64MiB distance proxy는 측정 기반 예산이지 SLA가 아닙니다. h.seed는 uniform cohort에만 실제 적용하고 deterministic estimator에 가짜 random_state를 붙이지 않습니다. Exact는 축소하지 않고 sample/source Ns를 공개합니다.

Same-cohort permutation-aware partition/merge reference, K1/constant/tie caveat와 bounded profile/merge aggregates·raw leaf/assignment 비노출을 유지합니다. C08 제품 코드 변경은 아직 없으며 명시 trigger를 기다립니다.
