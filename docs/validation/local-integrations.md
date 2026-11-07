# 로컬 서비스 통합 검증

기준: 2026-11-07, `7cfb5a0` 이후 자료형 추정 개선을 포함한 작업 트리. 운영 자원에는 접속하지 않았습니다. 모든 메일은 루프백 SMTP 수신함으로 전송했습니다.

사용자 요청에 따라 DB 종류별 추가 전수 실행은 중단하고 **H2를 사용한 실제 JDBC 공통 연결 경로**를 대표 검증으로 삼았습니다. 아래 DB별 결과는 범위 변경 전에 이미 완료된 검사 기록입니다. JDBC 드라이버·DB 방언 고유 동작까지 동일하다고 보증하는 범위는 아닙니다.

## 실제로 실행한 범위

| 대상 | 검증 범위 | 결과 |
| --- | --- | --- |
| PostgreSQL 17 | 관리자 UI 등록, SQL 바인딩, 가져오기·갱신, 읽기 권한, statement timeout | [앞선 실제 연결 기록](postgres-connector.md) |
| MySQL 8.4 · MariaDB 11.4 | 실제 서버 → 관리자 연결 등록·probe → SQL 미리보기·Parquet 가져오기 → 기술통계. 날짜·결측 후 등장하는 숫자·매개변수·DML 차단 | 2개 통과 |
| ClickHouse 25.3.14.14 (Alpine) | 실제 서버, 관리자 등록·probe, SQL 미리보기·가져오기·기술통계·매개변수·DML 차단 | 1개 통과 |
| SQL Server 2022 Developer | 실제 서버 + FreeTDS, 위 SQL 흐름 | 1개 통과 |
| SQLite · DuckDB | 실제 DB 파일 업로드·원본 파일 삭제 후 조회, 파일 교체·버전/갱신 | 파일·자료형 회귀 42개 통과 |
| H2 JDBC 2.3.232 | 실제 JVM·JDBC 드라이버 → 2행 Parquet | 통과 |
| HTTPS 파일 · REST JSON | 실제 로컬 TLS 서버, CA 검증, HEAD, 파일 다운로드, bearer 인증, 두 페이지 병합·허용 리소스 제한 | 통과 |
| SFTP | 실제 SSH/SFTP 서버, 암호 인증·고정 호스트 키, 파일 가져오기 | 통과 |
| GCS | fake-gcs-server 1.52.1 + 실제 Google SDK, 목록·메타데이터·generation 조건 다운로드 | 통과. 클라우드 IAM 검증은 아님 |
| Azure Blob | Azurite 3.35.0 + 실제 Azure SDK, 서명 인증·컨테이너 probe·ETag 조건 다운로드 | 통과. Azure RBAC 검증은 아님 |
| Delta Lake · Iceberg | 실제 Delta 파일, Iceberg SQL catalog·Parquet snapshot | 관련 회귀 검사에 포함, 통과 |
| SMTP 예약 보고서 | 실제 STARTTLS·CA 검증, 실제 Chromium 차트/표 캡처와 PNG MIME 첨부, 중복 발송 방지, 실제 5분 경과 후 다음 예약 발송 | 통과 (305초) |
| Keycloak 26.2 | 실제 realm·사용자·client 생성, 토큰 발급·discovery·공개키/JWKS로 서비스 인증 함수 검증, 잘못된 audience 거부 | 통과. 브라우저 SSO 전체 로그인 검사는 아님 |
| AI compatible HTTP/SSE | 실제 루프백 제공자와 HTTP/TLS·도구 호출·스트림 유휴 시간·작업 복구 | 34개 통과. 응답은 결정적 fixture이며 실제 모델의 분석 품질 검사는 아님 |
| 분산 실행 | 실제 PostgreSQL·RabbitMQ·SeaweedFS S3, API 2개·Celery worker 2개·dispatcher 2개, 장애·권한·작업 소유권 | 선택 브라우저·백업 검사까지 켠 최종 92개 모두 통과. 별도 프로세스이며 Kubernetes Pod 검사는 아님 |

