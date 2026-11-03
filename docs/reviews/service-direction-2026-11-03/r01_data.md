# R1 · data · 현재 데이터 계약 실사

기준은 `4fc7183`이다. 역할은 데이터·시맨틱 아키텍트이며, 아래 사실과 개선 추론을 구분한다.

**확인됨 — 이미 갖춘 기반.** `backend/app/managed_sources.py::run_refresh/finalize`는 SQL 전체 스냅샷을 불변 물리 버전으로 만들고 논리 ID의 현재 포인터를 교체한다. generation·expected_version·active_job 검증으로 오래된 작업 게시를 막고, 컬럼 이름·순서·자료형 서명이 달라지면 이전 성공 버전을 유지한다. `storage.py::pin_scope/resolve_identifier`는 요청 중 버전을 고정한다. `relational.py::create_join/create_pivot`는 파생 정의에 물리 ID와 pinned_dependencies를 저장한다. 따라서 과거의 “원본 갱신과 버전 재현성이 없다”는 진단을 현재 사실로 사용하면 안 된다.

**확인됨 — 전처리·조회 계약.** `preparation.py::validate_source/validate_graph_sources`는 기대 버전 불일치를 거부한다. `register_output`은 레시피 SHA-256, Polars 버전, 다중 소스 계보를 보존한다. 미리보기에는 sampled·입력/행/열 한도를 명시하고, 전체 실행은 새 Parquet를 등록한다. 관계 생성은 기본 many_to_one과 중복 키 검사를 갖추며 DAG join도 cardinality를 검증한다. `execution.py::query`와 `relational.py::table_query`는 가로·세로 페이지 한도와 행 정렬 계약을 반환한다. 이 역시 무제한 pandas 로딩 또는 무검증 조인이라는 과거 공백과 구별해야 한다.

**확인됨 — 남은 경계.** 관리 소스의 source_as_of는 null, freshness는 unknown으로 유지된다. 마지막 성공 시각은 원천 데이터의 최신성을 뜻하지 않는다. `storage.py::profile_source`에는 결측·고유값·자료형이 있지만 단위, 통화, 업무 정의, 허용 결측률 같은 의미 계약은 이 검토 범위에서 확인되지 않았다. 조회 응답에는 chart의 provenance와 달리 실제 물리 버전이 직접 노출되지 않는다. Decimal은 관리 SQL 경로에서 명시적으로 거부하며, 일반 Polars 직렬화는 float로 바꾼다. 이를 금융 정밀도 지원으로 광고할 수 없다.

**추론 — 다음 토론의 중심.** 새로운 수집기보다 버전·계보·신선도·품질·의미를 연결한 작은 공통 계약이 우선이다. 스키마 변경을 일괄 거부하는 현재 정책을 유지하면서, 영향 확인과 승인된 마이그레이션 여정을 설계할 필요가 있다. 컬럼 수준 계보와 원천 일관성 보장은 미검증이다.

**검증 범위.** `test_managed_sources.py`, `test_preparation.py`, `test_query_engine.py` 세 파일을 로컬 실행했으나 5개 통과 표시 이후 진행이 멈춰 본인 프로세스를 중단했다. 전체 통과나 정지 원인은 미검증이다. 해당 파일에 버전 고정·스키마 가드·계보·조인·엔진 일치 테스트가 존재한다는 사실만 확정한다. PostgreSQL/S3 클러스터 테스트는 코드만 확인했고 이번에는 실행하지 않았다.
