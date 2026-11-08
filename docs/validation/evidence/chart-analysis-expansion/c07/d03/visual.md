C07-D03 · 탐색적 데이터 분석·시각적 추론

ACF chart는 acf.py/run(source,result), measure=config.y·single order=config.x로 제안합니다. acf_lags default40/cap1000이며 실제값은 min(requested,N−1)로 명시합니다. 선택 cohort 전체에서 centered/scaled FFT와 biased covariance normalization을 사용하고 lag0=1입니다. data=[{lag,x,value}]와 acf metadata(N/source/window/lag policy/band ±1.96/√N/normalization/constant status)를 반환합니다. 선택·brush는 비우고 catalog/shared permission에서도 lag가 원래 열 range가 되지 않게 합니다.

공통 adapter는 compute 소유 load_sql/load_frame(...order,measure,scope,window_rows,max_rows)->{values,native_order,receipt}로 제안합니다. Charts/analysis가 서로 다른 정규성 검증을 복사하지 않습니다. Auto는 budget 내 full, 초과는 명시된 latest contiguous window이며 full/exact 요청을 몰래 줄이지 않습니다. No random sample·결측행 삭제·중복 합치기, preflight는 grid/count만 확인하고 FFT/decomposition을 실행하지 않습니다. 잠정100k행은 실제 FFT/MA 메모리·시간 측정 후 확정합니다.

Native order를 Float64로 먼저 바꾸지 않고 duplicate/gap을 검사해야 합니다. Elapsed grid와 calendar-month grid를 구분하고 월별 자료를 일수 차이만으로 잘못 거절하거나 임의 등간격으로 꾸미지 않습니다. 지원하지 않는 달력 cadence는 명시적 prepared numeric index/재표본화 복구를 안내합니다.

Seasonal 분석은 model additive/multiplicative, explicit period≥2, min2cycles·<3warning, centered MA의 원래 edge null과 phase convention을 보존합니다. Additive는 원단위 components, multiplicative seasonal/residual은 무차원이라는 필드를 공유 결과에도 기록해야 합니다.
