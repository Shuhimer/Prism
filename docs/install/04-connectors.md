# 4. 데이터 연결

[설치 목차](README.md) · 상세 보장 범위: [커넥터 계약](../product/connector-guarantees.md)

원본 DB 10종을 모두 설치할 필요는 없다. **이미 운영 중인 데이터 원본에 읽기 계정을 발급하고 Prism이 접속하도록 구성**한다. 표준 앱 이미지에는 지원 드라이버가 포함되며, custom JDBC JAR·CA·SFTP host key 등 환경별 파일은 별도로 공급한다.

최소 Docker 설치에서 파일 업로드만 보인다면 [최소 설치에 DB·S3 연결 추가](01-local.md#최소-설치에-dbs3-연결-추가)를 먼저 참고하세요. 커넥터 지원과 실제 연결 등록은 별개이며, 연결 등록은 관리자 UI에서만 수행합니다.

## 관리자 UI에서 등록

1. 원하는 워크스페이스를 열고 **설정 → 데이터 연결 → 연결 추가**를 선택합니다.
2. 검색 가능한 유형 목록에서 DB·스토리지·Lakehouse/API를 선택하고 연결 이름, 허용 테이블/경로, 인증정보를 입력합니다. SQL은 한 줄에 `schema.table` 하나씩, BigQuery는 `project.dataset.table`을 입력합니다.
3. 기본 제한 시간은 60초이며 1–3,600초 범위에서 바꿀 수 있습니다. 저장 후 **연결 테스트**를 실행합니다. 테스트 범위가 결과에 표시됩니다. SQL 테스트는 로그인과 `SELECT 1`, 객체 저장소는 버킷/컨테이너 조회, Lakehouse는 첫 테이블 메타데이터 등을 확인합니다. HTTPS 파일은 기본 URL의 HEAD 응답을 확인하므로 HEAD 미지원 서버에서는 실제 가져오기와 결과가 다를 수 있습니다.
4. **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 원본 데이터를 가져와 테이블 권한과 전체 추출도 검증합니다. 관리자가 지정한 기본 제한 시간이 연결 선택 시 채워지며 사용자가 바꿀 수 있습니다.

[화면과 단계별 설명](../product/data-connections.md). UI는 21개 연결 유형(DB 10종 + JDBC + 스토리지 5종 + Lakehouse/API 5종)을 지원합니다. 파일 업로드와 서버 파일 가져오기는 별도 연결 등록이 필요 없습니다.

등록 정보는 워크스페이스별로 저장합니다. 비밀번호·DSN·토큰은 암호화하며 목록/API/작업 메시지에 반환하지 않습니다. 저장된 인증정보 칸을 비워 두면 기존 값을 유지합니다. 사용을 해제하면 새 가져오기와 온라인 갱신에 사용할 수 없습니다. 기존 스냅샷은 유지됩니다. 온라인 데이터셋 등록이 참조하는 연결은 삭제할 수 없고, 사용 해제는 가능합니다.

**최소 설치:** 로컬 데이터 볼륨의 `.connector-key`를 메타데이터와 함께 백업합니다. 키를 잃으면 기존 인증정보를 복호화할 수 없습니다. 키 파일은 권한 0600으로 생성됩니다.

**클러스터:** 마이그레이션 `data-connections-v1`을 먼저 적용하고, Fernet 키 `PRISM_CONNECTOR_ENCRYPTION_KEY`를 기존 runtime Secret에 추가해 API와 모든 worker에 동일하게 주입합니다. 키가 없으면 기존 `PRISM_AI_ENCRYPTION_KEY`를 사용하지만 별도 키를 권장합니다. 유효한 키 없이 인증정보를 저장할 수 없습니다. 키 교체는 기존 인증정보 재암호화 없이 수행하지 마세요. 로컬 `.connector-key` 방식은 클러스터에서 사용하지 않습니다.

클라우드 workload identity/ADC/IAM, 드라이버 설치, JDBC JAR, SFTP known_hosts 및 네트워크 접근은 배포 환경에서 준비합니다. UI 등록이 이러한 인프라를 설치하지는 않습니다. Delta 등 일부 SDK의 메타데이터 조회는 SDK 자체 timeout 정책을 사용하며, 설정한 초 값이 전체 작업의 엄격한 deadline을 뜻하지 않습니다.

## URI 입력 안내

DB 종류를 선택하면 URI 입력란의 placeholder가 바뀝니다. Oracle의 service_name, SQL Server의 ODBC driver, Snowflake의 warehouse/role 등 종류별 형식을 사용합니다. SQLite·DuckDB는 URI 대신 DB 파일을 업로드합니다. 저장 후 내부의 일반 테이블 목록이 자동으로 채워집니다. placeholder는 예시이며 자동 입력·저장·접속하지 않습니다. 비밀번호에 예약문자가 있으면 URI 규칙에 맞게 인코딩하세요.

기존 `PRISM_EXTERNAL_CONNECTORS` 및 연결 자격증명 환경변수는 연결 등록에 사용하지 않습니다. 과거 환경변수로만 등록한 연결은 같은 워크스페이스에서 기존 별칭과 허용 테이블을 사용해 UI로 다시 등록해야 합니다. 이미 UI에 저장된 연결은 유지됩니다. 드라이버·클라우드 실행 인증·암호화 키는 실행 환경 준비 사항입니다.

UI의 **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 연결 선택 → SQL 작성·매개변수 설정 → SQL 테스트 → 데이터셋 등록으로 진행한다. 저장소/레이크는 객체 키·리소스를 선택한다. 새 원격 SQL 데이터셋의 자동 갱신은 기본 **60분**이며 등록 화면에서 간격을 바꾸거나 비워 수동 갱신으로 설정한다. 기존 예약은 유지하며 SQLite·DuckDB 파일 연결은 파일 교체로 갱신한다. 기본 timeout은 **60초**, 사용자 설정은 **1–3,600초**다. 연결 timeout과 전체 작업 hard timeout은 다르며 드라이버별 취소 보장도 다르다. 기본 import 상한은 `PRISM_CONNECTOR_MAX_ROWS=100000000`, `PRISM_CONNECTOR_MAX_BYTES=5368709120`이다. 필요하면 실행 용량과 함께 상한을 조정한다. **컬럼 수 256 제한을 뜻하는 설정은 아니다.**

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

SQL 온라인 데이터셋은 수동/예약 **전체 스냅샷 갱신**이 기본이다. SQLite·PostgreSQL·JDBC의 단일 테이블에는 고유 정수 키·정수 워터마크·추가 전용 원천을 전제로 한 **증분 갱신 파일럿**도 지원한다. 등록 화면에서 키·워터마크와 최대 보관 행 수 또는 기간을 지정한다. Direct Query·CDC나 임의 SQL의 범용 증분 수집은 제공하지 않는다. 데이터 원본 갱신이 파생 Join/전처리 결과를 자동 재계산하는 것도 아니다. 자세한 범위는 [SQL 갱신](../product/sql-refresh.md)에 있다.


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

클러스터에서 GCS·BigQuery·Athena·Delta·Iceberg와 자격증명 없는 S3는 아래 **공용 클라우드 인증 경계** 설정도 필요합니다. IAM/ADC가 Pod에 있다는 것만으로 워크스페이스에서 사용할 수 없습니다.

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

4. 관리자 UI에서 **Custom JDBC**를 선택하고 JAR 파일명, 드라이버 클래스, JDBC URL, 사용자 이름, 비밀번호, 허용 테이블을 입력해 저장한다. URL은 공급자의 JDBC 형식을 사용한다.
5. **연결 테스트** 후 실제 테이블을 가져와 timeout·자료형·행 수를 확인한다. Java는 표준 앱 이미지에 포함된다. JAR 배포 후 연결 변경은 UI에서 수행하며 별도 등록 manifest를 사용하지 않는다.

## 연결 인수 검사

각 연결에서 DNS/TLS/인증 → 허용 테이블·경로 조회 → 소량 import → 타입/행 수/NULL·시간대 검증 → 큰 파일/timeout → 접근 거부 테스트 순으로 확인한다. 금융 decimal 등 정밀도가 중요한 데이터는 [타입 보장](../product/connector-guarantees.md)을 먼저 검토한다. 지원 드라이버가 설치됐다는 사실과 실제 원본 서버에서 검증됐다는 사실을 구분한다.


### 사용자 SQL 실행 경로

SQL parser(`sqlglot`)는 runtime lock에 포함되어 추가 서비스가 필요하지 않습니다. SQL preview/materialization은 기존 local queue 또는 cluster worker를 사용합니다. 등록부·공유 DB 파일·암호화 키는 API와 worker가 함께 접근해야 합니다. API/worker 이미지를 함께 갱신하세요.

매개변수는 DB 바인딩으로 전달하며 식별자 문자열 치환은 지원하지 않습니다. 허용 테이블 및 함수 목록을 AST로 검사합니다. DB 전용 문법 중 parser가 지원하지 않는 문법/함수는 실행 전 거부될 수 있습니다. JDBC는 공통 SELECT 문법과 PreparedStatement를 사용합니다. DB 읽기 전용 계정·원본 서버의 statement timeout도 설정하세요. 연결/읽기 timeout의 실제 적용 범위는 드라이버마다 다릅니다.

SQL 전체 결과는 bounded batch로 임시 Parquet을 만들고 스키마를 통합하여 최종 파일을 생성합니다. 첫 배치가 null이어도 다음 배치의 자료형을 유지합니다. worker 임시 디스크에는 최대 결과 크기의 약 2배와 수집·등록 여유 공간을 확보하세요. 큰 단일 문자열/행이나 DB 서버 측 집계의 자원 요구량까지 일정한 메모리를 보장하지는 않습니다.

교체 업로드는 revision 충돌을 검사하고 현재 허용된 모든 테이블이 존재해야 합니다. 신규 테이블은 자동으로 접근 허용하지 않습니다. 로컬의 이전 파일은 실행 중 독자의 안전을 위해 24시간 유예 후 다음 DB 파일 업로드 때 정리합니다. 클러스터의 이전 object는 기존 보관/수집 정책을 따릅니다. API뿐 아니라 worker와 dispatcher도 함께 업데이트해야 자동 갱신됩니다.

### 공용 클라우드 인증 경계

클러스터는 워크스페이스 관리자가 서비스 공용 IAM/ADC로 임의의 버킷이나
다른 워크스페이스 데이터를 읽지 못하도록 기본 거부합니다. 다음 연결은
배포 관리자가 `PRISM_CONNECTOR_IDENTITY_POLICY`에 정확한 대상을 등록해야 합니다.

- access key/secret을 UI에 따로 입력하지 않은 S3
- GCS, BigQuery, Athena, Delta, Iceberg. Iceberg의 catalog credential을 입력해도
  실제 데이터 파일 접근에 공용 identity가 쓰일 수 있어 정책이 필요합니다.

정책은 **워크스페이스 ID → 연결 별칭 → kind와 settings** JSON입니다.
`GET /api/admin/connections`의 해당 연결에서 `kind`와 `settings`를 확인하고
그대로 기록합니다. 비어 있는 선택 필드와 `resource_id`를 저장했다면 그것도
포함합니다. `credential_fields`, `revision`, `enabled`, 인증정보는 넣지 않습니다.
버킷·prefix·endpoint·허용 테이블 등 저장된 공개 설정 전체가 일치해야 합니다.

예를 들어 실제 저장된 공개 설정이 아래와 같다면 runtime Secret에 추가할
패치 파일 `connector-policy.patch.yaml`은 다음과 같습니다. 기존 Secret을
새로 만들거나 다른 키를 제거하는 대신 이 키만 병합합니다.

```yaml
stringData:
  PRISM_CONNECTOR_IDENTITY_POLICY: >-
    {"workspace-a":{"source":{"kind":"s3","settings":{"bucket":"tenant-a","prefix":"approved/"}}}}
```

```bash
kubectl patch secret prism-runtime -n prism --type merge --patch-file connector-policy.patch.yaml
kubectl rollout restart deployment -n prism -l app.kubernetes.io/instance=prism
```

namespace, Secret 이름(`runtime.existingSecret`), release 이름은 실제 설치값으로
바꿉니다. chart에는 `runtime.connectorIdentityPolicy` 필드가 없습니다.
공통 Secret의 환경변수를 API·worker·dispatcher가 읽으며, Secret 값만 바꾸면
ConfigMap checksum이 바뀌지 않으므로 프로세스 재시작이 필요합니다.
로컬 실행에서는 같은 JSON을 환경변수로 줄 수 있지만, `DATA_VIZ_MODE=local`은
단일 운영자의 공용 identity를 그대로 사용할 수 있습니다.

정책 누락·형식 오류·다른 workspace/alias·설정 변경은 클라우드 접근 전에
거부합니다. 기존 클러스터의 공용 identity 연결도 업그레이드 후 정책 등록이
필요합니다. UI에서 리소스나 endpoint를 바꾸면 배포 정책도 다시 맞춰야 하며,
연결 테스트와 실제 가져오기를 모두 확인합니다. 배포 관리자는 정책에 넣는
대상과 서비스 IAM 권한을 검토하고, 필요한 리소스만 허용합니다.

명시적인 S3 자격증명은 정책 없이 사용할 수 있으며 사내 HTTP S3/MinIO
endpoint도 유지됩니다. HTTPS 파일과 REST JSON은 HTTPS만 지원합니다.
사내 네트워크 접근은 DNS·방화벽·egress 정책에서 제어합니다.
`PRISM_AI_ALLOWED_HOSTS`는 AI 주소에만 적용되며 데이터 연결용 허용 목록이
아닙니다. 이 정책도 명시적 자격증명을 쓰는 연결의 네트워크 목적지를 제한하는
기능은 아닙니다.
