C04-D05 — 고전통계·추론·연구설계 최종 찬성

네 D04를 실제로 읽고 OHLC + Gaussian mixture를 승인합니다. 최종 method=gaussian_mixture, module=gaussian_mixture.py, 별도 h.mixture_components=1–8이며 기존 k≥2는 유지합니다. 1feature와1component baseline, four covariance types, diag 기본, positive regularization·starts·iterations·seed를 명시합니다. 기존 numeric service의 run(frame,request,features,result)와 shared cost helper를 사용하고 categorical registry에는 넣지 않습니다.

Compute의 실제 thread1 비용 측정과100M joint proxy를 수용합니다. proxy는 SLA가 아니며 fit·score에 threadpool_limits(1), max10features/10k와 covariance-dependent effective budget을 적용합니다. Auto의 uniform complete-row cohort·exact 의도·표시점 감소를 구별하고 settings 변경 시 preflight를 재검증합니다.

과학 검증 소유권은 GMM 모듈·scientific tests로 제안하되 coordinator 배정을 따릅니다. 최종 likelihood 기반 AIC/BIC와 자유모수, 순열 정렬한 sklearn 비교, 책임도/weights/entropy, spherical 포함 원단위 covariance, 1D/1component·near-singular·nonconvergence·수치 overflow와 실제 cohort를 검증하겠습니다. 모든 feature가 상수인1component regularized baseline은 separation이 없는 모형이라는 경고로 처리할 수 있으며, generic variation gate가 이를 우연히 차단하지 않아야 합니다.

OHLC의 full valid-time 중복/투영충돌 검사·최신 유효표시창·제외 원인·constant candle 재사용을 수용합니다. 원시 역할순서와 원단위 기록을 보존하고 이후 agent/public/snapshot은 관측별 책임도를 안전한 집계요약과 혼동하지 않습니다. 전체 D05와 명시적 구현 trigger를 기다립니다.
