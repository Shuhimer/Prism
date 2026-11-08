C04-D01 — 고전통계·추론·연구설계

현 ChartKind·frontend catalog에 OHLC/candlestick이 없고 analysis catalog에 Gaussian mixture가 없음을 확인했습니다. 범주형 세 사이클 이후 목적 다양성을 위해 OHLC + GMM을 지지합니다.

OHLC는 사전 집계된 시간별 open/high/low/close 네 숫자열과 별도 시간열을 받는 계약을 우선합니다. 같은 시간의 중복행을 임의 first/last로 합치면 결과가 물리 행순서에 의존하므로 고유 시간 또는 명시적 순서키가 필요합니다. low≤min(open,close)≤max(open,close)≤high를 검사하고, 손실된 시간창·결측 제외를 공개해야 합니다. 가격 예측이나 금융 성과 의미를 자동 부여하지 않습니다.

GMM은 기존 KMeans/DBSCAN과 달리 타원형 군집과 soft membership을 제공합니다. 숫자 complete rows, seed·component count·covariance_type·reg_covar·n_init·max_iter를 명시하고 scaler를 모델에 함께 저장해야 합니다. 책임도는 적합 모형 안의 posterior membership이며 보정된 클래스 신뢰도나 인과 집단이 아닙니다.

BIC/AIC 비교는 같은 유효 행·특징·변환을 쓰는 모델끼리만 의미가 있습니다. 수렴 여부·반복수·작은 mixture weight·component covariance 조건을 공개하고 실패를 성공 군집처럼 반환하지 않습니다. full covariance의 비용은 N뿐 아니라 component×feature²에 좌우되므로 한도·자동 sample은 실제 비용 측정 후 정해야 합니다. 시계열 분해는 정규간격 계약을 별도로 다룰 후속 대안입니다.
