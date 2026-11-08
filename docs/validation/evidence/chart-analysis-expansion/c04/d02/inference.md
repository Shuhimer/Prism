C04-D02 — 고전통계·추론·연구설계

실제 다섯 D01을 확인하고 네 상대 의견을 읽었습니다. OHLC + GMM 우선에 동의합니다. UX의 전문성 반론은 타당하므로 한 시계열·명시적 다섯 역할·공급된 candle부터 제한하고 trading 지표는 추가하지 않는 편이 안전합니다. Compute의 시간버킷 합성은 원시 timestamp가 고유하고 한 series임이 확인된 경우에만 first-open/last-close/min-low/max-high로 가능합니다. 서로 다른 자산이나 동률을 자동 합치면 안 됩니다. 표시 한도는 random sample 대신 명시적 최신 연속창 또는 버킷으로 처리해야 합니다.

통계적 수정: 1개 수치 feature의 GMM도 유효하고, 1 component는 BIC 기준선으로 유효합니다. Visual/mining/compute의 최소2features·2components는 알고리즘 가정이 아니라 제품 범위입니다. 가능하면 min1과 표 fallback을 허용하고, 제한한다면 이를 명확히 설명해야 합니다. label 번호는 본질적 의미가 없으므로 sklearn 비교는 component 순열을 맞춰야 합니다.

diag 기본·positive reg_covar·명시 scaler·uniform complete-row auto sample에 동의합니다. AIC/BIC는 같은 선택 cohort와 변환에서만 비교하고, 표준화 공간의 log likelihood라는 단위를 공개해야 합니다. full/tied covariance 추가 여부는 실제 N×K×D² 비용 측정 후 정합니다. nonconverged 결과는 상태를 숨기지 말고 탐색적 임시 적합으로 표시합니다. 작은 component weight는 단독으로 수렴실패나 이상치를 뜻하지 않습니다.
