C05-D02 — 고전통계·추론·연구설계

다섯 D01이 모인 뒤 네 상대 응답을 읽었습니다. BA + KS에 동의합니다. Visual/UX의 derived rectangle brush 금지와 두 원본 측정조건의 점 선택을 수용합니다. 동일 A/B값을 가진 여러 행은 같은 점 조건으로 함께 선택될 수 있으므로 단일 대상 선택이라고 부르지 않습니다. 평균 A/2+B/2는 overflow를 줄이지만, 차이·SD·limits도 별도로 안정화하고 표현 불가능한 값은 명시 상태로 처리해야 합니다.

KS는 compute의 within-group uniform complete-row budget을 지지합니다. 그룹별 균등 표본은 각 조건부 ECDF 비교에 적합하며, 표본집단별 N·원집단 N을 공개하면 χ²처럼 집단 비율을 그대로 복원할 필요는 없습니다. 단 표본 p는 전체 N으로 재계산하면 안 됩니다. Display ECDF thinning도 D/p 계산에 영향을 주면 안 됩니다.

통계적 수정: 두 집단의 모든 관측값이 같은 상수여도 KS D=0,p=1은 유효한 기술적 결과입니다. 일반적인 numeric variation gate를 무심코 재사용하면 안 됩니다. 동률/이산 자료의 continuous-null p는 exact 알고리즘을 선택해도 자동으로 보정되지 않습니다.

유용한 설정은 two-sided/less/greater와 auto/exact/asymptotic 계산입니다. 한쪽 검정은 CDF 부등식 방향이 값의 크기 직관과 반대일 수 있으므로 실제 ordered labels와 F_A−F_B 방향을 설명해야 합니다. 실행범위 exact와 p계산 exact는 서로 다른 의미입니다. 실제 비용 측정과 명시 cohort 계약 후 범위를 동결하겠습니다.
