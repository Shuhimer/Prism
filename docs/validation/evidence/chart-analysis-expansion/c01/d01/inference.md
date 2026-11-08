C01-D01 — 고전통계·추론·연구설계 관점, read-only 검토 완료.

소스 근거: `charts.py:7`·`frontend/src/catalog.ts`의 34차트에 mosaic/Bland–Altman 없음. 분석 catalog 42방법에 범주형 독립성·대응 이진 검정 없음. `preflight.py`는 descriptive 외 feature를 숫자로 제한하고, `feature_policy.py`의 paired는 숫자열 중심이므로 범주형 입력정책 확장이 필요합니다. 기존 interval은 제공된 lower/upper의 집계이며 추론 CI가 아닙니다(`features/visualization/aggregates.py:55`).

| 우선 | 후보 | 계약·설정 | 정확한 출력·구현·검증 |
|---|---|---|---|
| 차트1 | **Mosaic 범주 연관도** | 서로 다른 범주열 x/group, 숫자 코드는 범주로 허용. 원자료 행의 교차빈도 사용. 최대 20×20 수준, 초과시 명시적 오류; 임의 top-k 병합 금지. | 타일 면적=관측 joint proportion, x폭=주변비율, 내부 y높이=조건부비율. count·joint%·행%·열% tooltip, 두 열 교집합 필터. DuckDB GROUP BY로 전수집계, ECharts custom rect. 알려진 2×3표에서 면적합=1·주변합·빈 셀·문자 `"null"`/실제 NULL 구별 검증. |
| 차트2 | **Bland–Altman 일치도** | 같은 행의 숫자 측정열 2개, 완전 유효쌍 n≥3. 방향 A−B 명시. `loa_multiplier=1.96` 고정 또는 `confidence_level=.95`로 정규분위수 계산. | x=(A+B)/2, y=A−B; 전수 n·bias·차이 표본SD·bias±1.96SD. **일치한계는 평균의 CI가 아님**을 표기. DuckDB 전수 모멘트, 표시점만 bounded sampling, ECharts scatter+reference lines. 정해진 차이벡터로 bias/SD/LoA 검증, 동일열·상수차이·비유한값·pairwise deletion 확인. |
| 분석1 | **범주형 독립성 검정** | 서로 다른 범주열 2개, 수준 각각≥2; 20×20 상한. `test=auto/chi_square/fisher`, `continuity_correction` 명시. auto: 희소 2×2→Fisher, 나머지 Pearson χ²+희소경고. | 관측/기대빈도·Pearson residual·χ²·df·p·n·Cramér’s V. 2×2 Fisher에서는 OR·정확 CI도 제공 가능(`scipy.stats.contingency.odds_ratio().confidence_interval`). `scipy.stats.chi2_contingency`, `fisher_exact`. 희소 RxC에 Fisher가 적용된다고 주장 금지. SciPy 기준값 대조, 행/열 순열 불변성, 0빈도 셀·미관측범주 제외·동일열 거절 검증. |
| 분석2 | **McNemar 대응 이진 검정** | 같은 행의 before/after 2열; 동일한 두 상태값, positive label 명시. 독립 집단에 사용 금지. `exact=true` 기본; 양측 검정 고정. | 2×2 대응표 a,b,c,d·총쌍수·불일치쌍 b+c·전후 positive 비율·비율차·exact p. `scipy.stats.binomtest(b,b+c,p=.5)`; b+c=0이면 p=1을 명시 처리. 비율차의 CI는 대응자료 방법을 별도 구현/검증하기 전 생략. 알려진 불일치표의 정확 p·열 교환 시 p불변/비율차 부호반전·불완전쌍 제외 검증. |

반대·대안:

- Mosaic은 aggregate heatmap보다 읽기 어렵습니다. 조건부 비율과 주변분포를 **면적**으로 함께 보여줄 때만 채택 가치가 있습니다. 단순 빈도표 목적이면 기존 matrix_heatmap 개선이 더 낫습니다.
- Bland–Altman은 반복측정·개체 내 상관이 있으면 단순 LoA가 부적절합니다. 독립된 대상마다 한 쌍이라는 연구설계를 안내해야 합니다. 추론 기능을 차트에 과도하게 넣는 대신 전수 기술적 일치도부터 제한하는 편을 지지합니다.
- Welch ANOVA도 중요하지만 기존 ANOVA와 인접합니다. 첫 확장에서는 현재 완전히 빠진 범주형 추론을 우선합니다.
- McNemar는 범용성이 낮지만 독립 범주검정과 연구설계가 명확히 다릅니다. 향후 확장은 Cochran Q·범주형 회귀 순서가 적합합니다.

공통 정책:

- 두 범주형 검정은 **전수 교차빈도 SQL 집계**를 권장합니다. 그룹별 균등 샘플링은 joint proportion·OR·χ²를 왜곡합니다. sample 허용시 완전쌍 단위 균등추출만 사용하고 subset 결과임을 표시합니다.
- 자동 독립변수 배치 실행에는 적합하지 않습니다. 정확히 두 역할열을 받는 새 `categorical_pair`/`binary_matched` 정책이 필요합니다. 현재 numeric 기본 feature 추론도 우회해야 합니다.
- 단일 검정의 p에 불필요한 보정은 하지 않습니다. 다열 배치를 추가하면 동일 실행의 검정군에 Holm 보정과 raw/adjusted p를 함께 제공합니다.
- 기존 `AnalysisConfig.alpha`는 규제강도 필드이므로 유의수준으로 재사용하면 안 됩니다. 필요하면 별도 `significance_level`을 추가합니다.
- 샘플링 추론과 독립성·대표성은 구별해야 합니다. 반복개체/클러스터를 UI가 자동 판정한다고 주장하지 않습니다.

다음 실제 토론 라운드에서 다른 네 관점의 반론을 받아 우선순위를 조정하겠습니다.
