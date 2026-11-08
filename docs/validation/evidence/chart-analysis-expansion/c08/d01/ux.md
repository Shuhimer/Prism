C08-D01 — BI UI/UX·접근성·인지부하

현재 builder는 점·순위·분포·수치 범위·OHLC를 다루지만 작업별 실제 시작–종료와 겹침을 읽는 Gantt 목적이 없습니다. Gantt를 지지합니다. Task label / Start / End, optional resource를 역할로 구분하고 typed time·IANA 표시는 기존 시각 계약을 재사용합니다. 중복 task명을 합치지 않고 개별 interval을 별도 lane으로 보존하며 zero-duration milestone은 별도 모양으로 표시해야 합니다. 원래 start/end/task 조건을 클릭하되 overlap brush를 단순 시작 범위로 바꾸는 것은 거부합니다. 전체 bounded interval과 범위/resource 필터 복구를 제공하고 숨은 random/latest 표시는 하지 않습니다. 현재 interval band와 검색 설명을 구분해 “프로젝트·작업 기간”을 찾게 합니다.

분석은 agglomerative clustering을 지지합니다. KMeans/GMM/DBSCAN이 없애지 못하는 계층적 병합·linkage 비교 목적입니다. numeric features, cluster count, linkage/metric의 지원 조합과 표준화를 명시하고 Ward에는 Euclidean을 고정해야 합니다. 임의 대규모 raw tree를 UI로 보내지 말고 bounded cohort의 적합N/원본N과 명시 sample receipt, 군집별 aggregate를 우선합니다. 병합거리와 membership 확률을 혼동하지 않고 tree cut은 모델 신뢰도가 아니라는 설명을 둡니다. 작은 결과 위젯은 군집별 N/해석 가능한 projection 우선, 추가 진단은 한 disclosure로 묶습니다. Alternative QQ는 기존 분석이 있어 후순위이며 network는 별도 edge-role 설계가 필요합니다.
