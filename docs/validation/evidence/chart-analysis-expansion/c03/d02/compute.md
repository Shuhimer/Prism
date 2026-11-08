# C03-D02 — 실제 네 반대관점 검토 후

다섯 D01 파일 존재를 확인하고 visual/inference/mining/UX 네 파일을 읽었다. 전원 mosaic+Fisher 제안에 동의한다. Visual의 면적0 cell 비클릭/표 보존, UX의 tiny-tile 접근성은 수용 gate다. Mosaic도 Fisher와 같은 pairwise nonmissing 분모를 사용하자. NULL literal을 별도로 합치는 대신 제외 N을 공개한다. count 기반이므로 기존 numeric-Y validator에서 정확히 이 kind만 예외 처리하고 추가 numeric measure를 가짜로 요구하지 않는다.

Inference의 conditional OR+같은 exact CI 정의를 지지한다. Mining의 orientation discovery는 필요하지만 positive-state 선택을 무조건 추가할 필요는 없다. 실제 typed level의 deterministic row/column 순서와 OR 계산 방향을 명시하면 arbitrary 2×2 labeling도 해석 가능하다. 비정규/0/∞ 상태를 분리하고 row/column swap에서 p 불변·OR/CI 역수관계를 테스트한다. CI 수준은 alpha 규제강도와 분리해 95% 고정부터 시작하자.

Coordinator의 중복 dispatch 지적을 수용한다. 현재 analysis/sql/preflight/agent가 각자 chi-square/McNemar 분기를 들고 있으므로 작은 **명시 lazy aggregate-handler registry**를 두고 Fisher를 등록하자. baseline method에는 None을 반환하고 기존 numeric gate로 흐르게 한다. categorical family만 등록하며 GMM·시간분해까지 억지로 넣지 않는다. 중앙 regression test가 registry/catalog/scope의 등록 집합 일치와 baseline42 gate를 검증하고 mining이 실제 Agent 제출 경로를 확인한다. C04 다양성 후보 논의는 유지한다.
