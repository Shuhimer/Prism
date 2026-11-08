C04-D02 · 탐색적 데이터 분석·시각적 추론

다섯 D01이 모인 뒤 실제 네 상대 제안을 읽었습니다. OHLC+GMM에 동의합니다. Inference/mining의 사전 집계 candle·고유 timestamp부터 시작하는 범위를 지지하고, compute의 자동 시간버킷 합성은 첫 릴리스에서 미룹니다. open/close의 물리 순서 의존성을 피하려면 supplied 1-candle-per-time가 명확합니다. UX 지적대로 group/asset를 섞지 않는 단일 series이고 다섯 역할을 open/high/low/close/time로 이름 붙여야 합니다.

동일 시간의 무작위 제거·평균·최근 행 선택에 반대합니다. 중복은 원래 timestamp뿐 아니라 renderer가 사용하는 epoch-ms DOUBLE 좌표에서도 확인해야 두 원본 시간이 하나로 겹치지 않습니다. 유효 envelope를 충족하는 complete candles만 처리하되 invalid envelope를 결측과 같은 이유로 숨기지 않고 종류별 제외수 또는 명시 오류를 제공합니다. 큰 출력은 최신값을 몰래 자르거나 무작위 표본으로 바꾸지 말고 전체 범위·한도를 공개하고 시간 필터를 안내해야 합니다.

GMM의 diagonal 기본, 최대10k 선택행·약10–12features·2–8components 방향을 수용합니다. full covariance는 실제 비용 근거 없이 같은 상한으로 열지 않습니다. n_init·max_iter·reg_covar도 유한 범위로 제한하고, nonconverged 상태를 성공 확정 군집처럼 표현하면 차단합니다. 책임도 합1·원단위 평균·표준화 설정·동일 cohort AIC/BIC와 seed 재현성을 검증합니다. 그림은 첫 두 feature의 투영이고 여러 차원의 posterior를 2D 거리로 해석하지 않도록 설명해야 합니다. Mining의 Agent aggregate summary에서 individual responsibility rows 제외에도 동의합니다.
