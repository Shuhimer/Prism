export const analysisGuide: Record<string, { text: string; url: string }> = {
  ecdf: { text: '표본의 경험적 누적분포를 표시합니다. 구간 폭에 따른 히스토그램의 변화를 피하고 분위수·분포를 살펴볼 수 있습니다.', url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html' },
  qq: { text: '정규 이론 분위수와 관측 분위수를 비교합니다. 위치·척도에 따라 기울기와 절편이 달라지므로 대각선 일치 자체를 정규성 기준으로 삼지 마세요.', url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.probplot.html' },
  normality: { text: '귀무가설은 정규분포입니다. 기각 실패는 정규성의 증명이 아닙니다. 표본 크기와 Q-Q 그림을 함께 검토하세요.', url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.shapiro.html' },
  mannwhitney: { text: '독립된 두 집단의 분포를 순위로 비교합니다. 동일한 분포 모양 등의 추가 가정 없이 중앙값 검정으로 해석하지 마세요.', url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html' },
  kruskal: { text: '여러 독립 집단의 순위를 비교합니다. 유의한 결과는 어느 집단 쌍이 다른지 알려주지 않습니다. 반복 사후검정에는 다중비교 보정이 필요합니다.', url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html' },
  lof: { text: '주변 관측보다 밀도가 낮은 관측을 탐지합니다. 거리 기반이므로 변수 척도와 이웃 수에 민감합니다. 새 데이터 예측을 위한 novelty 모드는 아닙니다.', url: 'https://scikit-learn.org/stable/modules/outlier_detection.html' },
};
