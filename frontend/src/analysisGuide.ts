import { t } from './i18n';
export const analysisGuide: Record<string, { text: string; url: string }> = {
  regression: { get text(){return t("Use the predictor correlation matrix and VIF to investigate overlapping information. After fitting, inspect residual patterns and evaluation error.");}, url: 'https://online.stat.psu.edu/stat501/Lesson12' },
  ecdf: { get text(){return t("표본의 경험적 누적분포를 표시합니다. 구간 폭에 따른 히스토그램의 변화를 피하고 분위수·분포를 살펴볼 수 있습니다.");}, url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html' },
  qq: { get text(){return t("정규 이론 분위수와 관측 분위수를 비교합니다. 위치·척도에 따라 기울기와 절편이 달라지므로 대각선 일치 자체를 정규성 기준으로 삼지 마세요.");}, url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.probplot.html' },
  normality: { get text(){return t("귀무가설은 정규분포입니다. 기각 실패는 정규성의 증명이 아닙니다. 표본 크기와 Q-Q 그림을 함께 검토하세요.");}, url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.shapiro.html' },
  mannwhitney: { get text(){return t("독립된 두 집단의 분포를 순위로 비교합니다. 동일한 분포 모양 등의 추가 가정 없이 중앙값 검정으로 해석하지 마세요.");}, url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html' },
  kruskal: { get text(){return t("여러 독립 집단의 순위를 비교합니다. 유의한 결과는 어느 집단 쌍이 다른지 알려주지 않습니다. 반복 사후검정에는 다중비교 보정이 필요합니다.");}, url: 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html' },
  lof: { get text(){return t("주변 관측보다 밀도가 낮은 관측을 탐지합니다. 거리 기반이므로 변수 척도와 이웃 수에 민감합니다. 새 데이터 예측을 위한 novelty 모드는 아닙니다.");}, url: 'https://scikit-learn.org/stable/modules/outlier_detection.html' },
};

for (const method of ['onesample_t','paired_t','wilcoxon','levene','friedman','hotelling','kendall']) {
  analysisGuide[method] = { get text(){return t("단변량·대응·반복측정·다변량 검정은 관측 구조에 맞게 선택해야 합니다. 결과의 가정과 사용 행 수를 확인하고 여러 검정을 반복할 때 다중비교 문제를 검토하세요.");}, url: 'https://docs.scipy.org/doc/scipy/reference/stats.html' };
}
for (const method of ['ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression']) {
  analysisGuide[method] = { get text(){return t("단일 또는 여러 설명 변수와 다른 목표 변수를 선택하세요. 현재 평가는 독립 관측의 무작위 홀드아웃입니다. 학습 계수·특성 중요도는 인과효과가 아닙니다.");}, url: 'https://scikit-learn.org/stable/supervised_learning.html' };
}
analysisGuide.cusum = { get text(){return t("회고적으로 중심화한 누적합에서 단일 변화 후보를 찾습니다. 온라인 감시·유의성 검정이 아니며 추세와 자기상관의 영향을 검토해야 합니다.");}, url: 'https://en.wikipedia.org/wiki/CUSUM' };
analysisGuide.pettitt = { get text(){return t("독립 관측의 단일 위치 변화를 순위로 탐색합니다. 근사 p-value는 동률·자기상관에 대해 보정되지 않습니다.");}, url: 'https://doi.org/10.2307/2346729' };
