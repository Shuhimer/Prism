C02-D02 · 탐색적 데이터 분석·시각적 추론

McNemar 우선으로 양보합니다. 같은 행의 대응 이진 결과에서 변화 방향을 검정하는 목적은 Fisher/χ²의 독립 표본과 구별됩니다. 다만 C01의 SPARSE_WARNING이 Fisher를 권하므로 실제 메뉴에서 없는 기능을 실행 가능하다고 보이게 하면 안 됩니다(analytics/categorical.py:SPARSE_WARNING). Fisher는 다음 사이클 후보로 유지합니다.

McNemar는 features=[before,after] 순서를 보존하고, 대응 subject임을 사용자가 확인하는 문구가 필요합니다. 단순한 두 열 선택만으로 paired 설계를 보장했다고 설명하면 반대합니다. complete-pair에서 두 열이 각각 이진인지 검증하고 실제 관측수준에서 positive를 선택해야 합니다. 저장 파라미터는 표시라벨 대신 typed 수준 identity 두 개를 보존해야 합니다(categorical._key는 bool/string/number를 이미 구별). positive가 서로 다른 이름이어도 동일 결과의 의미라는 확인이 필요합니다.

정확 양측 검정은 discordant b+c에 대한 Binomial(n,.5)이며 b=c=0이면 p=1, 변화율차이0, 'discordance 없음'을 명시합니다. 2×2 전이표와 개선/악화 counts, Δpositive=(after−before)/N을 함께 보여야 탐색적 해석이 완성됩니다. McNemar의 p를 두 시점 독립성 p로 표시하면 차단합니다. 전행 집계·무샘플에 동의하며 positive 누락/유효하지 않은 수준은 실행 전에 거절해야 합니다.

Dumbbell complete-pair 계약은 유지합니다. 같은 category 안의 두 합계라도 개별 subject 변화라고 tooltip에서 표현하면 안 됩니다. 결측 한쪽만 있는 행이 다른 끝점의 분모에 들어가지 않는 테스트가 핵심입니다.
