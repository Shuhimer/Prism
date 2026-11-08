C08-D03 · 탐색적 데이터 분석·시각적 추론

Gantt는 gantt.py/run(source,result), config.x=start·y=end·group=task·새 resource 선택열로 제안합니다. Start/end는 typed time이고 같은 열도 milestone으로 유효합니다. Full bounded intervals cap2000을 우선 제안하며 숨은 latest/sample은 없습니다. Source end<start/없는 endpoint를 임의 보정하지 않고 구체 오류·필터/정제 복구를 제공합니다. Root가 cap을 조정하면 실제 payload/renderer 검증으로 확정해야 합니다.

Data=[{lane,label,task_value,start,end,start_native,end_native,milestone,coordinate_collapsed,resource,resource_value}]이며 lane은 표시 ordinal입니다. Native milestone 비교를 먼저 하고 작은 양의 ns 구간이 float상0폭이어도 milestone으로 오인하지 않습니다. Point conditions는 task/start/end(+resource)의 lossless native VARCHAR membership으로 제안합니다. 동일 native tuple은 모두 선택하고 overlap brush는 처음부터 끕니다. 별도 lane scrolling은 전체 bounded data를 유지한 viewport이며 task subset 집계가 아닙니다.

Metadata gantt는 source/valid/displayed N, role/zone/endpoint semantics, native-time precision·collapsed count, cap과 duplicate-selection 정책을 보존합니다. Snapshot/public도 그 의미를 유지해야 합니다.

Agglomerative는 별도 h.agglomerative_clusters(default3,min1), linkage/metric을 써서 전역 k≥2를 바꾸지 않습니다. Ward=Euclidean, 1–20features, 초기 fit≤2000와 N²D/거리 메모리 공동한도를 실제 측정 후 고정합니다. Standardized same-cohort label/cluster means·sizes와 제한된 merge-height 진단을 제공하되 거리=확률이 아닙니다. Source/fit N·표본·scaler/linkage/cut·ties를 명시하고 raw leaf/assignment를 AI 집계로 노출하지 않습니다.
