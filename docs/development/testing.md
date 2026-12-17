# 모듈 테스트와 통합 검사

먼저 변경한 기능의 테스트를 실행하고, 병합 전에는 전체 회귀 검사를 실행합니다. 테스트를 포함한 Git 체크아웃에서 프로젝트 루트를 기준으로 작업하세요. [개발 가이드](README.md)

## 테스트 구조

| 모듈 | backend/tests | frontend/tests |
| --- | --- | --- |
| 계정·이력·보존·언어 | `accounts/` | `ui/`의 테마·언어 계약 |
| 통계·ML·회귀 | `analytics/` | 차트 표현은 `charts/` |
| AI·모델·전처리 제안 | `ai/` | `ai/` |
| 데이터·연결·전처리·쿼리 | `data/` | `data/` |
| 대시보드·표·연동·보고서 | `dashboard/` | `dashboard/`, `tables/` |
| 연결 수명·취소·제한·운영 도구 | `infrastructure/` | `infrastructure/` |
| 기능 간 통합 계약 | `contracts/` | 필요 기능의 통합 테스트 |
| 실제 DB·큐·S3·여러 Pod 계약 | `cluster/` | 브라우저 도구를 cluster/acceptance가 호출 |

기존 테스트를 이동해 모듈별 독립 실행이 가능하도록 했다. cluster는 공통 인프라 fixture와 브라우저 helper의 경계를 유지한다. 교차 기능 fixture는 `tests/support/`로 분리해 명시적 상대 import로 사용한다. 다른 기능의 테스트 모듈을 import하거나 전체 수집 순서에 의존하지 않는다. cluster의 공통 helper와 managed-source fixture도 `tests/support/`에 둔다. pytest는 importlib 모드로 수집하며 테스트 파일 import에 의존하지 않는다. 공유 권한 시나리오는 `tests/support/sharing_scenarios.py`, 작업 대기는 `tests/support/cluster_jobs.py`를 재사용한다. GC의 시간 예산·트랜잭션 검사는 누적된 다른 테스트 카탈로그의 영향을 받지 않도록 `gc_database` fixture가 만든 전용 PostgreSQL DB에서 실행하고 종료 시 해당 DB만 제거한다. 이 테스트용 DB 생성 권한은 운영 앱 계정에 요구하는 권한이 아니다.

```bash
make setup
make test-modules
make test-backend MODULE=accounts
make test-backend MODULE=data
make test-backend MODULE=ai TEST_ARGS='-q -k metadata'
make test-frontend MODULE=tables
make test-frontend MODULE=ai
make check
```

`make check`는 문서 링크·의존성 lock·언어 계약 검사·백엔드 전체 검사·프런트 단위 검사·타입 검사·빌드를 포함한다. `make browser-check`는 빌드 후 격리된 API로 현재 서비스·차트·분석 화면을 검사한다. 별도 실행:

```bash
.venv/bin/python tools/test_modules.py backend --list
.venv/bin/python tools/test_modules.py frontend --list
.venv/bin/python tools/test_modules.py backend analytics -q
.venv/bin/python tools/test_modules.py frontend infrastructure
```

없는 모듈은 오류로 종료하며 빈 테스트 실행을 성공으로 간주하지 않는다. Node 테스트 파일은 중첩 모듈 경로에서 수집한다. `npm test`로 전체를, `npm run test:tables`처럼 기능별로도 실행한다. 새 기능 폴더는 공통 실행기가 자동 발견하며 npm 별칭은 필요 시 추가한다.

## 실제 로컬 외부 서비스 검사

`backend/tests/local_services`는 실제 DB, HTTPS/REST, SSH/SFTP, STARTTLS SMTP, OIDC 제공자와 스토리지 에뮬레이터를 실행하는 선택 검사입니다. `PRISM_RUN_LOCAL_SERVICES=1`로 켜며 기본 단위 테스트 실행에서는 외부 컨테이너를 만들지 않습니다. Docker는 로컬 소켓만 사용하고 테스트마다 임의 이름·임시 암호·루프백 포트를 사용합니다. 메일 검사는 실제 5분 예약 경과를 기다립니다.

