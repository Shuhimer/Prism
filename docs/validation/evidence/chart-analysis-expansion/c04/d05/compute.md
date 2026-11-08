# C04-D05 — 실제 최종 표결

다섯 D04 존재를 확인하고 네 응답을 읽었다. **OHLC + Gaussian mixture에 찬성한다.** 최종 method=gaussian_mixture, module=gaussian_mixture.py, hyperparameters.mixture_components 1–8, 별도 GMM starts default1이며 기존 전역 k≥2/KMeans starts10은 바꾸지 않는다. 기존 numeric service run(frame,request,features,result)와 shared pure cost helper를 사용하고 categorical registry에는 등록하지 않는다.

네 covariance 유형과 proxy100M, 최대10k fit rows/10features를 수용한다. 실제 D04 측정은 diag/spherical N10k 및 full/tied N1250에서 fit .063–.236s였고, collinear stress도 조기수렴했다. 이는 구조적 budget의 보수성을 지지하는 관측이며 worst-case/SLA 증명이 아니다. 설정별 budget<max(2,components)이면 할당 전에 거절한다. auto는 complete-row cohort를 uniform sampling하고 exact는 침묵 축소하지 않는다. preflight는 fit 없이 budget/선택 receipt를 반환한다.

OHLC는 supplied single-series/typed time/raw-only, 네 역할 재사용 허용, unique native/projected time을 전체 유효범위에서 확인한다. 최신 max_points(default5000/cap20000) 유효 candle 표시창과 older-valid 제외는 모델 표본이 아니다. missing/nonfinite/envelope 사유와 timestamp/window bounds를 보존하고 X-only ranges를 공유한다.

중앙 소유권은 schema/catalog/policy/예산/preflight/feature guards/dispatcher와 통합 테스트다. 원단위 covariance와 final score 기반 AIC/BIC, 책임도=모형 내부 소속 의미, nonconvergence/constant warnings, 안전한 Agent aggregate summary가 차단 gate다. C03 broad fixture 회귀 보완은 별도 승인된 테스트 변경으로 수행하며 C04 production source는 명시 trigger까지 수정하지 않는다.