## 전체 회귀 검사

- 백엔드 기본 검사: 1,829개 통과, 1개 실패, 13개 선택 검사 skip. 실패는 테스트 모듈 사이의 fixture import로, `tests/support/cluster_database.py`로 추출 후 아키텍처 3개를 다시 통과했습니다.
- skip 13개는 별도로 활성화했습니다. 실제 Python 컨테이너 6개(관련 전체 100개 통과), 실제 PostgreSQL 증분 갱신 및 보고서 브라우저 캡처 4개, Helm 렌더 3개가 통과했습니다. 기본 검사 결과를 skip 없는 단일 실행으로 표기하지 않습니다.
- 실제 클러스터: `PRISM_RUN_CLUSTER_TESTS=1 PRISM_BROWSER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1`로 최종 92개 통과, skip 없음.
- 프런트엔드: 41개 통과, TypeScript·프로덕션 빌드 통과. Helm strict lint: chart 실패 0개. 문서 링크 검사: 95문서, 누락 0개.

30,000행·300컬럼 Agent 브라우저 검사도 통과했습니다. 실제 SSE 도구 호출 → 질문 → 새로고침 후 복원 → 추천 답변·직접 답변 → 실제 분석 → 차트 2개와 분석 결과를 포함한 대시보드 저장을 검사합니다. 제공자는 결정적 fixture입니다.

## 발견하여 수정한 부분

1,000컬럼 × 200행 CSV의 자동 자료형 추정이 120초 작업 제한을 초과했습니다. 모든 문자열 컬럼에 날짜 파서를 적용하던 계획을, 전체 유효 값의 형태 검사 후 필요한 파서만 실행하도록 변경했습니다. 집계 계획도 8컬럼 단위로 제한했습니다. 앞부분 표본만으로 타입을 결정하지 않습니다.

동일 로컬 단독 가져오기·프로파일 생성은 수정 후 약 19.2초였고, 수정 후 실제 클러스터 업로드와 Chromium 가상 테이블 검사도 통과했습니다. 이는 이 fixture의 측정값이며 대형 데이터 전체에 대한 SLA가 아닙니다. 1억 행 사례는 브라우저 스크롤 좌표를 검증하는 합성 응답으로 별도 표시했습니다.

브라우저 검사에서 제거된 샘플 시작 버튼·접힌 유형 선택·항상 표시되던 캡션·native select를 찾는 오래된 테스트도 현행 UI로 갱신했습니다. 홈/작업 화면 경로, 계층 메뉴, 검색형 컬럼 선택, 위젯 항목 선택과 자동 저장 응답을 사용합니다.

실제 1,000컬럼 × 200행 데이터의 마지막 행·마지막 컬럼 조회 화면입니다. DOM에는 보이는 범위만 존재하는지 별도로 검사합니다.

![1,000컬럼 실제 데이터의 가상 테이블 끝 지점](../images/local-integrations/wide-grid.png)

## 실행하지 못했거나 범위가 제한된 부분

