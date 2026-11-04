# 4. 데이터 연결

[설치 목차](README.md) · 상세 보장 범위: [커넥터 계약](../product/connector-guarantees.md)

원본 DB 10종을 모두 설치할 필요는 없다. **이미 운영 중인 데이터 원본에 읽기 계정을 발급하고 Prism이 접속하도록 구성**한다. 표준 앱 이미지에는 지원 드라이버가 포함되며, custom JDBC JAR·CA·SFTP host key 등 환경별 파일은 별도로 공급한다.

최소 Docker 설치에서 파일 업로드만 보인다면 [최소 설치에 DB·S3 연결 추가](01-local.md#최소-설치에-dbs3-연결-추가)를 먼저 참고하세요. 커넥터 지원과 실제 연결 등록은 별개이며, 일반 연결은 현재 서버 설정으로 등록합니다.

## 공통 등록과 자격증명

`PRISM_EXTERNAL_CONNECTORS`는 연결 별칭을 키로 하는 JSON 객체다. [예제](examples/connectors.json)를 필요한 연결만 남겨 수정한다. 연결에서 참조하는 환경변수명은 `PRISM_`으로 시작해야 한다. DSN/토큰은 JSON에 직접 넣지 않고 Secret 환경변수를 참조한다. cluster 모드에서 `workspaces`는 연결을 사용할 workspace ID 목록이다.

```json
{
  "warehouse": {
    "kind": "postgres",
    "dsn_env": "PRISM_WAREHOUSE_DSN",
    "tables": ["analytics.facts"],
    "workspaces": ["analytics-team"]
  }
}
```

위 JSON을 한 줄로 직렬화해 runtime Secret의 `PRISM_EXTERNAL_CONNECTORS`에 저장하고 `PRISM_WAREHOUSE_DSN`도 추가한다. API와 모든 worker에 동일하게 주입한 뒤 재시작한다. `kubectl --from-env-file`은 shell 스크립트를 실행하지 않으므로 `$VARIABLE` 치환이나 `export` 문법을 넣지 않는다. JSON에는 실제 비밀번호가 없어도 내부 주소·테이블 정보가 있으므로 접근을 제한한다.

UI의 **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 별칭과 허용 테이블/객체를 선택해 소량을 먼저 가져온다. 기본 timeout은 **60초**, 사용자 설정은 **1–3,600초**다. 연결 timeout과 전체 작업 hard timeout은 다르며 드라이버별 취소 보장도 다르다. 기본 import 상한은 `PRISM_CONNECTOR_MAX_ROWS=100000000`, `PRISM_CONNECTOR_MAX_BYTES=5368709120`이다. 필요하면 실행 용량과 함께 상한을 조정한다. **컬럼 수 256 제한을 뜻하는 설정은 아니다.**

## DB 10종

모두 `kind`, `dsn_env`, `tables`, `workspaces`를 사용한다. 아래 DSN은 형식 예시이며 비밀번호 URL 인코딩·TLS 파라미터는 해당 드라이버와 서버 설정에 맞춘다.

| DB / kind | DSN 예시 | 추가 준비 |
| --- | --- | --- |
| PostgreSQL / `postgres` | `postgresql://user:password@host:5432/db?sslmode=require` | 읽기 전용 계정·schema/table 권한 |
| MySQL / `mysql` | `mysql+pymysql://user:password@host:3306/db` | CA 기반 TLS 및 charset 확인 |
| MariaDB / `mariadb` | `mysql+pymysql://user:password@host:3306/db` | 호환 드라이버 사용 |
| Oracle / `oracle` | `oracle+oracledb://user:password@host:1521/?service_name=ORCLPDB1` | 기본 thin mode; wallet/특수 인증은 별도 이미지·마운트 검증 |
| SQL Server / `sqlserver` | `mssql+pyodbc://user:password@host:1433/db?driver=FreeTDS` | 이미지의 FreeTDS 사용; TDS/TLS/CA 설정 검증 |
| SQLite / `sqlite` | `sqlite:////sources/source.db` | 서버의 읽기 전용 파일; API/worker에 같은 경로 필요 |
| DuckDB / `duckdb` | `duckdb:////sources/source.duckdb` | 서버의 읽기 전용 파일; 외부 SQL 원본 연결 용도 |
| ClickHouse / `clickhouse` | `clickhousedb://user:password@host:8123/db` | HTTP(S) SQL endpoint; TLS endpoint 옵션 적용 |
| Trino / `trino` | `trino://user@host:8080/catalog/schema` | 실제 인증/TLS 방식의 드라이버 옵션 적용 |
| Snowflake / `snowflake` | `snowflake://user:password@account/db/schema?warehouse=WH&role=ROLE` | warehouse 사용 권한·과금·인증 방식 확인 |

비밀번호 없는 DSN 예시는 무인증 운영을 권장하는 뜻이 아니다. 예를 들어 Trino의 enterprise 인증 방식은 해당 SQLAlchemy dialect 설정까지 검증해야 한다. 원본 DB 접근은 관리자가 허용한 테이블 범위로 제한한다. 앱의 허용 목록과 별도로 원본 DB 계정을 읽기 전용으로 만든다. 운영 DB에 사용자 자유 SQL을 그대로 실행하는 설치 구조가 아니다.

SQL 온라인 데이터셋은 수동/예약 **전체 스냅샷 갱신**을 지원한다. Direct Query·CDC·증분 수집으로 해석하지 않는다. 데이터 원본 갱신이 파생 Join/전처리 결과를 자동 재계산하는 것도 아니다. 자세한 범위는 [SQL 갱신](../product/sql-refresh.md)에 있다.

## 파일·객체·Lakehouse·API 연결

다음 항목에서 cluster 연결에는 공통 `workspaces`를 추가한다. 파일 연결은 지원되는 CSV·Parquet·JSON·Excel 파일을 읽으며, 원본별 지원 확장자·파일 크기를 UI와 커넥터 계약에서 확인한다. 디렉터리 전체나 파티션 dataset을 단일 파일처럼 지정하지 않는다.

| 방식 / kind | 연결 설정의 주요 필드 | 인프라·인증 준비 |
| --- | --- | --- |
| 파일 업로드 | 별도 연결 등록 없음 | 브라우저 → API 또는 선택 S3 직접 업로드 |
| 서버 파일 가져오기 | 로컬 `DATA_VIZ_IMPORT_ROOT` | 허용 루트 아래 읽기 파일; cluster에서는 지정 S3 inbox 절차 사용 |
| S3 / `s3` | `bucket`, `prefix`, 선택 `region`, `endpoint_url` | boto3 자격증명 체인/IAM, 대상 버킷 읽기 권한 |
| GCS / `gcs` | `bucket`, `prefix` | Google ADC 또는 workload identity, Storage 읽기 권한 |
| Azure Blob / `azure` | `container`, `prefix`, `connection_string_env` | `PRISM_...` 연결 문자열 Secret |
| HTTPS 파일 / `https` | `base_url`, `prefix` | HTTPS 직접 파일 주소; redirect 미지원 |
| SFTP / `sftp` | `host`, `port`, `username`, `root`, `prefix`, `password_env`, `known_hosts_path` | 비밀번호 Secret·검증된 host key 파일, 포트 22 |
| Iceberg / `iceberg` | `catalog_properties`, `credential_env`, `tables` | REST 등 지원 catalog + 실제 데이터 저장소 읽기 권한 |
| Delta Lake / `delta` | `tables`, `tables_map` | 테이블 경로의 transaction log와 파일 읽기 권한 |
| BigQuery / `bigquery` | `billing_project`, `location`, `maximum_bytes_billed`, `tables` | ADC, query job 생성 권한·읽기 권한·과금 프로젝트 |
| Athena / `athena` | `region`, `workgroup`, `output_location`, `tables` | IAM, Glue catalog, 원본/쿼리 결과 S3 권한·과금 |
| REST JSON / `rest` | `base_url`, `token_env`, `tables`, `resources`, `max_pages` | 지원되는 JSON 레코드·페이지 응답, bearer token |

REST는 임의의 OAuth handshake·GraphQL·모든 페이지 규약을 자동 인식하는 범용 연결기가 아니다. 별도 변환이 필요한 원본은 지원 형식의 API/파일로 제공한다. Kafka 등 streaming broker를 실시간 구독하는 기능은 이 목록에 포함되지 않는다.

예시 연결 객체:

```json
{
  "archive": {"kind":"gcs","bucket":"archive","prefix":"exports/","workspaces":["analytics-team"]},
  "partner-files": {"kind":"sftp","host":"sftp.example.com","port":22,"username":"reader","root":"/exports","password_env":"PRISM_SFTP_PASSWORD","known_hosts_path":"/etc/prism/known_hosts","workspaces":["analytics-team"]},
  "ice": {"kind":"iceberg","catalog_properties":{"type":"rest","uri":"https://catalog.example.com"},"credential_env":"PRISM_ICEBERG_CREDENTIAL","tables":["analytics.facts"],"workspaces":["analytics-team"]},
  "delta": {"kind":"delta","tables":["facts"],"tables_map":{"facts":"s3://lake/delta/facts"},"workspaces":["analytics-team"]},
  "bq": {"kind":"bigquery","billing_project":"billing-project","location":"US","maximum_bytes_billed":10737418240,"tables":["project.dataset.facts"],"workspaces":["analytics-team"]},
  "athena": {"kind":"athena","region":"us-east-1","workgroup":"analytics-readonly","output_location":"s3://query-results/","tables":["AwsDataCatalog.analytics.facts"],"workspaces":["analytics-team"]}
}
```

GCS/BigQuery 파일 기반 ADC는 API/worker 모두에 credentials 파일을 마운트하고 `GOOGLE_APPLICATION_CREDENTIALS`를 설정한다. chart의 현재 기본 값에 범용 파일 마운트 기능은 없으므로 overlay 또는 전용 이미지가 필요하다. 클라우드 workload identity를 사용할 수 있으면 `serviceAccount.annotations`와 클라우드 IAM binding을 구성한다. SFTP host key는 신뢰할 수 있는 경로로 받아 fingerprint를 확인한다. 접속 중 자동 수락하지 않는다.

## 관리자 custom JDBC

1. 공급자 공식 JDBC JAR, 드라이버 class, URL 형식, 라이선스와 무결성을 확인한다.
2. 승인 JAR을 서비스 내부 S3 버킷에 업로드하고 SHA-256을 기록한다.
3. values에 다음을 추가한다. chart init container가 내려받아 드라이버 디렉터리에 제공한다.

```yaml
runtime:
  jdbcDriverObjects:
    - key: approved-jdbc/vendor-driver.jar
      sha256: REPLACE_WITH_64_LOWERCASE_HEX_SHA256
```

4. `PRISM_EXTERNAL_CONNECTORS`에 아래 연결을 추가하고 URL·계정·비밀번호는 Secret으로 주입한다.

```json
{"legacy":{"kind":"jdbc","jar":"vendor-driver.jar","driver_class":"org.vendor.Driver","jdbc_url_env":"PRISM_LEGACY_URL","username_env":"PRISM_LEGACY_USER","password_env":"PRISM_LEGACY_PASSWORD","tables":["PUBLIC.FACTS"],"workspaces":["analytics-team"]}}
```

5. 재배포 후 허용 테이블의 소량 가져오기와 timeout을 확인한다. Java는 표준 앱 이미지에 포함된다. 등록 도구는 `python tools/register_jdbc_connector.py --help`를 참고한다. 일반 사용자의 JAR 업로드·실행 경로가 아니다.

## 연결 인수 검사

각 연결에서 DNS/TLS/인증 → 허용 테이블·경로 조회 → 소량 import → 타입/행 수/NULL·시간대 검증 → 큰 파일/timeout → 접근 거부 테스트 순으로 확인한다. 금융 decimal 등 정밀도가 중요한 데이터는 [타입 보장](../product/connector-guarantees.md)을 먼저 검토한다. 지원 드라이버가 설치됐다는 사실과 실제 원본 서버에서 검증됐다는 사실을 구분한다.
