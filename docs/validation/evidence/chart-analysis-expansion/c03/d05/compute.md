# C03-D05 — 최종 표결

다섯 D04 존재와 네 상대 응답을 확인했다. **Mosaic + Fisher exact 구현에 찬성한다.** fixed95 제안은 실제 반론에 따라 confidence_level default .95, finite [.5,.999], UI90/95/99로 수정한다. p와 conditional OR는 level에 무관하고 exact equal-tailed CI만 변한다. Fisher probability-ordering p와 CI가 완전 역관계라는 설명/테스트를 하지 않는다.

중앙 소유권은 allowlist lazy aggregate registry, SQL/frame/preflight hooks, schema/feature_policy/scope/catalog/parameters/candidate guards, chart contracts/service와 중앙 회귀 tests다. mining의 Agent 경로는 같은 registry를 호출하도록 직접 조율했다. Registry 밖 baseline42는 이전 numeric 검증으로 흐르며 C01/C02 입력정책도 별도 보호한다. module identifier fisher_exact→fisher.py/동일4APIs는 inference와 확정했다.

Mosaic은 numeric Y 없이 distinct scalar x/group, full complete-pair count, 각 축1–20 levels, ≤400cells다. 0셀은 표에 남기고 면적을 만들지 않는다. 400개 교집합 selector의 frontend 한도는 별도 UI gate다. typed native predicates를 유지하고 한 수준 축은 정상 폭/높이1이다.

Fisher는 exact2×2 positive margins, independent design, full-only, typed orientation, conditional OR/같은 정의 CI와 0/infinite/unbounded 상태를 보존한다. fixture p=.10256410256410256, OR≈9.4693289196, 95%CI≈[.5364820878,686.4840313] 및 반전·level단조성·필터후 N이 차단 gate다. million-count solver 비용은 별도 측정하고 1억행 인증으로 부르지 않는다. 구현 trigger까지 소스 수정 없이 중지한다.
