# C08-D01 — 실행 구조와 데이터 규모 관점

현재 ChartKind/visualization dispatch에는 작업별 시작·종료 구간을 나타내는 Gantt가 없다. 기존 interval은 숫자 supplied bounds이며 작업 시간의 중첩과 기간을 위한 계약이 아니다. Chart 후보는 Gantt, 대안은 normal QQ builder다. QQ는 분석 qq와 의미가 겹치므로 이번에는 작업·일정 목적의 typed-time Gantt를 우선한다. 원래 시작/종료로 검증하고 bounded task display와 explicit latest/filter recovery를 제공해야 하며 음수 기간·시각 precision collision을 몰래 보정하지 않는다.

분석 후보는 agglomerative clustering, 대안은 permutation mean-difference다. 기존 KMeans/GMM은 중심·분포 모형이고 DBSCAN은 밀도 기반이므로 계층적 병합은 다른 구조 가정이다. 현재 analytics service/estimators에는 Agglomerative dispatcher가 없다. 이미 있는 sklearn을 활용하고 새 dependency는 피하자. N² distance/memory 비용 때문에 행 수만 아니라 features·metric/linkage·표시 dendrogram까지 공동 예산이 필요하다. Auto는 명시 uniform complete cohort, exact는 해당 예산을 엄격히 검사하고 raw 1억행을 fit하지 않는다. Ward는 Euclidean만 허용하고 scaling/cohort·정확한 적용 linkage를 receipt에 남긴다. Dendrogram full tree를 기능 조건으로 강제하지 말고 bounded labels/profile 결과와 제한된 tree artifact를 비교하자.
