# C05-D03 — 중앙 API·범위 계획

canonical ks_2samp/ks_two_sample.py의 numeric service run(frame,request,features,result)에 동의한다. INDEPENDENT에 등록해 1–30 features를 각자 계산하고 ColumnBatch/Holm을 보존한다. GROUPED의 exactly2/min1 per group를 method-specific 예외로 두며 기존 Mann–Whitney/다른 검정의 최소 N·variation 규칙은 바꾸지 않는다. 같은 값의 constant two-group D0/p1은 정상이다.

별도 h.ks_alternative(two-sided/less/greater), h.ks_p_method(auto/exact/asymp)를 제안한다. model execution_mode와 섞지 않는다. scope cap10k total, within-group complete-row uniform sampling, source/eligible/selected group Ns를 반환한다. SQL projection은 측정 feature+group만 포함하고 unrelated target/order/event는 제외한다. no persist/scenario/tuning는 global saved-scenario shortcut 앞에서 검증한다. Preflight는 그룹/finite counts와 예정 cohort만 확인하며 SciPy 검정을 실행하지 않는다.

BA는 bland_altman kind, distinct numeric A=x/B=y, summary 전수+point-mode display를 분리한다. defaultsample5000, explicit full은 기존 server hard cap 내에서만 허용하자. max_points는 summary N을 바꾸지 않는다. point predicates는 원래 A/B 좌표 두 개이며 brush metadata는 disabled다. derived mean/difference가 원본 range가 되지 않도록 catalog/selection_roles/UI가 함께 맞아야 한다.

D04에서 5000/5000 및4999/5001 small-D exact/asymp를 실제 timeout-bounded 임시 subprocess로 측정한다. 10k total은 n1×n2≤25M 상한을 주지만 wall-time SLA가 아니다. 요청·적용 p 모드, numerical fallback과 ties 경고를 별도 기록하고, plot thinning으로 D/location/sign을 바꾸지 않는다.
