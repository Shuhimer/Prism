# C05-D04 — 실제 D03 교환과 비용 반례

다섯 D03과 네 응답을 읽었다. Numeric service/독립 ColumnBatch, raw metric label='p-value', BA default5000/hard20000와 원본-pair point selectors를 수용한다. Selection에는 KS에만 optional group counts를 붙이고 baseline receipt는 바꾸지 않겠다. 고정2그룹 source/eligible/selected Ns는 adapter가 전달해야 한다. Decimal/HUGEINT group keys는 stratification에서 문자열 lossless key, bounded training projection에서는 Arrow→pandas로 보존하여 fetchdf의 Decimal→float 병합을 피한다.

실제 SciPy1.18.1 임시 벤치: small-D 5000/5000 exact .0091s/asymp .0060s, 4999/5001 two-sided exact .0047s/asymp .0061s. 그러나 coprime one-sided exact는 less .466s/greater .307s 후 **실제로 asymp로 fallback 경고**를 냈다. requested/applied method 분리는 필수다. JSON은 test-results/compute-ks-cost-probe.json이며25M product 내 관측이지 SLA가 아니다.

Inference의 min1 asymp NaN 반례를 수용한다. 유한 D인데 p가 nonfinite면 작은 cohort에서 exact fallback과 실제 모드/경고를 기록하자. Asymp0은 작은 N의 근사-support zero일 수도 있어 모두 underflow라 부르면 틀린다. Exact0과 asymp0의 status를 구분해야 한다. D0의 sign/location은 유일한 차이 방향이 아니므로 'no gap'으로 설명한다. ECDF thinning은 max-gap 위치를 보존하고 tie 경고를 전달한다.

BA engineering factor는 축/원단위 tooltip/status에 함께 기록하며 LoA를 CI로 바꾸지 않는다. 같은 원본쌍 클릭이 중복행 전체를 선택하는 권한 계약과 derived brush disabled를 UI/공유 snapshot에서도 보존한다.
