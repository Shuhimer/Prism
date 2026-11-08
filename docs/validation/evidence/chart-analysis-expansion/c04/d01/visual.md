C04-D01 · 탐색적 데이터 분석·시각적 추론

세 범주형 사이클 뒤에는 OHLC/candlestick + Gaussian mixture를 우선 제안합니다. 현재 ChartKind/catalog에 candlestick이 없고 분석은 kmeans/dbscan/PCA만 제공해 연속형 자료의 확률적 소속을 설명하지 못합니다(charts.py, analysis.py clustering 분기, analytics/catalog.py).

Candlestick은 미리 집계된 typed timestamp + open/close/low/high 네 수치열부터 지원하는 것이 해석이 안전합니다. y=open, secondary_y=close, lower/upper=low/high를 재사용하고 low≤min(open,close)≤max(open,close)≤high를 검증합니다. 같은 timestamp의 여러 행은 자동 평균내지 않고 별도 order/cohort를 요구합니다. 시간 오름차순, 실제 간격, timezone, 완전·유효 candle N/제외수를 보여야 합니다. 색만으로 상승/하락을 구별하지 않고 tooltip·표에 방향과 네 값도 제공합니다. 대안 단일 측정의 시간버킷 OHLC는 동일시간 동률에서 open/close를 정의할 순서 키가 추가로 필요하므로 뒤로 둡니다.

GaussianMixture는 최소2개 수치 features, complete rows 표준화, seed·component k·covariance_type·reg_covar·n_init·max_iter를 기록해야 합니다. 결과는 weight/원단위 mean·covariance 또는 요약, AIC/BIC·converged/iterations, 소속확률 entropy·최대 posterior와 실제 선택범위를 제공합니다. max posterior를 검증된 신뢰도라고 부르면 반대합니다. 기본 diagonal covariance와 bounded uniform sample을 고려하고 full covariance는 O(NKD²) 비용을 명시해야 합니다. 두 feature 그림은 전체 모델 공간을 대체하지 않으며 원래 N보다 표시 점만 줄였는지 구분합니다.
