C09-D03 · 탐색적 데이터 분석·시각적 추론

Network는 network.py/run(source,result), x=source/group=target/y=optional numeric weight로 제안합니다. No weight=count, weight=sum(nonnegative finite), 다른 집계는 첫 범위 밖입니다. Null/nonfinite node ID·missing/nonfinite/negative weight는 오류+필터/정제 복구로 두어 관계를 몰래 삭제하지 않습니다. Blank ID는 quoted literal로 유지합니다. Numeric ID는 native Decimal canonical token, boolean/string은 별도 type tag로 구분하며 양쪽 역할의 같은 typed identity는 같은 node입니다.

Full cap100nodes/1000aggregated directed edges, 숨은 top-k/sample 없음입니다. Nodes는 canonical ID 정렬의 deterministic circle이며 layout 거리는 데이터 거리/인과가 아닙니다. Reciprocal edges와 self-loop를 데이터에 보존하고 renderer에서 명시적으로 구별합니다. Self-loop를 조용히 없애면 반대합니다.

Result는 nodes[{id,label,type,count}], data/edges[{source,target,value,value_text,value_status,count,self_loop,reciprocal}], parallel selections입니다. Edge selections는 원래 source AND target의 lossless role-key IN 조건입니다. Canonical node token을 원자료 값처럼 필터에 넣지 않습니다. Node는 information-only이며 incident OR/brush는 없습니다. Metadata network에 role/type/cap/N·weight/layout·identity·node-interaction 정책을 남깁니다.

Bootstrap는 bootstrap_mean_ci, h.bootstrap_resamples와 h.bootstrap_ci_method=percentile|basic, 기존 confidence_level·실제 seed를 제안합니다. 1–30 independent feature의 B×N×F budget은 batch 분할 전 실제 family 크기를 반영해야 합니다. Chunked replicate bank에서 여러 confidence level을 계산하고 pointwise CI만 반환합니다. Basic interval은 원자료 범위를 넘어갈 수 있으므로 극단 raw bounds의 text/overflow 상태를 보존하며 강제 clipping하지 않습니다. CI-only이므로 p/Holm는 적용하지 않습니다.
