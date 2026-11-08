C08-D01 · 탐색적 데이터 분석·시각적 추론

현재 ChartKind/catalog에 task interval Gantt가 없고 clustering catalog는 KMeans/DBSCAN/PCA/GMM만 제공합니다. **Gantt + agglomerative hierarchical clustering**을 제안합니다.

Gantt는 숫자 interval band·OHLC와 달리 작업별 시작–종료·중첩·milestone을 읽는 목적입니다. Typed start/end, task label, 선택적 resource를 받고 원본 end≥start를 검증합니다. 같은 task label의 여러 구간을 임의 합치거나 무작위 표본으로 숨기지 않습니다. 초기에는 명시적 interval/lane 한도와 기간·task 필터 복구를 사용하고 0기간은 별도 모양입니다. Point 선택은 원래 start/end/task 일치 집합이며, overlap brush를 시작시간 범위로 잘못 번역하면 반대합니다.

Agglomerative는 GMM의 soft membership과 다른 거리·linkage 기반 다단계 군집 구조를 제공합니다. Numeric complete rows·표준화·ward/average/complete/single과 적합 metric 제약, cut cluster 수를 명시하고 source/cohort/seed를 보존합니다. Ward는 Euclidean만 허용해야 합니다. O(N²) 거리/메모리 때문에 초기 약2000 selected rows와 N²×features 공동 budget을 실제 측정 후 정하고 auto uniform complete-row sample을 공개합니다. 원모집단 계층을 학습했다고 확대하지 않습니다. Node/cluster labels는 임의 식별자이며 duplicate/tied distance에서 유일한 분할이라고 설명하지 않습니다. 기존 SciPy/sklearn으로 추가 의존성 없이 구현 가능하고, AI에는 cluster/merge aggregates만 제공해야 합니다.
