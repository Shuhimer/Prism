C08-D01 — 고전통계·추론·연구설계

현재 catalog에는 Gantt와 agglomerative clustering이 없고, 분석의 KMeans/DBSCAN/GMM은 계층 merge 구조를 제공하지 않습니다. **Gantt interval chart + agglomerative clustering**을 제안합니다. C07의 정규 시계열 진단과도 다른 목적입니다.

Gantt는 task별 typed start/end, task label과 선택적 resource를 받습니다. Native end≥start, zero-duration milestone, duplicate label을 보존하고 서로 다른 작업을 자동 합치지 않습니다. Point 조건은 원래 task/start/end의 일치 집합입니다. Overlap brush를 지원한다면 start≤window_end AND end≥window_start라는 정확한 닫힌 구간 의미를 써야 하며 시작시간만으로 대체하면 안 됩니다.

Agglomerative는 numeric complete-row cohort·명시 scaler·cluster count와 linkage를 받습니다. Ward는 Euclidean만 허용하고, 다른 linkage/metric 조합은 실제 지원 범위만 노출합니다. Labels·동률 merge 순서는 구현/입력순서에 의존하며 실제 계급이나 확정 집단이 아닙니다. Dendrogram leaf는 관측이라 Agent에 raw identifiers를 노출하지 않습니다.

N² 거리/트리 메모리 비용을 실제 측정해 bounded uniform sample과 full-request budget을 정하고, fit/표시 cohort·source Ns를 구별합니다. 표본은 드문 집단이나 merge topology를 바꿀 수 있으므로 전체 모집단 hierarchy라고 부르지 않습니다. 새 관측 prediction/persistence나 validated cluster-confidence를 제공한다고 주장하지 않습니다.
