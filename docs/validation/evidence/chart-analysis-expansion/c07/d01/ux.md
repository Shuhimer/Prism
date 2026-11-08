C07-D01 — BI UI/UX·접근성·인지부하

소스 catalog.ts에는 분석 Q-Q가 있지만 builder chartCatalog에는 없습니다. 동적 dashboard filter에 반응하는 normal Q-Q builder를 조건부 지지합니다. 목적은 “정규성 증명”이 아니라 분포 꼬리·이상치·모양 점검입니다. Measurement Y 하나, optional group, normal theoretical quantile X와 fitted reference line의 뜻을 분명히 하고 이론 분위수를 원자료 열처럼 설정하지 않습니다. 표시 thinning과 전수 분위수/기준선 계산을 구분하며 정렬·동률을 선택조건으로 위장하지 않아야 합니다. 점 선택은 원래 관측값 및 group, 이론축 brush는 금지하고 원래 측정값 축만 가능할지 계약에서 결정합니다. 기존 분석 Q-Q와 목적이 겹치므로 missingness matrix가 더 큰 탐색 공백인지 다른 관점의 반론을 요청합니다.

분석은 seasonal decomposition을 지지합니다. 현재 CUSUM/Pettitt는 변화 탐색이지만 추세·계절·잔차를 분리하지 않습니다. Time/Measure, 규칙적 grain, cycle period와 additive/multiplicative 제약을 실행 전에 설명해야 합니다. 중복 시점·빈 기간·불충분한 cycle을 조용히 채우지 말고 시간 집계나 필터로 복구하게 합니다. 자동 주기 추정을 확정 사실로 표현하지 않고 사용자가 지정한 주기를 보여줍니다. component plots와 표의 동일 범위/N, filtered source 대비 분석 window, public saved view의 decomposition assumptions를 보존해야 합니다. 첫 범위는 robust STL 또는 고전분해 중 하나로 작게 고정하고 과다 solver 옵션보다 입력 grid의 유효성을 우선합니다.
