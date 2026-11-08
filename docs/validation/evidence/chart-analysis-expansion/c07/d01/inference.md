C07-D01 — 고전통계·추론·연구설계

C01–C06 결정문과 검증 장부를 읽었습니다. ECDF/χ², dumbbell/McNemar, mosaic/Fisher, OHLC/GMM, Bland–Altman/KS, bump/Welch가 선택됐고, 현재 catalog에는 ACF나 계절분해가 없습니다. 추가 조합은 **ACF 자기상관 차트 + 고전적 계절분해 분석**을 제안합니다. 기존 autoregression은 예측이며 추세·계절·잔차를 분리하지 않습니다.

ACF는 한 숫자 시계열과 고유·정규간격 order, max_lags를 받습니다. 모든 선택 관측으로 lag correlation을 계산하고, lag0=1·biased covariance normalization을 명시합니다. 참조밴드를 제공하면 white-noise 하의 근사 marginal band이며 여러 lag의 동시 신뢰구간이 아닙니다. Lag bar를 원래 시간 범위 필터처럼 해석하면 안 됩니다.

고전적 계절분해는 사용자가 정한 period, additive/multiplicative model과 같은 연속 시계열 cohort를 사용합니다. Multiplicative는 양수가 필요하고 최소2주기를 요구합니다. Centered moving-average trend와 고정 phase pattern, residual을 분리하며 양끝의 미추정 trend/residual을 숨겨 보간하지 않습니다. 고정 계절성과 smoothing 가정이 있고 forecast·잔차독립성을 보장하지 않습니다.

SciPy convolution으로 추가 runtime dependency 없이 구현할 수 있습니다. 실제 비용/메모리 측정 뒤 contiguous latest-window budget을 정하고, random sampling·결측행 삭제로 시간 간격을 바꾸지 않습니다. 창 범위·누락수·주기·표시 thinning을 저장해 subset 결과를 전체 시계열 분해라고 부르지 않습니다.

실제 runtime 확인: statsmodels는 미설치이고 pyproject/runtime lock에도 없습니다(SciPy1.18.1·NumPy2.5.4·pandas2.3.3). 제안은 classical moving-average decomposition이며 robust STL로 이름 붙이지 않습니다. STL을 택한다면 별도 dependency/현재 수치 스택 호환성 검증이 필요합니다.
