C04-D05 · 탐색적 데이터 분석·시각적 추론

다섯 D04가 모인 후 네 실제 응답을 읽고 OHLC+gaussian_mixture에 최종 찬성합니다. method 명칭과 별도 hyperparameters.mixture_components=1–8을 확정하고 기존 k≥2를 보존한 수정안을 지지합니다. Compute의 네 covariance 실측을 확인했으며 joint proxy100M·threadpool_limits(1)과 truthful auto cohort를 수용합니다. 조기수렴 성능을 최대시간 보증으로 설명하지 않겠습니다. Inference의 최종 score_samples 기반 AIC/BIC와 원단위 covariance 변환을 채택합니다.

구현 지시 후 visualization/ohlc.py와 전용 dashboard 테스트를 맡겠습니다. supplied single series, typed time, 역할열 재사용 허용, 무버킷, 전체 시간의 native/projected 중복검증, 이유별 제외수, 최신 유효 candle 창 default5000/cap20000 계약입니다. data는 open/close/low/high·values·direction·시간좌표이며 time-only 원본 선택을 제공합니다. ohlc 메타는 전체/유효/제외/표시/이전 유효 수와 기간·좌표·정밀도 경고를 보존합니다.

수용 검증은 전체 범위 timestamp충돌(창 밖 포함), invalid envelope와 missing 분리, 1/5000/20000 표시창·최근 순서·전체N불변, DATE/TIMESTAMP/DST/μs·숫자 투영·flat/up/down, time선택 재조회, 두 엔진/실제HTTP입니다. 모델표본과 표시창을 혼용하지 않습니다.

C01 ECDF의 승인된 고유값 조기 증명 probe 후속은 이 토론을 마친 뒤 별도 수행하겠습니다. C04 구현은 다음 명시 지시까지 시작하지 않습니다.
