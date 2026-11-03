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

다음 예시를 `PRISM_EXTERNAL_CONNECTORS` JSON에 합친다. 일반 사용자는 관리자가 등록한 별칭과 허용 테이블/리소스만 선택한다. 클러스터에서는 모든 항목에 `workspaces` 배열을 추가하고 worker에도 같은 설정을 배포한다.

```json
{
  "ice": {"kind":"iceberg","catalog_properties":{"type":"rest","uri":"https://catalog.example.org"},"credential_env":"PRISM_ICEBERG_CREDENTIAL","tables":["analytics.facts"]},
  "delta": {"kind":"delta","tables":["facts"],"tables_map":{"facts":"s3://approved-bucket/delta/facts"}},
  "bq": {"kind":"bigquery","billing_project":"billing-project","location":"US","maximum_bytes_billed":10737418240,"tables":["project.dataset.facts"]},
  "athena": {"kind":"athena","region":"us-east-1","workgroup":"analytics-readonly","output_location":"s3://approved-query-results/prism/","tables":["AwsDataCatalog.analytics.facts"]},
  "partner": {"kind":"rest","base_url":"https://partner.example.org/api","token_env":"PRISM_PARTNER_TOKEN","tables":["orders"],"resources":{"orders":"/orders"},"max_pages":10000}
}
```

Iceberg는 PyIceberg catalog가 현재 snapshot ID를 고정하고 Arrow 배치를 읽는다. Delta Lake는 delta-rs가 현재 버전의 파일 집합을 읽는다. 둘 다 원본을 이 앱의 Parquet 데이터셋으로 복사한 뒤 기존 Join·차트·분석·대시보드에 연결한다. Delta 원본에는 object store IAM 권한이 필요하며, `storage_options`는 관리자 설정만 허용한다. Iceberg REST catalog 인증은 `PRISM_` 비밀 환경변수로 제공한다.

BigQuery는 ADC/workload identity로 접속하고 허용된 기본 테이블에 대해 `FOR SYSTEM_TIME AS OF` 시점 쿼리를 실행한다. 비용 상한은 관리자의 `maximum_bytes_billed`(기본 10 GiB)이다. 결과는 기본적으로 BigQuery Storage API Arrow 배치로 읽으므로 해당 API 권한이 필요하다. 권한이 없다면 관리자 설정 `use_storage_api:false`로 REST 결과 페이지를 사용할 수 있다. BigQuery time travel 보존기간 밖 자료, 뷰, 외부 테이블은 이 경로에서 지원하지 않는다. Athena는 허용 테이블만 workgroup에서 조회하고 QueryExecutionId의 페이지 결과를 읽는다. 정수·부동소수·불리언은 원래 타입으로, 기타 스칼라 열은 문자열로 적재한다. 대용량 Athena 쿼리는 페이지 결과 API 특성상 느릴 수 있다. 두 원격 서비스는 실제 계정 통합 시험이 남아 있다.

REST는 HTTPS GET 전용이며 관리자 고정 URL·리소스 경로에서 JSON 배열 또는 `{ "items": [...], "next_cursor": "..." }` 응답을 읽는다. `next_cursor`는 같은 URL의 `cursor` 쿼리 매개변수로만 전달한다. 리다이렉트·순환 커서·16 MiB 초과 페이지를 거절하고 Bearer token은 `PRISM_` 환경변수로만 받는다. API가 페이지 사이 원본을 변경하면 일관된 스냅샷을 보장하지 못하므로 제공자 측 snapshot cursor가 필요하다. 이 다섯 유형은 `POST /api/connectors/table`을 사용하고 다른 연결과 동일하게 기본 60초 제한과 작업 대기열을 쓴다.

## SQL 데이터베이스 10종

