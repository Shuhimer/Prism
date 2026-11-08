# C04-D04 — 실제 D03 교환과 비용 실측

다섯 D03과 네 응답을 읽었다. 안전한 스키마를 위해 내 gmm/k 완화 제안을 수정한다: **gaussian_mixture + h.mixture_components(1–8)**, 기존 전역 k≥2는 그대로다. inference와 직접 확인했으며 module gaussian_mixture.py는 기존 numeric service의 run(frame,request,features,result)를 사용한다. 가짜 categorical dispatcher나 중복 SQL 실행기를 추가하지 않는다. GMM의 generic extras에서 stale target/group/order를 제외하여 선택 features만 complete-case에 쓰도록 중앙을 검증한다.

실제 임시 subprocess 벤치 완료: standardized/seed42/threads1, diag N10k D10 K8/1start/100iter fit .236s, spherical .150s; full/tied N1250은 .170/.063s다. collinear full N2000/3starts/200iter는 .150s에7회 수렴했다. 세부 elapsed/RSS/proxy는 test-results/compute-gmm-cost-probe.json. configured proxy100M에 해당하는 full/tied 한도를 지지한다. 960M stress case의 빠른 조기수렴은 worst-case 보증이 아니며 proxy는 SLA가 아니다. 운영 fit/score에 threadpool_limits(1)를 적용하는 편이 동시성 예산에 안전하다.

Visual의 동일 OHLC 역할열 재사용은 허용하자. 단일 candle이 평평한 것은 정상이다. 원본 timestamp와 epoch-ms projected collisions를 모두 검사하고 최신창 이전부터 검증한다. envelope-invalid와 missing/nonfinite 제외를 구분한다. GMM은 same-cohort 최종 score_samples로 AIC/BIC를 확인하고 lower_bound_와 같다고 강제하지 않는다. spherical covariance 원단위 복원은 feature별 scale²를 적용한다. 모든 상수 feature는 경고·regularization 의미를 기록해야 한다.
