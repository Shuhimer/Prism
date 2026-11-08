# 데이터 저장·연결 방식 조사와 지원 현황

> **시점 기록:** 아래 검토·설계·측정 수치와 당시 미구현 항목은 작성 시점의 근거를 보존한다. 현재 기능·운영 계약은 [현행 문서 목록](../../README.md)을 기준으로 확인한다.


조사일: 2026-11-02. [Apache Iceberg](https://iceberg.apache.org/), [Delta Lake](https://docs.delta.io/index.html), [Amazon S3](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html), [Google Cloud Storage](https://cloud.google.com/storage/docs/introduction), [Azure Blob](https://learn.microsoft.com/en-us/azure/storage/blobs/storage-blobs-introduction), [PostgreSQL COPY](https://www.postgresql.org/docs/current/sql-copy.html), [Snowflake 데이터 적재](https://docs.snowflake.com/en/user-guide/data-load-overview) 공식 문서를 확인했다. 최근 방식은 객체 저장소·Parquet와 개방형 테이블 포맷, SQL 웨어하우스, 읽기 전용 연합 조회, 스냅샷/변경 데이터 캡처가 함께 사용된다. 이번 구현은 원본의 **불변 데이터셋 스냅샷**을 만들어 기존 차트·Join·분석·대시보드에 연결한다. Iceberg/Delta의 현재 버전 메타데이터를 읽지만 CDC는 제공하지 않는다.

## 사용할 수 있는 10개 연결 경로

| 경로 | 지원 형태 |
|---|---|
| 1. 브라우저 파일 업로드 | CSV·JSON·Parquet·Excel, 기존 직접 S3 multipart 업로드 포함 |
| 2. 서버 파일 | 관리된 가져오기 경로, 분할 Parquet 디렉터리 포함 |
| 3. 워크스페이스 S3 inbox | 기존 내부 S3 객체 가져오기 |
| 4. 외부 Amazon S3 / S3 호환 | 관리자가 허용한 버킷·접두사, 단일 파일 |
| 5. Google Cloud Storage | ADC/workload identity와 허용 버킷·접두사 |
| 6. Azure Blob Storage | 관리자가 주입한 연결 문자열과 허용 컨테이너·접두사 |
| 7. HTTPS 파일 | 관리자가 등록한 HTTPS 기준 URL 아래 단일 파일; 리다이렉트 금지 |
| 8. SFTP 파일 | 서버가 검증한 SSH host key, 관리자 계정·루트 경로 |
| 9. SQL 데이터베이스·웨어하우스 | 아래 10종을 허용 테이블에서 가져오기 |
| 10. 관리자 커스텀 JDBC | 승인된 JAR·드라이버 클래스·허용 테이블 |

위 10개는 초기 **연결 경로** 기준이다. 이후 Iceberg, Delta Lake, BigQuery, Athena, REST JSON API를 별도 연결 유형으로 추가했다. S3 inbox와 외부 S3는 같은 프로토콜이지만 다른 권한·UI 경로다. SQL 구현은 DB API/SQLAlchemy가 반영한 결과를 Parquet로 구체화한다. 실시간 동기화를 뜻하지 않는다.

## 추가된 레이크·웨어하우스·API 연결

연결 등록과 자격증명 변경은 **설정 → 데이터 연결**에서 수행한다. UI 등록부는 현재 워크스페이스의 메타데이터 DB에 저장되며 API와 worker가 함께 사용한다. 유형별 입력 형식은 [설치 안내](../../install/04-connectors.md)와 [화면 가이드](../../product/data-connections.md)를 참고한다.

Iceberg는 PyIceberg catalog가 현재 snapshot ID를 고정하고 Arrow 배치를 읽는다. Delta Lake는 delta-rs가 현재 버전의 파일 집합을 읽는다. 둘 다 원본을 이 앱의 Parquet 데이터셋으로 복사한 뒤 기존 Join·차트·분석·대시보드에 연결한다. Delta 원본에는 object store IAM 권한이 필요하며, 저장소 인증은 실행 환경의 클라우드 ID를 사용한다. Iceberg REST catalog 인증정보는 관리자 UI에서 암호화 저장한다.

BigQuery는 ADC/workload identity로 접속하고 허용된 기본 테이블에 대해 `FOR SYSTEM_TIME AS OF` 시점 쿼리를 실행한다. 비용 상한은 관리자의 `maximum_bytes_billed`(기본 10 GiB)이다. 결과는 기본적으로 BigQuery Storage API Arrow 배치로 읽으므로 해당 API 권한이 필요하다. UI 등록의 BigQuery 연결은 Storage API 권한을 준비해야 한다. BigQuery time travel 보존기간 밖 자료, 뷰, 외부 테이블은 이 경로에서 지원하지 않는다. Athena는 허용 테이블만 workgroup에서 조회하고 QueryExecutionId의 페이지 결과를 읽는다. 정수·부동소수·불리언은 원래 타입으로, 기타 스칼라 열은 문자열로 적재한다. 대용량 Athena 쿼리는 페이지 결과 API 특성상 느릴 수 있다. 두 원격 서비스는 실제 계정 통합 시험이 남아 있다.

REST는 HTTPS GET 전용이며 관리자 고정 URL·리소스 경로에서 JSON 배열 또는 `{ "items": [...], "next_cursor": "..." }` 응답을 읽는다. `next_cursor`는 같은 URL의 `cursor` 쿼리 매개변수로만 전달한다. 리다이렉트·순환 커서·16 MiB 초과 페이지를 거절하고 Bearer token은 관리자 UI에서 암호화해 등록한다. API가 페이지 사이 원본을 변경하면 일관된 스냅샷을 보장하지 못하므로 제공자 측 snapshot cursor가 필요하다. 이 다섯 유형은 `POST /api/connectors/table`을 사용하고 다른 연결과 동일하게 기본 60초 제한과 작업 대기열을 쓴다.

## SQL 데이터베이스 10종

| DB | 드라이버/URL 시작 | 이번 검증 |
|---|---|---|
| PostgreSQL | psycopg 3 DSN | 서버 커서·읽기 전용 트랜잭션 코드/모의 적재 경로 시험 |
| MySQL | `mysql+pymysql://` | 드라이버 초기화·허용 경로 시험 |
| MariaDB | `mysql+pymysql://` | 드라이버 초기화·허용 경로 시험 |
| Oracle | `oracle+oracledb://` | Thin 드라이버 초기화·허용 경로 시험 |
| SQL Server | `mssql+pyodbc://` | 드라이버 초기화·허용 경로 시험. 컨테이너의 FreeTDS ODBC 설치 필요 |
| SQLite | 파일 업로드 | 실제 읽기 전용 파일에서 스냅샷 생성 확인 |
| DuckDB | 파일 업로드 | 실제 읽기 전용 파일에서 스냅샷 생성 확인 |
| ClickHouse | `clickhousedb://` | 드라이버 초기화·허용 경로 시험 |
| Trino | `trino://` | 드라이버 초기화·허용 경로 시험 |
| Snowflake | `snowflake://` | SQLAlchemy 2.0 호환 드라이버 초기화·허용 경로 시험 |

나머지 7개 원격 DB는 실제 계정·서비스 연결 검증이 남아 있다. 각 DB별 서버 커서/스트리밍 효율은 드라이버마다 다르므로 1억 행 성능 보증으로 해석할 수 없다. SQL Server FreeTDS의 TLS·인증은 배포 환경에서 시험해야 한다.

## 관리자 등록과 권한

관리자 UI에 연결 URI·인증정보·허용 테이블을 등록한다. 환경변수 연결 목록은 읽지 않는다. `GET /api/admin/connections`는 폼 스키마와 비밀값을 제거한 설정을 제공하고, 저장은 `POST /api/admin/connections`, 테스트는 `POST /api/admin/connections/{alias}/test`를 사용한다. 일반 사용자는 `GET /api/connectors`의 안전한 별칭·유형·허용 테이블 목록으로 가져온다.

JDBC는 신뢰할 수 있는 공급자의 JAR를 `PRISM_JDBC_DRIVER_DIR`에 읽기 전용으로 배치한 뒤 UI에서 파일명·드라이버 클래스·접속 정보를 지정한다. 일반 사용자는 드라이버나 인증정보를 수정할 수 없다. 여러 JAR의 JVM 클래스 로더 상호작용은 배포별 시험이 필요하다.

## 제한 시간·스냅샷 계약

모든 외부 연결 요청은 `timeout_seconds` 기본 **60초**, 허용 범위 **1~3,600초**이며 모델러에서 바꿀 수 있다. PostgreSQL은 접속과 SQL 문장, JDBC는 로그인과 JDBC Statement, S3/GCS/Azure/HTTPS/SFTP 및 다른 SQL 드라이버는 각 SDK/드라이버가 지원하는 접속·읽기 제한에 적용한다. 신규 Iceberg/Delta/BigQuery/Athena/REST 경로는 읽기 중 경과 시간을 검사하지만 Iceberg/Delta SDK의 개별 원격 요청을 강제로 중단하지는 못한다. 클러스터 작업 자체는 별도 `PRISM_TASK_TIME_LIMIT`가 상한이다.

SQL은 관리자가 허용한 `스키마.테이블`에서만 읽고 식별자를 인용한다. 임의 SQL은 받지 않는다. PostgreSQL은 읽기 전용 트랜잭션과 서버 커서, JDBC는 읽기 전용 힌트와 Statement fetch size를 사용한다. 다른 원격 DB는 최소 SELECT 권한의 계정을 별도로 제공해야 한다. SQL/객체 결과는 임시 파일에 쓰고 기존 데이터셋 등록 경로에 넣은 뒤 정리한다. S3는 ETag/VersionId, GCS는 generation, Azure는 ETag로 객체 변경을 감지한다. SFTP는 크기·수정시간을 앞뒤로 확인한다. HTTPS는 리다이렉트를 막고 5GiB 읽기 한도를 적용한다. 원본 데이터가 변경되면 새 가져오기 작업으로 새 데이터셋을 만든다.

기본 상한은 1억 행, 객체·스냅샷 5GiB이다. `PRISM_CONNECTOR_MAX_ROWS`, `PRISM_CONNECTOR_MAX_BYTES`로 조정할 수 있다. 열은 앱 차원 고정 개수 제한 없이 처리하나 행 배치의 셀 수를 제한한다. PostgreSQL NUMERIC/다른 SQL DECIMAL/JDBC DECIMAL은 Float64로 변환하므로 정확한 금액 소수 연산에 이 경로를 그대로 사용하지 않는다. JSON·배열·바이너리 등 평면 스칼라가 아닌 열은 거절한다. 사용자에게는 실행 결과의 데이터셋 ID만 반환하며 기존 차트·Join·통계·마이닝·대시보드에 연결된다.

API: `GET /api/connectors`; `POST /api/connectors/postgres`, `/sql`, `/jdbc`, `/s3`, `/object`. POST는 기존 로컬/클러스터 작업 상태를 반환한다. 연결 credential 교체는 관리자 UI에서 수행한다. JDBC 파일 배포와 workload identity/IAM 부여는 운영 배포 관리 영역이다.

### Kubernetes에서 JDBC 드라이버 배포

Helm `runtime.jdbcDriverObjects`에 신뢰하는 JAR의 S3 객체 키와 SHA-256을 적는다. 예: `[{key: approved/vendor-driver.jar, sha256: <64자 소문자 해시>}]`. API·worker pod의 init container가 `PRISM_S3_BUCKET`에서 JAR를 받아 해시를 확인하고 `/app/jdbc-drivers` 읽기 전용 경로로 전달한다. 크기 256 MiB를 넘는 JAR는 거절한다. 드라이버는 쿠버네티스 Secret에 바이너리로 넣지 않는다. 배포 예시는 `deploy/helm/prism/values.yaml`을 참조한다. 드라이버 파일 배포 후 연결 정보는 관리자 UI에서 등록한다.

JDBC 재현 테스트: 신뢰하는 H2 JAR가 준비된 경우 `PYTHONPATH=backend .venv/bin/python tools/jdbc_h2_smoke.py --jar <JAR 경로>`를 실행한다. 실제 JDBC 연결, 2행 조회, Parquet 데이터셋 등록을 확인한다. 이 검증은 임의 벤더 JDBC 드라이버의 호환성을 보증하지 않는다.


## Parameterized SQL datasets

`features/connections/query/` separates parameter recipes (`spec.py`), SQL AST permissions (`validation.py`), bounded SQLAlchemy extraction (`execution.py`), and JDBC prepared statements (`jdbc.py`). `POST /api/connectors/query/test` queues a 100-row preview; `POST /api/connectors/query` queues a snapshot. Both take connection/name/sql/parameters/timezone/timeout_seconds. `POST /api/managed-sources` also accepts these fields and optional refresh_interval_seconds; legacy table-based requests remain supported.

Parameters are bound values, not identifier substitution. Dynamic recipes resolve in the worker on each run. All table references (including CTEs/subqueries) must belong to the administrator allowlist. SELECT-only AST, safe function vocabulary, read-only uploaded database handles and least-privilege external credentials form separate controls. The preview output cap does not cap source query scan/aggregation cost. External drivers require deployment-level timeout and connectivity validation.


### Preview revision and initial registration

SQL previews include `connection_revision`. Pass it back as optional `expected_connection_revision` when confirming a snapshot or a new managed source. A changed connection is rejected with HTTP 409 and `X-Prism-Error-Code: connection_revision_changed`; refresh the connection and retest. Extraction checks the revision again before publishing a dataset, and initial managed-source creation checks it inside the catalog transaction. The optional field preserves older API clients; the application UI always supplies it. It is not persisted in a managed source, so later approved connection updates do not permanently block scheduled refreshes.

New remote SQL sources default to `refresh_interval_seconds=3600` when omitted. The UI displays 60 minutes, permits whole minutes 1–43,200 and submits seconds. Explicit `null` disables scheduling. Omitted SQLite/DuckDB upload connections stay file-driven; existing source schedules are not migrated.

### Embedded JVM lifecycle

All three JDBC entry points (connection probe, legacy import and parameterized SQL) use `features/connections/jvm.py`. A process-local lock serializes first JVM startup. JPype starts with `-Xrs` and `interrupt=False` so the JVM does not replace Python/Uvicorn/Celery signal handlers. Approved JARs are added to the existing classpath on later calls. `backend/tests/data/test_jdbc_runtime.py` verifies concurrent startup; `tools/sql_registration_browser.py --static-dir <built frontend directory>` exercises actual H2/JDBC registration, refresh and clean API shutdown. Uvicorn can exit with SIGTERM after completing its lifespan; the acceptance check requires its shutdown-complete log and rejects Python fatal errors rather than requiring exit code zero alone.

Initial SQL registration joins a first build already owned by the scheduler. `initialManagedBuild.ts` reuses a completed current version or waits for `active_job`; an idle-to-reservation race returning409 triggers one authoritative source-state reread. It never turns an unrelated conflict without an active/completed build into success. The H2 UI acceptance injects503 before first manual submission and409 for the scheduler race, then verifies one source, one dataset and one published version; dataset-readback retries reuse that same result.
