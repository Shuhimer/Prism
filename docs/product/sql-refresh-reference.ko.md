# SQL 데이터셋 갱신 API와 복구

[English](sql-refresh-reference.md) · 한국어

[갱신 설정과 보관 범위](sql-refresh.ko.md) · [연결 등록과 관리](data-connections.ko.md)

## API

| 요청 | 역할 |
| --- | --- |
| `POST /api/managed-sources` | 연결·SQL·매개변수 계산 규칙·시간대·이름·제한 시간·선택적 갱신 간격 등록 (기존 table API 호환) |
| `GET /api/managed-sources` | 접근 가능한 관리형 소스 목록 |
| `GET /api/managed-sources/{id}` | 버전·갱신 이력·현재 상태 |
| `POST /api/managed-sources/{id}/refresh` | 수동 갱신 작업 제출, HTTP 202 |
| `PATCH /api/managed-sources/{id}` | `refresh_interval_seconds` 변경, `null`이면 예약 해제 |
| `POST /api/managed-sources/{id}/release-admission` | 원본 작업 종료 확인 후 고착된 실행 예약 해제 |

논리 데이터셋 ID는 관리형 소스 ID와 같다. 물리 버전은 별도의 불변 데이터셋이다. 일반 데이터셋 목록에는 관리형 논리 데이터셋을 표시한다.

## 운영과 복구

클러스터 모드에서는 기존 PostgreSQL 메타데이터, 작업 큐, 워커, dispatcher를 사용한다. 여러 dispatcher의 예약 실행은 DB에서 중복 제출을 방지한다. 워커의 유효한 실행 권한과 소스 세대가 일치할 때만 게시하며, 현재 버전 전환과 작업 완료를 같은 트랜잭션에 기록한다.

기존 환경을 업그레이드할 때는 기존 배포 절차의 DB migration Job으로 `managed-sources-v1`을 먼저 적용하고 API·워커·dispatcher를 함께 업그레이드한다. 이전 워커는 새 `managed_refresh` 작업을 처리하지 못하므로 업그레이드가 끝난 뒤 기능을 사용한다.

관리자는 UI의 **설정 → 데이터 연결**에서 현재 워크스페이스의 연결과 허용 테이블을 지정합니다. 같은 물리 DB를 여러 별칭으로 등록한다면 **원본 동시 실행 그룹**에 같은 값을 넣으세요. 비워 두면 연결 별칭별로 관리형 갱신의 중복 실행을 막습니다. 이 제한은 기존 일회성 가져오기나 외부 DB 사용자의 쿼리까지 통제하는 전역 원본 예산은 아닙니다.

수동 갱신과 예약 간격 변경은 소유자, 활성 워크스페이스 관리자, 기존 `PRISM_MANAGED_SOURCE_ADMINS` JSON 배열의 위임 계정 및 초기 관리자에게 허용한다. 모든 경우 현재 workspace의 연결·테이블 허용 목록과 활성 계정 검사를 계속 적용한다. 화면은 서버가 반환하는 `can_refresh`, `can_edit_schedule`에 따라 실행 버튼과 예약 입력을 제공한다.

고착된 실행 예약 해제 등 민감한 관리 작업은 기존 소유자·위임/초기 관리자 정책을 유지한다. 워크스페이스 관리자 역할만으로 이 권한까지 확대하지 않는다. 읽기도 해당 workspace와 연결·테이블 권한을 따른다. 데이터셋별 ACL이나 행·열 보안의 대체 기능은 아니다.

워커 연결이 끊기거나 실행 중 취소하면 원본 DB 쿼리가 종료됐는지 알 수 없다. 식별 가능한 전송 timeout·연결 단절 오류도 같은 방식으로 처리한다. 따라서 실행 예약을 즉시 해제해 다음 전체 추출을 겹쳐 실행하지 않는다. 드라이버별 모든 취소·오류 코드를 분류하는 것은 아니므로 원본 DB의 쿼리 제한과 모니터링도 필요하다. 운영자는 원본 DB와 워커에서 기존 작업 종료를 확인한 뒤, 종료 상태인 작업에 대해 다음 요청으로 예약을 해제한다.

```json
{"confirmed_source_idle": true}
```

요청 경로는 `POST /api/managed-sources/{id}/release-admission`이다. 확인 없이 해제하면 기존 SQL과 새 SQL이 동시에 실행될 수 있다. 해제 후 수동 갱신을 실행하고 갱신 이력을 확인한다. 생성·예약 변경·갱신 시작·게시·실패·복구는 감사 테이블에 기록한다.