| DB | 드라이버/URL 시작 | 이번 검증 |
|---|---|---|
| PostgreSQL | psycopg 3 DSN | 서버 커서·읽기 전용 트랜잭션 코드/모의 적재 경로 시험 |
| MySQL | `mysql+pymysql://` | 드라이버 초기화·허용 경로 시험 |
| MariaDB | `mysql+pymysql://` | 드라이버 초기화·허용 경로 시험 |
| Oracle | `oracle+oracledb://` | Thin 드라이버 초기화·허용 경로 시험 |
| SQL Server | `mssql+pyodbc://` | 드라이버 초기화·허용 경로 시험. 컨테이너의 FreeTDS ODBC 설치 필요 |
| SQLite | `sqlite:///` | 실제 읽기 전용 파일에서 스냅샷 생성 확인 |
| DuckDB | `duckdb:///` | 실제 읽기 전용 파일에서 스냅샷 생성 확인 |
| ClickHouse | `clickhousedb://` | 드라이버 초기화·허용 경로 시험 |
| Trino | `trino://` | 드라이버 초기화·허용 경로 시험 |
| Snowflake | `snowflake://` | SQLAlchemy 2.0 호환 드라이버 초기화·허용 경로 시험 |

나머지 7개 원격 DB는 실제 계정·서비스 연결 검증이 남아 있다. 각 DB별 서버 커서/스트리밍 효율은 드라이버마다 다르므로 1억 행 성능 보증으로 해석할 수 없다. SQL Server FreeTDS의 TLS·인증은 배포 환경에서 시험해야 한다.

## 관리자 등록과 권한

서버의 `PRISM_EXTERNAL_CONNECTORS` JSON에 허용 연결을 등록한다. 자격증명은 별도 `PRISM_` 환경변수나 클라우드 workload identity로 주입한다. 연결 목록 API는 비밀·버킷·접두사·URL을 반환하지 않는다. 클러스터 모드에서는 각 연결의 `workspaces`에 현재 워크스페이스가 포함돼야 목록에 표시되고 실행된다. API와 작업 worker에 동일한 설정·비밀과 파일 권한이 필요하다.

```json
{
  "warehouse": {"kind":"mysql","dsn_env":"PRISM_MYSQL_DSN","tables":["analytics.facts"],"workspaces":["workspace-id"]},
  "events": {"kind":"s3","bucket":"analytics-lake","prefix":"curated/","workspaces":["workspace-id"]},
  "archive": {"kind":"gcs","bucket":"archive-data","prefix":"exports/","workspaces":["workspace-id"]},
  "partner": {"kind":"https","base_url":"https://files.example.org/exports","prefix":"approved/","workspaces":["workspace-id"]},
  "legacy": {"kind":"jdbc","jar":"vendor-driver.jar","driver_class":"org.example.Driver","jdbc_url_env":"PRISM_LEGACY_URL","username_env":"PRISM_LEGACY_USER","password_env":"PRISM_LEGACY_PASSWORD","tables":["PUBLIC.FACTS"],"workspaces":["workspace-id"]}
}
```

JDBC는 관리자가 `PRISM_JDBC_DRIVER_DIR`에 JAR를 읽기 전용으로 배치하고 `python tools/register_jdbc_connector.py --help`로 비밀 값 없는 등록 manifest를 만든다. 배포 담당자가 그 manifest를 `PRISM_EXTERNAL_CONNECTORS` 설정으로 반영한다. JAR 실행 코드는 프로세스 안에서 실행되므로 신뢰하는 벤더 드라이버만 등록해야 한다. 일반 사용자는 JAR·URL·드라이버 클래스·자격증명을 API로 전달하거나 수정할 수 없다. H2 JDBC JAR로 실제 2행 스냅샷 생성 시험을 통과했다. 여러 커스텀 JAR의 JVM 클래스 로더 상호작용은 배포별 시험이 필요하다.

## 제한 시간·스냅샷 계약

