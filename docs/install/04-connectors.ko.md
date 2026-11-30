# 분석용 데이터 원본 연결

[English](04-connectors.md) · 한국어

[설치 목차](README.ko.md) · [지원 연결과 사용법](../product/data-connections.ko.md)

API와 워커에서 접근할 수 있는 데이터 원본을 준비한 뒤 워크스페이스의 관리자가 연결 정보를 등록합니다.

## 관리자 UI에서 등록

1. 원하는 워크스페이스를 열고 **설정 → 데이터 연결 → 연결 추가**를 선택합니다.
2. 검색 가능한 유형 목록에서 DB·스토리지·Lakehouse/API를 선택하고 연결 이름, 허용 테이블/경로, 인증정보를 입력합니다. SQL은 한 줄에 `schema.table` 하나씩, BigQuery는 `project.dataset.table`을 입력합니다.
3. 기본 제한 시간은 60초이며 1–3,600초 범위에서 바꿀 수 있습니다. 저장 후 **연결 테스트**를 실행합니다. 테스트 범위가 결과에 표시됩니다. SQL 테스트는 로그인과 `SELECT 1`, 객체 저장소는 버킷/컨테이너 조회, Lakehouse는 첫 테이블 메타데이터 등을 확인합니다. HTTPS 파일은 기본 URL의 HEAD 응답을 확인하므로 HEAD 미지원 서버에서는 실제 가져오기와 결과가 다를 수 있습니다.
4. **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 원본 데이터를 가져와 테이블 권한과 전체 추출도 검증합니다. 관리자가 지정한 기본 제한 시간이 연결 선택 시 채워지며 사용자가 바꿀 수 있습니다.

[화면과 단계별 설명](../product/data-connections.ko.md). UI는 21개 연결 유형(DB 10종 + JDBC + 스토리지 5종 + Lakehouse/API 5종)을 지원합니다. 파일 업로드와 서버 파일 가져오기는 별도 연결 등록이 필요 없습니다.

등록 정보는 워크스페이스별로 저장합니다. 비밀번호·DSN·토큰은 암호화하며 목록/API/작업 메시지에 반환하지 않습니다. 저장된 인증정보 칸을 비워 두면 기존 값을 유지합니다. 사용을 해제하면 새 가져오기와 온라인 갱신에 사용할 수 없습니다. 기존 스냅샷은 유지됩니다. 온라인 데이터셋 등록이 참조하는 연결은 삭제할 수 없고, 사용 해제는 가능합니다.

**최소 설치:** 로컬 데이터 볼륨의 `.connector-key`를 메타데이터와 함께 백업합니다. 키를 잃으면 기존 인증정보를 복호화할 수 없습니다. 키 파일은 권한 0600으로 생성됩니다.

**클러스터:** 마이그레이션 `data-connections-v1`을 먼저 적용하고, Fernet 키 `PRISM_CONNECTOR_ENCRYPTION_KEY`를 기존 runtime Secret에 추가해 API와 모든 worker에 동일하게 주입합니다. 키가 없으면 기존 `PRISM_AI_ENCRYPTION_KEY`를 사용하지만 별도 키를 권장합니다. 유효한 키 없이 인증정보를 저장할 수 없습니다. 키 교체는 기존 인증정보 재암호화 없이 수행하지 마세요. 로컬 `.connector-key` 방식은 클러스터에서 사용하지 않습니다.

클라우드 workload identity/ADC/IAM, 드라이버 설치, JDBC JAR, SFTP known_hosts 및 네트워크 접근은 배포 환경에서 준비합니다. UI 등록이 이러한 인프라를 설치하지는 않습니다. Delta 등 일부 SDK의 메타데이터 조회는 SDK 자체 timeout 정책을 사용하며, 설정한 초 값이 전체 작업의 엄격한 deadline을 뜻하지 않습니다.

## URI 입력 안내

DB 종류를 선택하면 URI 입력란의 placeholder가 바뀝니다. Oracle의 service_name, SQL Server의 ODBC driver, Snowflake의 warehouse/role 등 종류별 형식을 사용합니다. SQLite·DuckDB는 URI 대신 DB 파일을 업로드합니다. 저장 후 내부의 일반 테이블 목록이 자동으로 채워집니다. placeholder는 예시이며 자동 입력·저장·접속하지 않습니다. 비밀번호에 예약문자가 있으면 URI 규칙에 맞게 인코딩하세요.

기존 `PRISM_EXTERNAL_CONNECTORS` 및 연결 자격증명 환경변수는 연결 등록에 사용하지 않습니다. 과거 환경변수로만 등록한 연결은 같은 워크스페이스에서 기존 별칭과 허용 테이블을 사용해 UI로 다시 등록해야 합니다. 이미 UI에 저장된 연결은 유지됩니다. 드라이버·클라우드 실행 인증·암호화 키는 실행 환경 준비 사항입니다.

