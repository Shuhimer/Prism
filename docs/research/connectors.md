# 데이터셋 연결 방식 조사와 구현 범위

현재 서비스는 브라우저 업로드(CSV/JSON/Parquet/Excel), 서버 파일·Parquet 디렉터리, 워크스페이스 S3 inbox, 직접 S3 multipart 업로드를 지원한다. 외부 데이터 위치에서 가져온 결과도 기존의 차트·Join·Pivot·통계·마이닝·대시보드에서 사용하려면, 같은 데이터셋 등록·프로파일·스냅샷 경로를 거쳐야 한다.

| 방식 | 일반적인 원본 | 이번 구현 상태 |
|---|---|---|
| 관계형 SQL | PostgreSQL, MySQL, SQL Server, Oracle, SQLite | **PostgreSQL 읽기 전용 테이블 스냅샷** 추가. 서버가 등록한 스키마.테이블만 선택 가능. 다른 DBMS 드라이버·유형 매핑은 후속 범위. |
| 객체 저장소 | Amazon S3, S3 호환 서비스, GCS, Azure Blob | **관리자가 등록한 S3 버킷·prefix** 추가. S3 호환 endpoint는 서버 설정에서 지정 가능. GCS/Azure 고유 API는 후속 범위. |
| 파일·레이크 | CSV, Parquet, JSON, Excel, 분할 Parquet | 기존 업로드·서버 가져오기·S3 inbox 경로 사용. |
| 데이터 웨어하우스 | BigQuery, Snowflake, Redshift, Databricks | 드라이버·과금·권한·스냅샷 일관성 설계 필요. 이번 구현에 포함되지 않음. |
| 스트림/API | Kafka, REST, Webhook | 이벤트 스키마·체크포인트·중복 제거 필요. 이번 구현에 포함되지 않음. |

확인한 근거: [PostgreSQL 테이블 표현식](https://www.postgresql.org/docs/current/queries-table-expressions.html), [Amazon S3 버전 관리](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html). 객체의 ETag/VersionId와 조회 시점의 SQL 트랜잭션은 읽기 일관성 확인에 사용한다. 이 문서가 모든 벤더의 커넥터 동작을 보장한다는 뜻은 아니다.

## 서버 설정

`PRISM_EXTERNAL_CONNECTORS`는 비밀 값이 없는 JSON 설정이다. 예:

```json
{
  "warehouse": {
    "kind": "postgres",
    "dsn_env": "PRISM_WAREHOUSE_DSN",
    "tables": ["analytics.facts", "analytics.dimensions"],
    "workspaces": ["workspace-id"]
  },
  "lake": {
    "kind": "s3",
    "bucket": "analytics-lake",
    "prefix": "curated/",
    "region": "ap-northeast-2",
    "workspaces": ["workspace-id"]
  }
}
```

PostgreSQL DSN은 별도 서버 비밀 환경변수 `PRISM_WAREHOUSE_DSN`으로 주입한다. SQL 연결에는 `SELECT`만 부여한 계정을 사용한다. API는 DSN·버킷·접두사·endpoint를 반환하지 않는다. 클러스터 모드에서는 설정된 `workspaces`에 포함된 워크스페이스만 연결을 볼 수 있고 사용할 수 있다. API pod와 작업 worker에 동일한 연결 설정과 자격증명/IAM 정책이 필요하다. S3는 pod의 AWS SDK 자격증명(예: workload identity)을 사용한다. S3 호환 저장소는 서버가 지정한 `endpoint_url`만 사용하며 사용자는 URL을 전달할 수 없다.

사용자는 데이터 모델의 **PostgreSQL** 또는 **외부 S3** 탭에서 등록된 연결을 선택한다. SQL은 허용된 테이블에서 읽기 전용 서버 커서로 최대 8,192행/10만 셀씩 가져온다. JSON/배열/사용자 정의 등 지원하지 않는 열은 명시적으로 거절한다. PostgreSQL NUMERIC은 현재 Float64로 변환되므로 정확한 금융 소수 연산이 필요한 데이터에는 이 경로를 사용하지 않아야 한다. S3는 허용된 prefix 아래 단일 CSV/JSON/Parquet/Excel 객체만 가져온다. 객체 HEAD의 크기·ETag·가능한 VersionId를 기준으로 읽으며 가져오는 중 변경되면 실패한다.

두 방식 모두 임시 파일을 정리하고 불변 Parquet 스냅샷을 기존 등록 경로로 넣는다. 연결을 다시 실행하면 새 데이터셋이 만들어진다. 자동 동기화·변경 데이터 캡처·원본 DB 쿼리 푸시다운은 제공하지 않는다. 기본 한도는 결과 1억 행, 스냅샷/객체 5GiB, SQL 문장 10분이며 `PRISM_CONNECTOR_MAX_ROWS`, `PRISM_CONNECTOR_MAX_BYTES`, `PRISM_CONNECTOR_QUERY_MS`로 조정한다. pod 임시 저장소와 작업 시간 제한도 이 값에 맞춰 배치해야 한다.

API: `GET /api/connectors`, `POST /api/connectors/postgres` (`connection`, `table`, `name`), `POST /api/connectors/s3` (`connection`, `key`, `name`). 두 POST는 백그라운드 작업을 반환한다. 클러스터에서는 기존 배치 큐·워크스페이스 인증·작업 상태를 사용한다.