모든 외부 연결 요청은 `timeout_seconds` 기본 **60초**, 허용 범위 **1~3,600초**이며 모델러에서 바꿀 수 있다. PostgreSQL은 접속과 SQL 문장, JDBC는 로그인과 JDBC Statement, S3/GCS/Azure/HTTPS/SFTP 및 다른 SQL 드라이버는 각 SDK/드라이버가 지원하는 접속·읽기 제한에 적용한다. 신규 Iceberg/Delta/BigQuery/Athena/REST 경로는 읽기 중 경과 시간을 검사하지만 Iceberg/Delta SDK의 개별 원격 요청을 강제로 중단하지는 못한다. 클러스터 작업 자체는 별도 `PRISM_TASK_TIME_LIMIT`가 상한이다.

SQL은 관리자가 허용한 `스키마.테이블`에서만 읽고 식별자를 인용한다. 임의 SQL은 받지 않는다. PostgreSQL은 읽기 전용 트랜잭션과 서버 커서, JDBC는 읽기 전용 힌트와 Statement fetch size를 사용한다. 다른 원격 DB는 최소 SELECT 권한의 계정을 별도로 제공해야 한다. SQL/객체 결과는 임시 파일에 쓰고 기존 데이터셋 등록 경로에 넣은 뒤 정리한다. S3는 ETag/VersionId, GCS는 generation, Azure는 ETag로 객체 변경을 감지한다. SFTP는 크기·수정시간을 앞뒤로 확인한다. HTTPS는 리다이렉트를 막고 5GiB 읽기 한도를 적용한다. 원본 데이터가 변경되면 새 가져오기 작업으로 새 데이터셋을 만든다.

기본 상한은 1억 행, 객체·스냅샷 5GiB이다. `PRISM_CONNECTOR_MAX_ROWS`, `PRISM_CONNECTOR_MAX_BYTES`로 조정할 수 있다. 열은 앱 차원 고정 개수 제한 없이 처리하나 행 배치의 셀 수를 제한한다. PostgreSQL NUMERIC/다른 SQL DECIMAL/JDBC DECIMAL은 Float64로 변환하므로 정확한 금액 소수 연산에 이 경로를 그대로 사용하지 않는다. JSON·배열·바이너리 등 평면 스칼라가 아닌 열은 거절한다. 사용자에게는 실행 결과의 데이터셋 ID만 반환하며 기존 차트·Join·통계·마이닝·대시보드에 연결된다.

API: `GET /api/connectors`; `POST /api/connectors/postgres`, `/sql`, `/jdbc`, `/s3`, `/object`. POST는 기존 로컬/클러스터 작업 상태를 반환한다. 원본 credential 회전, JDBC manifest 갱신, workload identity/IAM 부여는 운영 배포 관리 영역이다.

### Kubernetes에서 JDBC 드라이버 배포

Helm `runtime.jdbcDriverObjects`에 신뢰하는 JAR의 S3 객체 키와 SHA-256을 적는다. 예: `[{key: approved/vendor-driver.jar, sha256: <64자 소문자 해시>}]`. API·worker pod의 init container가 `PRISM_S3_BUCKET`에서 JAR를 받아 해시를 확인하고 `/app/jdbc-drivers` 읽기 전용 경로로 전달한다. 크기 256 MiB를 넘는 JAR는 거절한다. 드라이버는 쿠버네티스 Secret에 바이너리로 넣지 않는다. 배포 예시는 `deploy/helm/prism/values.yaml`을 참조한다. 등록 도구 `tools/register_jdbc_connector.py`의 manifest와 `runtime.existingSecret`의 URL/사용자/비밀번호 환경변수를 배포 담당자가 동기화해야 한다.

JDBC 재현 테스트: 신뢰하는 H2 JAR가 준비된 경우 `PYTHONPATH=backend .venv/bin/python tools/jdbc_h2_smoke.py --jar <JAR 경로>`를 실행한다. 실제 JDBC 연결, 2행 조회, Parquet 데이터셋 등록을 확인한다. 이 검증은 임의 벤더 JDBC 드라이버의 호환성을 보증하지 않는다.
