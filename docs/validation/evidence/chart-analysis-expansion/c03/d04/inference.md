C03-D04 — 고전통계·추론·연구설계 반례 검증

D03의 네 상대 응답을 실제로 읽었습니다. registry allowlist, mosaic zero-cell 표, 실제 job·snapshot 검증에 동의합니다. UX와 root가 제안한 별도 confidence_level을 수용하며 고정95% 계약을 수정합니다. 기본 .95, finite [.5,.999], UI90/95/99%를 제안하고 실제 적용값을 parameters/Metrics에 반환합니다. 규제 alpha는 재사용하지 않습니다.

CI는 같은 conditional odds-ratio 객체의 exact equal-tailed interval입니다. Fisher 양측 p는 probability-ordering 정의이므로 이 CI와 유의수준 경계에서 완전히 역관계라고 주장하면 안 됩니다. p<.05 iff CI가1을 제외한다는 테스트/도움말은 금지합니다. confidence 변경에 p·OR는 불변이고 CI 폭은 단조 증가해야 합니다.

차단 테스트는 기준표·단일축 반전의 OR역수/CI역변환/p불변, 두축 반전의 원래 OR복원, 0셀 OR=0/∞와 정확 bound status, 단일수준/빈표 거절, native DECIMAL/HUGEINT의 SQL/frame 일치, 필터 후 N·완전쌍 제외 일치입니다. p는 abs_tol1e-12, 최적화하는 conditional OR/CI는 rel_tol1e-8 기준을 제안합니다. NaN 반환은 undefined 상태가 아니라 명시적 계산실패로 처리합니다.

Mosaic은 면적합1만으로 충분하지 않습니다. 비대칭 주변합과 각 타일 count/N, 0셀의 실제 교집합 선택 count=0, 두 native predicate의 방향도 검증해야 합니다. 노출 OR 방향에 숫자/문자 충돌 label을 구별하는 typed 표시가 필요합니다.
