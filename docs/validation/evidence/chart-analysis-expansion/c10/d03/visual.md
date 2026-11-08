C10-D03 · 실행 가능한 chart/result 계약

차트 kind=qq, module normal_qq.py/run(source,result)를 제안합니다. Numeric y 한 개, optional scalar group 최대12개(NULL도 별도 identity), x 입력 없음입니다. max_points 기본5000/상한20000의 deterministic display budget만 두고, source sampling/point_mode를 재사용하지 않습니다. Full finite measurement N·group N를 먼저 집계하고 native order의 ROW_NUMBER/COUNT를 SQL에서 계산합니다. N≤budget이면 모든 rank, 초과하면 그룹별 tail 두 개를 우선 보장한 비례 quota의 균등 target ranks를 bounded 생성·join합니다. SQL 전체 정렬/외부 spill 비용은 명시하며 Python 전체수집은 없습니다.

Hazen p=(rank−.5)/groupN, theoretical x=normal.ppf(p), observed y는 원 단위의 engineering coordinate입니다. Reference line은 full population linear-interpolated quartile Q1/Q3를 normal quartile에 연결하는 한 정책으로 고정하고 estimator/fit 명칭을 공개합니다. Constant group은 flat line/diagnostic warning이며 N1이면 선은 unavailable로 두고 점은 보존합니다.

Result data[{x,y,rank,group_n,observed,observed_text,observed_status,group,label}], selections는 원 측정값 native-IN AND optional group-IN입니다. Native numeric key는 Float±0 aliases를 포함하고 Decimal/HUGEINT를 DOUBLE predicate로 바꾸지 않습니다. 동일 측정값의 모든 ties를 선택하며 row identity는 주장하지 않습니다. qq metadata에는 full/excluded/display Ns, positions/thinning/refline/scale/precision 정책, reference segments와 group receipt를 둡니다. Theoretical-X/derived brush는 비활성화합니다.

HDBSCAN은 sklearn API의 min_samples가 자신을 포함하는 실제 규약을 receipt에 명시하고 fixed standard Euclidean으로 좁힙니다. Min-cluster-size/min-samples/eom|leaf/allow-single-cluster만 독립 controls로 두며 GMM/agglomerative 필드를 재활용하지 않습니다. 실제 N²D/memory probe 이후 상한을 확정하고 all-noise·one-cluster·0-distance duplicates 상태를 보존합니다.
