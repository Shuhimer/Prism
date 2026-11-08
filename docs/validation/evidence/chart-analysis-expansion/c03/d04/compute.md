# C03-D04 — 실제 D03 교환 후 검토

다섯 D03 존재를 확인하고 네 파일을 읽었다. UX/root의 confidence 설정 반론을 수용하여 fixed95 제안을 수정한다. `confidence_level`은 finite float default .95, 범위 [.5,.999], UI 90/95/99%로 두고 applied parameters/Metrics/Agent summary에 실제 값을 기록하자. alpha와 분리하며 execution scope/budget는 바꾸지 않는다. 90→99에서 CI가 넓어지고 p/OR은 변하지 않는 테스트가 필요하다.

Visual의 zero-area cell 보존과 native identity에 동의한다. zero cell은 표에서 읽되 클릭 UI가 빈 영역을 전 모집단 선택으로 오해하지 않도록 도형은 만들지 않는다. 둘 다 기존 x/group predicates를 가진 상태에서 zero selection을 호출하면 정상 empty population이다. typed numeric keys를 DOUBLE로 바꾸지 않고 날짜/중첩/binary는 scalar category 계약에서 거부한다.

Inference의 conditional OR/CI 상태를 수용한다. **네 count만 수집한다고 SciPy solver 비용까지 상수가 되는 것은 아니다.** 큰 balanced margins의 noncentral-hypergeometric mean/CI 계산 시간을 별도 측정해야 한다. 엔진 query timeout은 SciPy 연산을 중단한다고 주장하지 않는다. 측정 없이 새 row-limit 오류를 만들지 말고, 최소 million-count 통계 fixture의 시간/RSS/지원범위를 기록하자.

Registry는 allowlist lazy import만 수행한다. baseline42에는 None으로 흐르며 Fisher validate_roles를 호출하지 않는다. Mining 실제 Agent 제출이 같은 registry를 쓰는지 확인하고, 기존 chi/McNemar 설정·positive-token preflight를 별도 회귀 검사한다. shared snapshot은 filter 변화와 무관하게 고정된 CI level/방향/status를 보존한다.
