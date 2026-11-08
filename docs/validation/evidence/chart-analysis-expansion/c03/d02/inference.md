C03-D02 — 고전통계·추론·연구설계

실제 D01 다섯 파일이 모두 생성된 뒤 visual/mining/ux/compute 의견을 읽었습니다. 모두 mosaic + Fisher를 지지하므로 우선순위에 동의합니다. compute의 categorical 연속성 반론은 타당하며 C04에서 GMM/정규간격 시계열을 먼저 비교하겠습니다.

모집단 계약은 visual의 complete-pair와 compute의 경고를 채택해 두 기능 모두 null/비유한 numeric code 제외를 기본으로 제안합니다. Mosaic만 NULL범주를 포함하면 Fisher와 N이 달라지므로 이번에는 별도 NULL포함 옵션을 미룹니다. 빈 문자열은 실제 범주로 유지합니다. 0셀은 접근 가능한 표에서 표시하되 클릭 가능한 양의 면적으로 꾸미지 않습니다.

UX/mining의 명시 방향성 요청은 actual typed row/column levels의 결정적 순서와 OR식 a·d/(b·c)에 대응하는 설명으로 충족할 수 있습니다. conditional OR의 수치 자체는 이 단순 sample식과 일반적으로 다르므로 sample OR를 결과에 병기하지 않는 편이 안전합니다. CI는 고정95% conditional exact이며 기존 규제 alpha를 재사용하지 않습니다. 행 또는 열 하나를 뒤집으면 OR가 역수, CI가 [1/upper,1/lower], p는 동일해야 합니다.

반례: 유효한 2×2에서 주변합이 모두 양수이면 boundary OR=0/∞는 가능하지만 보통 undefined는 아닙니다. 이를 단순 결측치로 표현하지 말고 zero/infinite estimate와 unbounded bound status로 구별하십시오. NaN 수치실패를 과학적 undefined로 포장하면 안 됩니다. 검증표 [[6,2],[1,4]]의 exact p≈.102564102564를 SciPy 기준으로 동결하고 conditional OR/CI도 동일 API와 대조합니다.
