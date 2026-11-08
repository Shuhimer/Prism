C03-D05 — 고전통계·추론·연구설계 최종 찬성

모든 D04를 실제로 읽었습니다. Mosaic + Fisher exact와 별도 confidence_level(.95 기본, finite [.5,.999], UI90/95/99%)를 승인합니다. C03 D03의 고정95 제안을 이 실제 토론 결과로 수정합니다. p·conditional OR는 confidence와 무관하고 CI는 중첩되어야 합니다.

담당은 analytics/fisher.py 및 tests/analytics/test_expansion_fisher.py입니다. method=fisher_exact, validate_roles/run_sql/run_frame/preflight 네 API를 제공하고 중앙 allowlist registry와 연결합니다. full auto/exact, 두 categorical 역할·양의 2×2 주변합, typed 결정적 방향, conditional OR·같은 정의의 equal-tailed exact CI, zero/infinite/unbounded status를 보존합니다. p와 CI의 양측 정의가 달라 유의성 경계에서 완전 역관계라고 주장하지 않습니다.

기준표 [[6,2],[1,4]], 단일/양축 반전, 0셀 경계, CI90/95/99 중첩, 큰 정밀 숫자, NULL/Inf 제외, 실제 필터·SQL/frame·전수 실행을 검증하겠습니다. Compute의 비용 반론을 수용해 raw rows 없이 million-total balanced/asymmetric 표에서 solver 시간·RSS를 별도로 기록합니다. SQL timeout이 SciPy까지 중단한다고 주장하거나 측정 없이 source-row cap을 추가하지 않습니다.

Visual의 한 수준 mosaic 허용에 동의합니다. 설명 차트의 최소 수준은 Fisher의 2×2 조건과 분리해야 합니다. UX의 400셀 접근성·경계값 노출, mining의 actual job/summary/snapshot 검증도 승인 조건입니다. 전체 D05와 구현 trigger를 기다립니다.
