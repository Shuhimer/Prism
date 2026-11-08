# C05-D01 — 실행·정확성·데이터 규모

소스의 38종 차트와46종 분석에 Bland–Altman 또는 two-sample KS가 없다. 현재 paired_t/Wilcoxon은 평균/분포 차이를 검정하지만 두 측정의 합의 정도를 그리지 않는다. Mann–Whitney/Kruskal 역시 KS의 CDF 최대차이와 다르다.

**Bland–Altman + KS2**를 지지한다. BA는 numeric A/B 두 열의 동일 complete pairs, X=(A+B)/2, Y=B−A를 명시하고 bias/sample SD/고전적95% limits of agreement를 전수 서버 집계한다. 1.96SD는 confidence interval이 아니며 정규 차이·측정 단위 가정을 안내한다. 전체 stats와 bounded reproducible plotted points를 구분한다. mean은 A/2+B/2, 차이·한계는 scaled accumulation으로 overflow를 방어해야 한다. derived axes를 원본 X/Y range처럼 필터링하지 않는다.

KS2는 한 numeric feature와 independent two-group column으로 제안한다. bounded within-group complete-row sampling(총≤10k)을 auto에 적용하고 SciPy ks_2samp의 p 계산 모드를 기록하자. ties/이산값에서는 continuous-null p 해석 경고가 필요하다. exact 전수D를 SQL 정렬/window로 계산하는 대안은 가능하지만 Ndistinct sort/spill 비용을 측정하지 않고 O(1) 메모리라고 주장하면 반대한다. exact/asymptotic p와 selected-cohort 의미를 분리한다.

대안 Welch ANOVA는 가벼운 full sufficient statistics 경로이며 향후 후보로 높게 유지한다. KS군별 N/제외·샘플 receipt·동률·방향 swap, BA paired-null/큰 offset/극단값·nonselector를 검증한다.
