C05-D01 — 고전통계·추론·연구설계

현재 chart/analysis catalog에 Bland–Altman과 two-sample KS가 없음을 확인했습니다. C05는 Bland–Altman + KS를 제안합니다. 전자는 대응된 측정법의 일치도, 후자는 두 독립 집단의 분포 차이라는 서로 다른 목적입니다.

Bland–Altman은 같은 대상의 숫자 A/B 완전쌍, x=(A+B)/2,y=B−A, 전수 bias·차이SD·bias±1.96SD를 제공합니다. 일치한계는 평균의95%CI가 아니며, 반복측정·대상내 상관에는 기본 공식이 부적절합니다. 표시점만 줄여도 전수 통계 N을 보존해야 합니다. 평균/차이 overflow를 안정적으로 처리하고 실제 유효쌍 선택을 유지해야 합니다.

KS는 숫자 feature+정확히 두 집단 group을 우선합니다. 같은 행의 before/after를 독립표본처럼 취급하면 안 됩니다. SciPy ks_2samp의 D·p·최대차 위치/방향·각 집단 N을 공개합니다. 연속분포 가정의 p가 동률/이산값에는 정확하지 않음을 경고하며, 'median 검정'이라고 부르지 않습니다.

기본 two-sided, exact/asymptotic 선택과 계산 예산은 실제 라이브러리 비용 측정 후 정합니다. 행/집단 교환에서 D·양측 p 불변을 검증하고, 표본 범위를 원 모집단으로 과장하지 않습니다. 대안 Welch ANOVA·계절분해도 유용하지만, 기존 ECDF와 paired-chart를 실질적 연구설계로 연결하는 이번 조합을 지지합니다.
