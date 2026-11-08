C02-D04 · 탐색적 데이터 분석·시각적 추론

차단 조건 네 가지를 추가 확인합니다.

첫째, McNemar의 수준 판정은 complete-pair에서 두 열의 union으로 해야 합니다. 한 시점이 상수여도 union이 두 수준이면 유효하며, 한쪽에서만 관측된 수준을 빠뜨리면 안 됩니다. preflight의 수준 discovery와 실제 SQL/frame 실행은 같은 typed-key/canonical token 함수를 사용해야 합니다. bool true와 string 'true', numeric 1과 string '1'을 합치면 차단합니다.

둘째, positive_category는 JSON이라는 이유만으로 신뢰하지 않습니다. 제한된 [kind,value] 구조만 파싱하고 actual union에서 생성된 token과 동등성 검증해야 합니다. malformed JSON·지원하지 않는 kind·다른 데이터셋 수준·존재하지 않는 수준은 실행 전에 거절합니다. before/after 순서를 바꾸면 양측 p는 같고 b/c와 Δ 부호만 바뀌어야 합니다. b+c=0은 binomtest 호출 없이 p=1이어야 합니다.

셋째, dumbbell의 x 선택은 범주 전체 행이며 complete-pair N과 같지 않을 수 있습니다. CDF처럼 선택 count=N이라는 설명을 재사용하면 틀립니다. tooltip에 'N complete pairs / excluded E; click selects all category rows'를 명시하고 테스트도 재조회수=N+E로 고정해야 합니다.

넷째, 안정적 평균의 정규화 scale은 각 끝점별로 구하고 zero scale은 평균0으로 처리해야 합니다. 한 끝점이 1e308이고 다른 끝점이 1e−300이면 공통 scale 사용 시 작은 쪽이 0으로 소실될 수 있습니다. 검증 기준은 독립 Decimal 계산의 평균이며 최종 float 변환 허용오차를 둡니다. finite endpoints·delta_status/overflow·complete-pair projection warning을 JSON 메타와 note에 보존합니다.

200범주 제한에는 전부 결측인 범주도 포함하며 excluded_categories는 원래 typed identity와 제외수를 유지해야 합니다. 합계·시간축/버킷·추가 group 요청은 사용하지 않으면서 조용히 무시하지 말고 거절하는 것이 API 재현성에 맞습니다.
