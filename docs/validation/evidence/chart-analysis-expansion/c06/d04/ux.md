C06-D04 — 네 D03 계약의 충돌·공격 검토

Visual의 기본 latest200과 compute의 숨은 window 금지는 실제 사용자 의미가 다릅니다. 저는 전체 기간이 cap 이내면 모두 표시하고, 초과하면 기간 필터/큰 grain 복구 오류를 제안합니다. latest를 제공한다면 명시 선택기와 axis/tooltip의 표시 기간 receipt가 필요하며 기본 뒤에서 적용하면 안 됩니다. cap은 제 D03의20×500 대신 compute의 더 작은 출력 cap도 수용하지만, entity/period/cell 중 무엇을 초과했는지 서버가 반환해야 합니다. rank_order는 visual의 highest/lowest와 compute high/low가 충돌하므로 하나의 enum을 freeze해야 합니다. 빈 entity명과 문자열 결측표현은 quoted label/원래 predicate로 구별합니다. 큰 numeric period가 Float64로 합쳐지는 경우 backend가 명시 거부하고 날짜처럼 위장하지 않아야 합니다.

Inference가 n0 source-group도 남기고 구조상 valid=true로 descriptive-only 실행을 허용한 점을 수용합니다. 브라우저 차단 사례는 (1) 한 열은 computed, 다른 열은 n0/zero variance인 배치에서 각 상태와 Holm family가 유지되는지, (2) 전체유효N이 달라지는 열별 group count를 서로 빌리지 않는지, (3) 선택표만 공개된 widget에서 Metrics/parameters 없이 null p의 이유가 보이는지입니다. p 계산 하위 float underflow/overflow도 numerical 상태로 구분하고 원단위 mean/variance의 null은 text/status로 해석 가능해야 합니다. 큰 설명 footer 대신 compact status와 접근 가능한 group표를 사용합니다.
