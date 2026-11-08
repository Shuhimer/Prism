C04-D03 — 고전통계·추론·연구설계 결과 계약

GMM method=gaussian_mixture, module=gaussian_mixture.py를 제안합니다. validate_roles(request,columns), run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight(...) 네 API로 numeric complete-row 경로를 연결하되 categorical aggregate registry에는 넣지 않습니다. 1–10features·1–8components를 허용하고 component 수는 별도 mixture_components 필드로 두어 KMeans의 k≥2 제약을 재사용하지 않습니다.

결과는 convergence/iterations/lower_bound·same-cohort AIC/BIC·covariance_type·실제 hyperparameters·scaler·선택 receipt를 명시합니다. weights·원단위 means·원단위 covariance의 long-form 표와 책임도 entropy/max posterior의 집계요약을 반환합니다. 1feature는 표 fallback 또는 명확한1D strip, 2개 이상은 앞두feature 투영임을 표시합니다. 전체모형 소속확률과 표시점 제한을 구분합니다.

역변환에 주의해야 합니다. full/tied는 Dscale·Cov_z·Dscale, diag는 standardized variance×scale²입니다. spherical도 원단위에서는 feature별 scale이 달라 일반적으로 isotropic scalar가 아니므로 diagonal covariance로 표시해야 합니다. 표준화 공간 likelihood 단위와 전처리정보를 저장합니다.

preflight는 source/complete N·특징수·component수·covariance별 비용·effective fit budget·실제 선택예정범위를 반환하고 fitting은 하지 않습니다. 자동 uniform sample은 누락값 제외 뒤 cohort 전체에 적용하며 exact는 의도한 규모를 조용히 축소하지 않습니다. 수렴하지 않은 적합은 숨기지 않고 임시 탐색 결과로 분명히 표시합니다. 작은 weight만으로 실패나 이상치를 선언하지 않습니다.
