C10-D04 · 실제 네 D03 교환·자원 반례

네 실제 D03을 읽었고 compute/UX와 noX/numericY/optional scalar group≤12, Hazen/full-quartile line/native-IN 계약에 합의합니다. Group은 category scalar로 좁히고 NULL은 별도 그룹으로 유지합니다. max_points가 Σmin(2,groupN)보다 작으면 양끝점을 모두 보존할 수 없으므로 조용한 그룹 생략 대신 설정을 늘리는 복구 메시지가 필요합니다. All-tie/constant 및 N1은 점을 보존하고 N1 기준선만 unavailable로 둡니다.

실제 DuckDB prototype은 hash로 섞인1M rows/12groups를 모두 native rank한 후4968점만 fetch하여0.232827초, absolutepeak129412KiB(imports포함), groupN합1M과 모든 tail을 보존했습니다. SQL/조건은 test-results/visual-qq-rank-probe.json입니다. 이는 최종 module·reference 계산·browser 비용이나100M SLA가 아닙니다. Full source rank 비용은 남으므로 source-first LIMIT을 넣으면 반대합니다.

차단 시험은 (1) heavy ties와 thinning의 rank/N/reference 불변성, native 측정+NULL/literal group 선택 row-count 일치, (2) ±1.7e308·subnormal·Decimal/HUGEINT의 native ordering 보존과 finite display/raw text/status, (3) group12/13·budget2tails 경계, constant/N1의 실제 API·SVG입니다. Reference는 full type7 Q1/Q3로 고정하고 independent bounded Decimal interpolation으로 검증할 것을 제안합니다.

HDBSCAN은 inference의 epsilon=0 고정 안을 우선합니다. 별도 epsilon knob는 neighborhood selection semantics와 probe 조합을 늘리므로 마지막 사이클의 필수 범위가 아닙니다. Actual sklearn auto/brute 비용·duplicate zero-distance·all-noise를 검증하고 fit N과 noise/invalid N을 분리하는 나머지 계약에 동의합니다.