UI의 **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 연결 선택 → SQL 작성·매개변수 설정 → SQL 테스트 → 데이터셋 등록으로 진행한다. 저장소/레이크는 객체 키·리소스를 선택한다. 새 원격 SQL 데이터셋의 자동 갱신은 기본 **60분**이며 등록 화면에서 간격을 바꾸거나 비워 수동 갱신으로 설정한다. 기존 예약은 유지하며 SQLite·DuckDB 파일 연결은 파일 교체로 갱신한다. 기본 timeout은 **60초**, 사용자 설정은 **1–3,600초**다. 연결 timeout과 전체 작업 hard timeout은 다르며 드라이버별 취소 보장도 다르다. 기본 import 상한은 `PRISM_CONNECTOR_MAX_ROWS=100000000`, `PRISM_CONNECTOR_MAX_BYTES=5368709120`이다. 필요하면 실행 용량과 함께 상한을 조정한다. **컬럼 수 256 제한을 뜻하는 설정은 아니다.**

## 원본별 준비물

| 원본 | 확인할 항목 |
| --- | --- |
| 원격 DB | 드라이버별 URI·TLS·접근 권한, 읽기 전용 계정과 허용 테이블. [10개 DB의 URI와 준비물](reference/connector-sources.ko.md#db-10종) |
| SQLite·DuckDB | DB 파일을 업로드한 후 사용할 테이블을 확인합니다. 같은 연결에 새 파일을 올려 갱신합니다. [파일형 DB 연결](reference/connector-sources.ko.md#sqliteduckdb-파일-업로드) |
| S3 등 객체 스토리지·Lakehouse·API | 저장소의 경로, 카탈로그 또는 API 리소스, 사용할 인증 방식. [원본별 등록 필드](reference/connector-sources.ko.md#파일객체lakehouseapi-연결) |
| JDBC·공용 클라우드 자격증명 | 별도 드라이버를 배포하고 워크스페이스에서 사용할 수 있는 identity 범위를 지정합니다. [드라이버·인증 정책](reference/connector-drivers.ko.md) |

## 연결 인수 검사

각 연결에서 DNS/TLS/인증 → 허용 테이블·경로 조회 → 소량 import → 타입/행 수/NULL·시간대 검증 → 큰 파일/timeout → 접근 거부 테스트 순으로 확인한다. 금융 decimal 등 정밀도가 중요한 데이터는 [타입 보장](../product/connector-guarantees.ko.md)을 먼저 검토한다. 지원 드라이버가 설치됐다는 사실과 실제 원본 서버에서 검증됐다는 사실을 구분한다.

### 사용자 SQL 실행 경로

SQL parser(`sqlglot`)는 runtime lock에 포함되어 추가 서비스가 필요하지 않습니다. SQL preview/materialization은 기존 local queue 또는 cluster worker를 사용합니다. 등록부·공유 DB 파일·암호화 키는 API와 worker가 함께 접근해야 합니다. API/worker 이미지를 함께 갱신하세요.

매개변수는 DB 바인딩으로 전달하며 식별자 문자열 치환은 지원하지 않습니다. 허용 테이블 및 함수 목록을 AST로 검사합니다. DB 전용 문법 중 parser가 지원하지 않는 문법/함수는 실행 전 거부될 수 있습니다. JDBC는 공통 SELECT 문법과 PreparedStatement를 사용합니다. DB 읽기 전용 계정·원본 서버의 statement timeout도 설정하세요. 연결/읽기 timeout의 실제 적용 범위는 드라이버마다 다릅니다.

SQL 전체 결과는 bounded batch로 임시 Parquet을 만들고 스키마를 통합하여 최종 파일을 생성합니다. 첫 배치가 null이어도 다음 배치의 자료형을 유지합니다. worker 임시 디스크에는 최대 결과 크기의 약 2배와 수집·등록 여유 공간을 확보하세요. 큰 단일 문자열/행이나 DB 서버 측 집계의 자원 요구량까지 일정한 메모리를 보장하지는 않습니다.

교체 업로드는 revision 충돌을 검사하고 현재 허용된 모든 테이블이 존재해야 합니다. 신규 테이블은 자동으로 접근 허용하지 않습니다. 로컬의 이전 파일은 실행 중 독자의 안전을 위해 24시간 유예 후 다음 DB 파일 업로드 때 정리합니다. 클러스터의 이전 object는 기존 보관/수집 정책을 따릅니다. API뿐 아니라 worker와 dispatcher도 함께 업데이트해야 자동 갱신됩니다.
