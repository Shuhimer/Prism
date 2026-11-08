C03-D01 — 고전통계·추론·연구설계

charts.py·frontend catalog 및 analytics/catalog를 확인했으며 mosaic/Fisher는 아직 없습니다. C03은 mosaic + Fisher exact를 우선 제안합니다. C01의 희소 2×2 Pearson 결과에 Fisher를 권고하면서 실행할 수 없는 공백을 닫습니다. C02와 달리 독립 범주형 설계에 사용하고, 같은 대상의 전후 변화는 McNemar로 안내해야 합니다.

Mosaic은 교차빈도에서 주변비율을 x폭, 조건부비율을 내부 y높이, joint proportion을 타일면적으로 표현합니다. 기존 aggregate heatmap은 균일한 셀 면적이므로 목적이 다릅니다. 전수 SQL count를 재사용하고 count·행/열%·전체%를 공개합니다. 작은 타일의 클릭·키보드 접근성은 표 fallback으로 보완해야 합니다.

Fisher는 정확히 2×2 전수표·양측 기본, conditional OR와 같은 정의의 exact CI를 제공합니다. scipy.stats.fisher_exact의 sample OR와 contingency.odds_ratio의 conditional CI를 섞지 않습니다. 0/∞ 추정치는 null+명시 status로 직렬화합니다. 열/행 교환에서 p불변, OR역수·CI변환이 기준입니다.

반대안은 GMM 또는 계절분해입니다. 다양성 확보를 위해 C04 이후 이를 우선 비교하는 데 동의하지만, 시계열은 정규간격·결측·trend/seasonal 식별 계약을 먼저 정해야 합니다. 범주형 3연속 사이클 자체보다 서로 다른 목적과 검증 가능성을 기준으로 선택하겠습니다.
