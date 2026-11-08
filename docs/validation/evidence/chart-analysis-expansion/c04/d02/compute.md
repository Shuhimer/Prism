# C04-D02 — 네 실제 D01 검토 후

다섯 파일을 확인하고 네 관점을 읽었다. OHLC+GMM에 동의한다. Visual/inference/mining의 사전 집계 한 candle/time 제안에 따라 내 D01의 추가 시간버킷 재집계를 C04에서 제외하자. x typed time, 네 명시 OHLC 역할, 한 series, unique timestamp, raw 시간축부터 제공하면 first/last 동률·여러 자산 혼합을 피한다. 출력 과다 시 행수 오류나 random sampling 대신 **최신 연속 candle 표시창**을 서버에서 제한하고, source-valid N/displayed N/이전 제외 N을 별도로 공개하자. 가격 envelope 오류와 missing/nonfinite 제외는 서로 구분한다. UI의 전문성 반론은 수용하되 trading dashboard로 범위를 넓히지 않는다.

GMM은 Mining의 diagonal-first, 2–8 components, ≤10,000 rows/12 features를 지지한다. covariance control이 필요하면 diag/spherical부터 지원하고 full/tied는 실제 비용 gate와 비교 후 결정하자. n_init·max_iter를 각각 제한하지 않고 N×K×D×starts×iterations workload를 함께 예산화해야 한다. covariance full은 D² 비용을 별도 계산한다. Scaler와 estimator가 같은 fitted snapshot의 결과 의미를 구성하지만 모델 저장이 미구현이면 저장을 약속하지 않는다.

Inference의 AIC/BIC 동일 cohort/transform 조건과 UX의 responsibility≠confidence 설명을 수용한다. 신규 scope는 generic bounded complete-row adaptive 경로를 사용하고 categorical registry에 넣지 않는다. 모든 선택 cohort를 엔진에서 먼저 bounded projection한 뒤 가져온다. 모형 비교·성능 해석을 위해 selected/used/dropped, convergence, seed, scaler, 실제 적용 파라미터를 반환하고 소속 row 목록은 Agent aggregate summary에 허용하지 않는다. full covariance·10k worst-case fit 실측 전 숫자 한도를 SLA로 부르지 않는다.
