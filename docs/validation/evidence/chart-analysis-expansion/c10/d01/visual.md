C10-D01 · 탐색적 데이터 분석·시각적 추론

추가 차트는 **정규 Q–Q builder**, 분석은 **HDBSCAN**을 제안합니다. `backend/app/exploratory.py:29`에는 이미 probplot 기반 qq 분석이 있지만 `backend/app/charts.py` ChartKind와 `frontend/src/catalog.ts`의 builder에는 없습니다. 따라서 새로운 검정이 아니라 저장·대시보드·필터 맥락에서 관측 분위수의 꼬리/비대칭을 비교하는 chart 목적입니다. 한 numeric 측정값과 optional group, 정규 theoretical quantile·원 측정 분위수, full finite rank/N와 bounded display를 분리해야 합니다. Derived theoretical-X brush는 허용하지 않고 관측값 point/range 선택만 원 자료와 일치시킵니다. Constant data는 정규성의 증거가 아닌 평평한 관측 분위수로 설명합니다. 극단 단위의 표시와 duplicate/tie 선택을 시험해야 합니다.

HDBSCAN은 `features/analytics/catalog.py`의 GMM/DBSCAN/agglomerative 사이에서 밀도 변화·noise를 탐색하는 빠진 목적입니다. 기존 sklearn 지원을 재사용하고 numeric joint complete cohort·scaling·실제 최소 cluster/sample 조건과 bounded N²D/memory 비용을 노출합니다. Min-cluster-size가 맞지 않는 cohort 축소를 조용히 하지 않습니다. All-noise와 한 cluster도 유효한 결과이며 membership을 calibrated confidence로 부르면 반대합니다. HDBSCAN 이름만 추가하고 기존 DBSCAN을 재라벨링하거나 raw leaf-ID hierarchy를 공개하는 범위는 수용하지 않습니다.
