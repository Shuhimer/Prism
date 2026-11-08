# C04-D03 — 중앙 API와 비용 계획

수정된 과학 범위인 GMM 1feature/1component 허용에 동의한다. categorical registry 밖의 numeric method='gmm'으로 제안하고 feature_policy min1/max10, k 1–8을 method-specific schema/validator로 처리하자. 기존 k≥2 전역 Field를 무조건 완화하지 않고 model validator에서 기존 method의 k≥2를 보존해야 한다. h.covariance_type는 diag/spherical/full/tied, h.reg_covar, h.gmm_n_init(default1)를 별도 추가하고 h.max_iter/seed를 재사용하자. 기존 KMeans n_init default10을 무심코 GMM에 적용하지 않는다.

공동 proxy는 N×K×dimension_cost×starts×max_iter, dimension_cost=D²(full/tied) 또는 D(diag/spherical)다. work_units=100M 정도를 잠정값으로 두고 rowbudget=min(10000,floor(work_units/denominator))를 계산하되 D04 실측으로 수정한다. auto는 complete-row projection 후 이 budget만 uniform sample, exact는 사전 초과 오류, sample은 requested≤budget이다. scaler/regularization/convergence와 covariance 조건을 결과에 기록한다. No persist/scenario/tuning는 모듈과 preflight가 함께 거부한다.

OHLC는 candlestick kind, 기존 y/secondary_y/lower/upper 역할과 max_points(default5000, cap20000)를 사용한다. typedtime/raw-only/single-series, timestamp uniqueness와 price envelope를 서버 검증한다. max_points는 표시창이며 수치모형 표본 크기가 아니다. latest contiguous display의 N·제외·범위 receipt와 X 시간 predicate를 명시한다. root의 전체 source/valid와 displayed 차이를 정확히 보존한다. D04에 네 covariance의 작은 실제 subprocess benchmark를 수행하고 elapsed/RSS/수렴을 기록한다.