실행 명령, 의존성, 서비스별 성공 범위와 디스크·이미지 접근·Kubernetes 제약은 [로컬 서비스 통합 검증](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/local-integrations.md)에 기록합니다. 공용 PostgreSQL schema fixture는 `tests/support/cluster_database.py`, 프로토콜 서버는 `tests/support/local_protocols.py`에서 공유합니다.

## 전체 회귀와 실제 인프라 검사

```bash
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make test-backend
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 make test-backend MODULE=cluster TEST_ARGS='-v'
make cluster-down
```

기본 실행에서는 Docker·실제 서버가 필요한 검사가 skip될 수 있다. skip은 통과와 구분해 기록한다. `cluster-down`은 시험 데이터 볼륨까지 삭제하므로 운영 인프라에 사용하지 않는다. fixture HTTP 서버와 FastAPI TestClient는 실행 환경의 로컬 소켓 사용이 가능해야 한다. CI는 두 엔진, frontend, 실제 cluster와 브라우저를 별도 작업으로 실행한다.

## 모듈 경계 회귀 항목

- SQLite 정상 commit·예외 rollback·연결 종료·실패 DDL rollback·동시 초기화·DB 재생성.
- 스크롤 debounce 이전 취소, 이미 실행 중인 응답의 늦은 성공/실패 억제, 재시도.
- 기존 필터/정렬·공유 테이블의 서버 권한 및 선택 열 계약.
- 모듈 이동 후 전체 수집, 각 모듈 단독 실행, 두 엔진 회귀, UI 타입·빌드.

단일 작업을 여러 Pod로 분산하거나 테이블의 결정적 정렬을 생략하는 변경은 하지 않았다. 전처리 다중 출력 중간 결과 공유, 대형 UI 번들 분할, API/업무/저장소의 추가 분리는 별도 의미·실측 검증이 필요한 개선 항목이다.

## 출력 격리 및 대용량 조회 회귀

- `backend/tests/data/test_python_output_boundary.py`: 제한 바이트 전송, 특수 파일 차단, Kubernetes Job의 쓰기 마운트 분리.
- `backend/tests/data/test_preparation.py`: `PRISM_RUN_PYTHON_CONTAINER_TESTS=1`로 실행 이미지 기반 실제 Docker 검증(실행 변수는 해당 fixture 참조).
- `backend/tests/dashboard/test_point_sample_cache.py`: 필터·버전 격리, 권한 재검증, 프로세스 간 표본 재사용, 디스크 예산.
- `backend/tests/cluster/test_cache_scheduling.py`: 실제 PostgreSQL에서 캐시 접수 독립성·miss 잠금 해제·전체 할당량.
- `tools/charts_acceptance.py --port 18117 --output /tmp/prism-chart-review`: 기존 기본34종을 대상으로 다른 개발 서버와 충돌하지 않는 포트로 차트와 시간축·필터 연동을 검증한다. 포트를 생략하면 사용 가능한 임시 포트를 할당한다.

Docker `vfs`는 이미지 레이어를 컨테이너마다 복사합니다. 캐시된 앱 이미지를 사용하는 `local_services/test_runtime.py`는 로컬 이미지와 여유 8GiB(vfs), 2GiB(그 외)를 먼저 검사합니다. 이미지가 없으면 `prism:local`을 빌드하거나 `PRISM_QA_RUNTIME_IMAGE`로 **이미 존재하는** 앱 이미지를 지정합니다. 조건 부족으로 제외된 테스트를 런타임 합격으로 기록하지 마세요. 이 검사는 현재 소스를 읽기 전용으로 마운트하므로 새 이미지 빌드 검증과도 다릅니다. 공급자 DB 전체를 한꺼번에 pull하지 말고 검증할 종류를 `-k`로 한정하고 디스크를 확인하세요.
