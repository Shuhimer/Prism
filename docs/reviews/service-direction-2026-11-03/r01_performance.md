# R1 · performance · 현재 구현과 측정의 경계

**확인됨 — 실행 기반.** `backend/app/polars_engine.py::collect/source`는 Parquet lazy scan, 필터, 재귀 join 및 streaming 수집을 구현한다. `execution.py::query`는 열·행 창을 제한하지만 가상 데이터셋에는 전체 열 기준 정렬을 수행한다. 따라서 작은 응답이 작은 서버 작업을 뜻하지 않는다. `polars_engine.py::unsafe_reason`과 `execution.py::_chart`에는 큰 join build-side·고카디널리티 집계 등의 DuckDB spill 보조 경로가 있다. 이는 작업 하나의 엔진 선택이며 분산 쿼리 실행 증거는 아니다.

**확인됨 — 제한된 규모 실측 기록.** `backend/benchmarks/large_scale.py`와 `docs/benchmarks/polars-100000001.json`은 실제 100,000,001행, 4열, 1,000행 차원표와 단일 join을 사용한다. 저장된 Polars 필터 join 집계는 2.385초, 프로세스 최대 RSS는 963.35MiB다. 조건은 CPU quota 4, 가용 메모리 16GiB, 파일 캐시 미삭제, 1회다. `query_memory=256MB`와 별개로 `polars_memory_limit_enforced=false`가 명시된다. 이 값을 일반적인 1억행 응답 보장이나 Polars 메모리 상한으로 읽으면 안 된다. 다단계 join은 재귀 구현이 있으나 이 기록에는 없고, 넓은 열·큰 양쪽 입력·키 편향·다대다 팽창의 조합도 미검증이다.

**확인됨 — 캐시와 동시 요청.** `cluster/cache.py::fingerprint/reuse/complete`는 workspace·정의·버전 pin·필터 기준 재사용과 TTL/결과 크기 제한을 구현한다. `docs/benchmarks/release-load.json`은 3개 workspace의 각 1,000행 데이터에 12개 동시 요청, 단계별 36건 성공을 기록한다. 실제 고유 작업은 3개다. 이는 singleflight와 warm 재사용 증거이며 12개 독립 대용량 쿼리 처리량 증거는 아니다.

**확인됨 — 화면 경계.** `frontend/src/virtualGrid.ts`, `VirtualTable.tsx`는 양축 가상화를 제공한다. `backend/tests/cluster/browser_wide.py`는 실제 1,000열×200행과 응답을 모킹한 1억행 스크롤 기하를 명확히 나눈다. `docs/benchmarks/chart-render.json`의 5,000점 중앙값은 Canvas 195.9ms, WebGL 232ms이며 SwiftShader, 5회, 네트워크 제외다. 물리 GPU 우위는 미검증이다.

**추론 및 다음 검증.** 우선 독립 쿼리/동일 쿼리, cold/warm, 데이터 폭·join 팽창을 분리하여 대기시간·실행시간·RSS·임시디스크·취소 후 회수·화면 반응을 함께 측정해야 한다. 이번 라운드는 코드와 기존 JSON을 열람했으며 벤치마크나 테스트를 실행하지 않았다. 대규모 분산 성능 목표는 아직 제안 단계다.
