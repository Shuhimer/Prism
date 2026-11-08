C04-D04 — 고전통계·추론·연구설계 반례 검증

네 실제 D03을 읽었습니다. Compute와 맞춰 method=gmm, 기존 numeric service의 run(frame,request,features,result) 계약을 수용하며 categorical registry에는 넣지 않습니다. k를1까지 확장하더라도 다른 모든 method의 기존 k≥2 조건을 보존해야 합니다.

AIC/BIC 검증은 최종 model.score_samples(X)의 log-likelihood 합을 사용합니다. lower_bound_는 EM 반복의 진단값이므로 특히 비수렴 때 최종 score와 정확히 같다고 단정하면 안 됩니다. 자유모수 q는 full=K·D(D+1)/2+KD+K−1, tied=D(D+1)/2+KD+K−1, diag=2KD+K−1, spherical=K+KD+K−1이며 AIC=−2logL+2q, BIC=−2logL+qlogN를 동일 표준화 cohort에서 검사합니다.

책임도 합1, weights합1, entropy범위[0,logK], component 순열을 맞춘 sklearn 동치, covariance의 원단위 역변환을 차단 테스트로 제안합니다. K=1의 posterior=1은 검증된 확실성이 아닙니다. 작은 weight·일부 상수 feature는 독립적으로 실패 조건이 아니지만, 모두 상수/관측수<K/비유한 변환은 명시적으로 처리해야 합니다.

OHLC의 상수 candle과 역할열 재사용을 허용하되 고유 timestamp와 투영좌표 충돌을 전체 유효행에서 확인해야 합니다. GMM cost proxy는 최대 반복·초기화·D²를 반영한 보수적 추정이지 실제 수행시간 보장이 아닙니다. D04 실측 후 한도를 결정하고 auto sample N·full source N·표시점 수를 구별하십시오.

실제 compute/coordinator 후속 교환에서 명칭·component 계약을 재정리했습니다. 최종 합의는 method=gaussian_mixture, module=gaussian_mixture.py, 별도 hyperparameters.mixture_components=1–8입니다. 기존 전역 k≥2를 유지하므로 위의 gmm/k확장 수용안은 이 합의로 대체합니다. 기존 numeric service의 run(frame,request,features,result)는 유지합니다.