- Oracle Free 23 faststart: 이미지 내려받기 중 Docker vfs 저장소가 디스크 한도를 초과했습니다. 실제 Oracle SQL 통과로 간주하지 않습니다.
- Trino 475: Docker 이미지 추출 중 디스크 한도에 걸려 실제 SQL 실행을 완료하지 못했습니다.
- 컨테이너 배포: 기존 `prism:improvements` 의존성 캐시에 현재 소스를 얹은 진단에서는 `sqlglot` 누락으로 부팅이 실패했습니다. 현재 `requirements-runtime.lock`에는 포함되어 있습니다. 이 오래된 이미지의 성공을 현재 릴리스 이미지의 근거로 삼지 않으며, 현재 Dockerfile의 새 이미지 빌드·실행 검증은 완료하지 못했습니다. `test_runtime.py`는 현재 빌드한 `prism:local` 또는 `PRISM_QA_RUNTIME_IMAGE`로 별도 실행합니다.
- MinIO: Docker Hub와 Quay 이미지 모두 저장소 접근 거부로 실행하지 못했습니다. SeaweedFS의 실제 S3 호환 경로와 백업/복원 성공이 MinIO 또는 AWS IAM 성공을 뜻하지는 않습니다.
- Kubernetes: k3d 5.8.3 / k3s 1.31.5로 실제 생성을 시도했습니다. 기본 overlayfs는 중첩 mount 오류로 node가 등록되지 않았고, native snapshotter 재시도도 준비 상태 제한 시간에 실패했습니다. 최초 API 서버의 응답만으로 Pod 실행을 통과 처리하지 않았습니다. 운영 CNI, NetworkPolicy, PVC, HPA/KEDA, Pod 증설과 롤링 배포는 대상 클러스터에서 검증해야 합니다.
- Snowflake · BigQuery · Athena: 실제 클라우드 계정·권한·과금 환경이 없으므로 SDK 계약/오류 처리 검증 범위입니다.
- 실제 GLM·DeepSeek 등 모델의 추론 품질, 실제 GPU 가속, 외부 메일 수신함 도달률은 로컬 프로토콜 검사로 보증하지 않습니다. Chromium WebGL 검사는 SwiftShader 소프트웨어 렌더러를 명시합니다.

## 재현

의존성 설치는 [개발 안내](../development/README.md)와 [설치 가이드](../install/README.md)를 따릅니다. Docker, Python 가상 환경, Chromium, Java가 필요합니다. SQL Server 호스트 실행에는 FreeTDS ODBC 등록이 필요하며 서비스 Docker 이미지에는 포함되어 있습니다. 모든 Docker 호출은 로컬 `/var/run/docker.sock`을 명시합니다. 생성 암호는 임시 0600 파일에만 저장하며 테스트 종료 시 컨테이너와 파일을 정리합니다. 이미지 캐시는 자동 삭제하지 않습니다.

```bash
# 연결별로 순서대로 실행: Docker vfs에서는 여러 대형 이미지의 동시 추출을 피합니다.
PRISM_RUN_LOCAL_SERVICES=1 PYTHONPATH=backend POLARS_MAX_THREADS=2 \
  .venv/bin/python -m pytest backend/tests/local_services/test_sql.py -k mysql -q
# -k mariadb / sqlserver / oracle / clickhouse / trino

PRISM_RUN_LOCAL_SERVICES=1 PYTHONPATH=backend POLARS_MAX_THREADS=2 \
  .venv/bin/python -m pytest backend/tests/local_services/test_web.py \
  backend/tests/local_services/test_sftp.py backend/tests/local_services/test_mail.py -q

PRISM_RUN_LOCAL_SERVICES=1 PYTHONPATH=backend POLARS_MAX_THREADS=2 \
  .venv/bin/python -m pytest backend/tests/local_services/test_storage.py -k gcs -q
# -k azure / s3; test_oidc.py는 실제 Keycloak 이미지를 사용합니다.

PYTHONPATH=backend .venv/bin/python tools/jdbc_h2_smoke.py --jar .tools/h2-2.3.232.jar

.venv/bin/python tools/cluster_infra.py up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_BROWSER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 \
  PRISM_TEST_ARTIFACTS=/tmp/prism-local-artifacts PRISM_CHROMIUM_PATH=/usr/bin/chromium \
  PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/cluster -q
.venv/bin/python tools/cluster_infra.py down

PRISM_RUN_PYTHON_CONTAINER_TESTS=1 PYTHONPATH=backend POLARS_MAX_THREADS=2 \
  .venv/bin/python -m pytest backend/tests/data/test_preparation.py -q
```

Oracle·여러 DB 이미지 실행용으로 넉넉한 Docker 저장 공간을 확보해야 합니다. 이 검증 환경은 root 32GB / Docker vfs였으며 Oracle 이미지 다운로드가 실패했습니다. 테스트는 인프라 실패를 성공이나 임의 skip으로 바꾸지 않습니다. `PRISM_RUN_LOCAL_SERVICES`가 없는 기본 실행에서는 외부 프로세스를 만드는 검사를 명시적으로 skip합니다.