이전 버전은 자산 보존 정책의 최근 N건으로 관리하고 참조 검사 후 정리한다. [보존·복구 정책](../operations/retention-reporting.md)을 참고한다. 대형 원본은 초기 전체 추출과 보관에 필요한 공간·시간을 먼저 측정한다. [증분 갱신 설정과 보관 한도](sql-refresh.ko.md#증분-데이터의-보관-한도)

### Agent 작업에서 사용 중인 이전 버전

관리형 SQL의 오래된 물리 버전 자동 정리는 활성 Agent 작업과 보관 기간 내 작업 원장의 `_dataset_pins`, 구조화된 데이터셋 참조를 확인합니다. 처음 화면에 없었지만 작업 도중 발견한 데이터셋 버전도 질문 대기·게시 대기·일시 정지 중 보호합니다. 이력 만료/삭제 후에는 다른 자산 참조가 없는 버전이 기존 보존 정책에 따라 정리됩니다. 사용자가 명시적으로 원본을 삭제하는 기존 정책을 막는 기능은 아니며, 삭제·권한 회수 후에는 해당 원본을 참조하는 Agent 작업의 조회/재개가 권한 검사에서 차단됩니다.

### 저장 비용과 운영 범위

이 파일럿이 줄이는 것은 **원천 SQL 조회 범위**입니다. 원천에는 `(watermark, key)` 인덱스와 고유 키 제약을 권장합니다. 변경된 결과는 기존 immutable 전체 Parquet 스냅샷으로 저장·프로파일링합니다. 기존 데이터 전체 읽기, 새 출력 쓰기, 보관 버전 용량이 발생하며 partition manifest나 스토리지 증분 쓰기를 구현한 것으로 해석하면 안 됩니다. 정합성 검사·중복 구분·병합에는 기존 제한 메모리/DuckDB spill 실행을 사용하며 전체 데이터를 pandas DataFrame에 적재하지 않습니다. 임시 디스크·시간·행/바이트 한도 초과는 실패하고 이전 버전을 유지합니다. 임의의 1억 행·넓은 테이블 SLA는 별도 실측이 필요합니다.

기존 SQL 연결자·작업 큐·Parquet 저장소와 보존 정책을 사용합니다. 증분 갱신은 SQLite·PostgreSQL·지정된 JDBC 연결의 단일 테이블에서 정수 커서를 사용합니다. 운영 대상의 인덱스, 드라이버의 인용부호 처리, 정렬과 시간 제한을 확인하세요.

## 정수 커서 등록 요청 예시

```json
{
  "connection": "approved-sqlite",
  "sql": "SELECT * FROM main.events",
  "name": "Append-only events",
  "incremental": {
    "mode": "append_only",
    "key": "event_id",
    "watermark": "sequence_id",
    "overlap": 100,
    "full_refresh_every": 24,
    "append_only_confirmed": true
  }
}
```

`POST /api/managed-sources`로 등록합니다. 수동 전체 재검증은 `POST /api/managed-sources/{id}/refresh`에 `{"full_reconcile": true}`를 전달합니다. 빈 요청은 기본 갱신 정책을 따릅니다.

`backend/tests/data/test_incremental_sources.py`는 실제 SQLite 원천으로 동률 커서·겹침·중복 제거·no-op·이전 버전 불변·기존 행 변경/삭제 거절·범위 밖 지연 도착과 주기 재검증·게시 트랜잭션 롤백·재시도·64-bit 정밀도·스키마 변경·복구 커서·HTTP 등록/수동 재검증을 검사합니다. `tools/incremental_browser.py`는 Vite의 `frontend/tests/browser/incremental.html` 테스트 화면에서 실제 React 폼과 합성 API를 사용하여 검색 선택·확인 체크·등록 payload·전체 재검증·모바일 가로 넘침을 검사합니다. 이 화면은 전체 앱 E2E나 실제 DB 브라우저 통합 시험으로 해석하지 않습니다.

PostgreSQL 재현은 보호된 환경에 `PRISM_TEST_DATABASE_URL`을 설정하고 `backend/tests/data/test_incremental_sources.py::test_actual_postgres_source_append_and_full_reconciliation`을 실행합니다. 시험은 고유한 테이블을 생성·제거하므로 반드시 독립 시험 DB를 사용하세요. 실제 PostgreSQL 시험은 1건 통과했으며 임시 컨테이너·자격증명 파일은 제거했습니다.

## 검증 범위

2026-11-02 최종 검사: 기본 백엔드 `374 passed, 38 skipped`, 실제 인프라를 켠 클러스터 검사 `45 passed, 8 skipped`. 기본 검사의 skip에는 별도 인프라가 필요한 검사가 포함되며, 클러스터 검사의 skip에는 선택적 브라우저·GPU 검사가 포함된다. 프런트엔드는 테스트 13개 파일과 production build를 통과했고, 별도 Chromium 관리형 갱신 UI 검사에서 runtime error는 0건이었다. 기존 의존성 deprecation과 프런트 번들 크기 경고는 남아 있다.

검증은 로컬의 실제 SQLite SQL 원본과 클러스터의 실제 PostgreSQL 메타데이터·S3 호환 저장소를 사용한다. 클러스터 회귀검사는 RabbitMQ, 두 API와 여러 워커·dispatcher도 실행한다. 구성별로 다음 테스트를 실행한다.

- `backend/tests/data/test_managed_sources.py`: 동일 ID 갱신, 이전 버전 보존, 스키마 실패, 분석·Pivot 버전 고정, 권한 회수, 예약, 실제 HTTP 생성·갱신·작업 조회.
- `backend/tests/cluster/test_managed_sources_cluster.py`: 원자적 게시, 캐시 버전 분리, workspace 격리, 취소·오래된 워커의 게시 차단, 예약 해제, 동시 제출과 예약 변경 경합.
- `frontend/tests/data/managedSources.test.mjs`, `frontend/tests/infrastructure/api.test.mjs`: 버전별 재조회 기준, 상태 표시, 비동기 작업 응답 계약.
- `frontend/tests/managed_refresh_browser.py`: 합성 API 응답을 사용한 Chromium UI 검사. 차트 2개·테이블·AI 위젯의 버전 변경 반영, 실패 시 이전 화면 보존, 숨겨진 탭의 polling 중단, 예약 설정, 라이트·다크·모바일 배치를 검사한다. 실제 원격 DB나 유료 모델의 E2E 검증으로 해석하지 않는다.

원격 DB의 쿼리·시간 초과·장애 복구는 해당 드라이버와 운영 데이터에 가까운 규모로 확인하세요.
