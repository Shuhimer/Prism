# R9 직전 추가 확인: 현재 기준 커밋의 원격 CI

기준 SHA: `4fc7183a8b63270c72af0ab5f2f6c49fb626a096`. 2026-11-03에 읽기 전용 조회했다. CLI의 commit SHA 필터와 GitHub connector의 run jobs/logs를 함께 확인했다. 재실행·코드 수정·운영 배포는 수행하지 않았다.

실행: [Validate starter #41588471628](https://github.com/Shuhimer/data-viz-service/actions/runs/41588471628), event=push, status=completed, conclusion=failure.

| Job | 관측 |
|---|---|
| frontend, job 125759387089 | npm test 및 build 포함 success |
| backend (polars), job 125759387091 | Install locked dependencies 실패, Test API skipped |
| backend (duckdb), job 125759387086 | job cancelled, 의존성 단계 failure, Test API skipped. 알고리즘 테스트 실패로 해석하지 않음 |
| cluster, job 125759386927 | 통합 테스트 단계 failure, 이후 Docker build/smoke/Helm 단계 skipped |

backend 로그는 `pip check`에서 프로젝트가 요구하는 requests, sqlalchemy, oracledb, pymysql, pyodbc, jpype1, clickhouse-connect, duckdb-engine, trino, snowflake-sqlalchemy, deltalake, pyiceberg, google-cloud-bigquery, google-cloud-bigquery-storage, google-cloud-storage, azure-storage-blob, paramiko 누락을 보고한다.

저장소 대조: `backend/pyproject.toml`은 해당 의존성을 선언하지만 `backend/requirements-dev.lock`에는 없다. CI backend job은 dev lock 설치 후 `pip install --no-deps -e ./backend`와 `pip check`를 실행한다. `backend/requirements-runtime.lock`에는 requests/sqlalchemy/여러 커넥터 패키지가 있으므로 runtime 이미지 자체가 동일 이유로 실패한다고 단정하지 않는다.

cluster 로그에는 일부 독립 fixture의 `ModuleNotFoundError: No module named 'requests'`, 공통 fixture의 `RuntimeError: Local cluster dependencies did not become ready`가 있다. 후자의 단일 근본 원인은 로그의 포괄적 재시도만으로 확정하지 않는다. 누락 의존성을 해결한 깨끗한 환경에서 단계별 준비 원인과 전체 통합시험을 다시 확인해야 한다.

**새 우선 후보 F00:** 개발/런타임 의존성의 일관된 생성·검증, 깨끗한 설치의 pip check, 실제 cluster readiness 진단 및 전체 CI 통과 복구. F13의 확대보다 앞서는 확인된 검증 경로 결함이다. 기존 로컬 테스트 기록을 무효라고 단정하지 않되, 기존 환경에 설치된 패키지가 clean install 누락을 가릴 수 있다. 현재 커밋의 원격 CI 성공을 주장해서는 안 된다. 앱 동작 장애나 운영 장애가 확인된 것은 아니다.
