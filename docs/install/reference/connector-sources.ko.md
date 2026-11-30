# 데이터 원본별 URI와 준비물

[English](connector-sources.md) · 한국어

[설치 목차](../README.ko.md) · [데이터 연결 설치](../04-connectors.ko.md)

사용할 원본의 항목에서 연결 주소 형식, 접근 범위와 드라이버·인증 준비물을 확인하세요.

## DB 10종

원격 DB는 UI에 URI와 허용 테이블을 입력한다. SQLite·DuckDB는 파일 업로드 후 허용 테이블을 SQL에서 조회한다. 아래 URI는 placeholder 예시이며 비밀번호 URL 인코딩·TLS 파라미터는 해당 드라이버와 서버 설정에 맞춘다.

| DB / kind | DSN 예시 | 추가 준비 |
| --- | --- | --- |
| PostgreSQL / `postgres` | `postgresql://user:password@host:5432/db?sslmode=require` | 읽기 전용 계정·schema/table 권한 |
| MySQL / `mysql` | `mysql+pymysql://user:password@host:3306/db` | CA 기반 TLS 및 charset 확인 |
| MariaDB / `mariadb` | `mysql+pymysql://user:password@host:3306/db` | 호환 드라이버 사용 |
| Oracle / `oracle` | `oracle+oracledb://user:password@host:1521/?service_name=ORCLPDB1` | 기본 thin mode; wallet/특수 인증은 별도 이미지·마운트 검증 |
| SQL Server / `sqlserver` | `mssql+pyodbc://user:password@host:1433/db?driver=FreeTDS` | 이미지의 FreeTDS 사용; TDS/TLS/CA 설정 검증 |
| SQLite / `sqlite` | 파일 업로드: `.db`, `.sqlite`, `.sqlite3` | 서비스 저장소에 복사한 완전한 DB 스냅샷 |
| DuckDB / `duckdb` | 파일 업로드: `.duckdb`, `.db` | 서비스 저장소의 DB 스냅샷; 외부 파일 접근·확장 자동 설치 차단 |
| ClickHouse / `clickhouse` | `clickhousedb://user:password@host:8123/db` | HTTP(S) SQL endpoint; TLS endpoint 옵션 적용 |
| Trino / `trino` | `trino://user@host:8080/catalog/schema` | 실제 인증/TLS 방식의 드라이버 옵션 적용 |
| Snowflake / `snowflake` | `snowflake://user:password@account/db/schema?warehouse=WH&role=ROLE` | warehouse 사용 권한·과금·인증 방식 확인 |

비밀번호 없는 DSN 예시는 무인증 운영을 권장하는 뜻이 아니다. 예를 들어 Trino의 enterprise 인증 방식은 해당 SQLAlchemy dialect 설정까지 검증해야 한다. 원본 DB 접근은 관리자가 허용한 테이블 범위로 제한한다. 앱의 허용 목록과 별도로 원본 DB 계정을 읽기 전용으로 만든다. 운영 DB에 사용자 자유 SQL을 그대로 실행하는 설치 구조가 아니다.

SQL 온라인 데이터셋은 수동/예약 **전체 스냅샷 갱신**이 기본이다. SQLite·PostgreSQL·JDBC의 단일 테이블에는 고유 정수 키·정수 워터마크·추가 전용 원천을 전제로 한 **증분 갱신 파일럿**도 지원한다. 등록 화면에서 키·워터마크와 최대 보관 행 수 또는 기간을 지정한다. Direct Query·CDC나 임의 SQL의 범용 증분 수집은 제공하지 않는다. 데이터 원본 갱신이 파생 Join/전처리 결과를 자동 재계산하는 것도 아니다. 자세한 범위는 [SQL 갱신](../../product/sql-refresh.ko.md)에 있다.


### SQLite·DuckDB 파일 업로드

관리자 연결 유형에서 SQLite 또는 DuckDB를 선택하고 파일을 선택한 뒤 **저장**합니다. 로컬 PC/서버 파일 경로를 URI로 입력하지 않습니다. 저장 후 일반 테이블 목록이 채워지고, 데이터 관리에서 해당 연결을 선택하고 SQL을 작성·테스트하여 등록합니다. 뷰·SQLite 가상 테이블은 지원하지 않습니다. 일반 테이블 1~500개인 스냅샷을 지원하며 기본 파일 크기 한도는 기존 `DATA_VIZ_MAX_UPLOAD_BYTES`(5 GiB)를 따릅니다.

SQLite는 WAL 내용을 checkpoint한 일관된 백업 파일을 올려야 합니다. `.db-wal`·`.db-shm` 파일을 별도로 읽지 않습니다. DuckDB는 실행 중인 DB를 임의로 복사하지 말고 연결을 정상 종료하거나 일관된 백업을 만들어 업로드하세요. 암호화된 DB나 현재 드라이버와 호환되지 않는 파일은 거부합니다.

