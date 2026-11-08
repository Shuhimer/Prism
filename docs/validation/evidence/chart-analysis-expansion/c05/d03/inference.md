C05-D03 — 고전통계·추론·연구설계 API 계약

KS method=ks_2samp, module=ks_two_sample.py, 기존 numeric service의 run(frame,request,features,result)를 수용합니다. per-child는 measured feature 하나와 group 두 수준이며 INDEPENDENT batch가1–30features를 실행합니다. metrics의 raw p label은 기존 column_batches.py가 인식하는 정확한 "p-value"여야 Holm 보정이 적용됩니다. 실패 열도 family에 남깁니다.

h.ks_alternative=two-sided/less/greater, h.ks_p_method=auto/exact/asymp를 별도로 기록합니다. 양의 각 집단 N≥1, 동일 상수 D0/p1 허용, no persist/scenario/tuning입니다. Metrics와 안전한 ks_test receipt에 D/p·location/sign·ordered labels·selected N·동률·requested/actual p_method·동일 cohort 범위를 제공합니다. auto는 SciPy의 선택 규칙을 기록하고 exact 계산 실패 후 경고 fallback이 있으면 실제 asymp를 표기해야 합니다.

Source/eligible/selected group Ns는 sampling 전후 adapter가 아는 정보이므로 중앙 selection receipt에 두 group의 counts를 보존하고 최종 child 결과와 연결해야 합니다. Module이 표본 frame만 보고 원집단 N을 추정하면 안 됩니다. ECDF 표시는 thinning하되 실제 최대 gap 위치를 반드시 남기고, D/p는 전체 selected arrays에서 계산합니다.

BA는 signed B−A와 full finite pairs, 기본95% 근사 LoA에 동의합니다. 표시 cap은 default5000/hard20000을 제안하며 통계 N은 불변입니다. normalized/engineering-scale plot과 원단위 tooltip·상태를 함께 제공하고, duplicate-pair 점 선택은 두 원본 조건의 일치 집합임을 표시합니다.
