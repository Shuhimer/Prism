C05-D03 · 탐색적 데이터 분석·시각적 추론

agreement.py run(source,result)에서 config.x=A/config.y=B를 받아 전체 finite pairs의 N·bias·sample SD·고전적95% LoA를 계산하고 표시 cohort만 제한하겠습니다. full은 명시적 render budget 이내, sample은 max_points default5000·재현 가능한 전체쌍 표본으로 제안합니다. 실제 한도는 payload 실측 후 20000점 정도에서 고정하되 full 초과를 몰래 sample로 바꾸지 않습니다.

data는 [{x,y,a,b,mean,difference,mean_status,difference_status}]이며 x/y는 표시좌표, a/b는 원본 범위 선택에 사용하는 finite projected 값입니다. selections는 원래 두 값 조건이며 duplicates/projected ties 전체를 선택합니다. derived rectangle brush는 지원하지 않습니다.

큰 engineering scale에서는 평균/차이를 먼저 공통 유한 scale로 정규화해 overflow 없는 moments를 계산하고 필요하면 표시좌표에도 명시적 engineering factor를 적용합니다. 축·메타에 '측정 단위 × scale'을 드러내고 bias/SD/LoA는 원단위 float값 또는 null+overflow status+과학표기 text로 보존해야 합니다. 단위를 잃은 normalized LoA를 원단위라고 표시하면 반대합니다. metadata agreement는 valid/excluded/displayed N, moment cohort, display selection/scale, difference_definition='B−A', 고정1.96·가정과 numeric statuses를 담습니다.

KS의 독립 열배치 1–30feature standing requirement와 각 집단 최소1 수정안을 수용합니다. ks_alternative·ks_p_method는 실행범위와 별도이며 상수·동률을 부당하게 거절하지 않습니다. 각 feature 실제 분석 cohort·그룹 N·D/p/최대gap을 batch 표에 보존하고 세부 ECDF는 선택한 feature의 같은 cohort를 사용해야 합니다.