로컬 설치는 데이터 볼륨의 `connection-files/`에, 클러스터는 공용 S3의 워크스페이스 `connections/` 객체에 저장합니다. 다른 Pod의 워커가 기존 무결성 검사·캐시 pin을 통해 읽으므로 업로드한 API Pod의 파일 경로에 의존하지 않습니다. 연결이 존재하는 객체는 기존 보존 도구가 보호합니다. 연결 삭제 후 로컬 원본 파일은 제거하고, S3 객체는 기존 유예 기간을 적용한 객체 정리 작업이 제거합니다. 이미 가져온 Parquet 데이터셋은 유지합니다.

같은 연결을 선택해 새 파일을 업로드하고 저장하면 연결의 파일 버전이 교체됩니다. 갱신 가능한 SQL 데이터셋은 기존 dispatcher/local scheduler가 변경을 감지하여 순차 갱신합니다. 실행 중 업로드한 변경도 현재 작업 이후 반영합니다. 주기적 예약 간격을 별도로 지정할 필요는 없습니다. 기존 URI 방식 SQLite·DuckDB 연결은 해당 연결에서 파일을 업로드해 전환할 수 있습니다.

## 파일·객체·Lakehouse·API 연결

연결은 등록한 워크스페이스에 자동으로 속한다. 파일 연결은 지원되는 CSV·Parquet·JSON·Excel 파일을 읽으며, 원본별 지원 확장자·파일 크기를 UI와 커넥터 계약에서 확인한다. 디렉터리 전체나 파티션 dataset을 단일 파일처럼 지정하지 않는다.

| 방식 / kind | 연결 설정의 주요 필드 | 인프라·인증 준비 |
| --- | --- | --- |
| 파일 업로드 | 별도 연결 등록 없음 | 브라우저 → API 또는 선택 S3 직접 업로드 |
| 서버 파일 가져오기 | 로컬 `DATA_VIZ_IMPORT_ROOT` | 허용 루트 아래 읽기 파일; cluster에서는 지정 S3 inbox 절차 사용 |
| S3 / `s3` | `bucket`, `prefix`, 선택 `region`, `endpoint_url` | UI의 access key/secret/session token 또는 배포 정책으로 허용한 IAM identity |
| GCS / `gcs` | `bucket`, `prefix` | Google ADC 또는 workload identity, Storage 읽기 권한 |
| Azure Blob / `azure` | `container`, `prefix`, `connection_string` | UI에 입력한 암호화 연결 문자열 |
| HTTPS 파일 / `https` | `base_url`, `prefix` | HTTPS 직접 파일 주소; redirect 미지원 |
| SFTP / `sftp` | `host`, `port`, `username`, `root`, `prefix`, `password`, `known_hosts_path` | UI 비밀번호·검증된 host key 파일, 포트 22 |
| Iceberg / `iceberg` | `catalog_properties`, `credential`, `tables` | REST 등 지원 catalog + 실제 데이터 저장소 읽기 권한 |
| Delta Lake / `delta` | `tables`, `tables_map` | 테이블 경로의 transaction log와 파일 읽기 권한 |
| BigQuery / `bigquery` | `billing_project`, `location`, `maximum_bytes_billed`, `tables` | ADC, query job 생성 권한·읽기 권한·과금 프로젝트 |
| Athena / `athena` | `region`, `workgroup`, `output_location`, `tables` | IAM, Glue catalog, 원본/쿼리 결과 S3 권한·과금 |
| REST JSON / `rest` | `base_url`, `token`, `tables`, `resources`, `max_pages` | 지원되는 JSON 레코드·페이지 응답, bearer token |

REST는 임의의 OAuth handshake·GraphQL·모든 페이지 규약을 자동 인식하는 범용 연결기가 아니다. 별도 변환이 필요한 원본은 지원 형식의 API/파일로 제공한다. Kafka 등 streaming broker를 실시간 구독하는 기능은 이 목록에 포함되지 않는다.

UI의 필드별 예시를 사용하세요. Iceberg는 카탈로그 속성 JSON과 별도 인증정보, Delta는 테이블 이름별 경로 JSON, REST는 기본 URL과 리소스 경로 JSON을 입력합니다. 이 JSON은 해당 UI 필드 값이며 배포 환경변수가 아닙니다.

클러스터에서 GCS·BigQuery·Athena·Delta·Iceberg와 자격증명 없는 S3는 [공용 클라우드 인증 정책](connector-drivers.ko.md#공용-클라우드-인증-경계) 설정도 필요합니다. IAM/ADC가 Pod에 있다는 것만으로 워크스페이스에서 사용할 수 없습니다.

GCS/BigQuery 파일 기반 ADC는 API/worker 모두에 credentials 파일을 마운트하고 `GOOGLE_APPLICATION_CREDENTIALS`를 설정한다. chart의 현재 기본 값에 범용 파일 마운트 기능은 없으므로 overlay 또는 전용 이미지가 필요하다. 클라우드 workload identity를 사용할 수 있으면 `serviceAccount.annotations`와 클라우드 IAM binding을 구성한다. SFTP host key는 신뢰할 수 있는 경로로 받아 fingerprint를 확인한다. 접속 중 자동 수락하지 않는다.
