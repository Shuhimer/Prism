# 릴리스 인수 시험 계획

[English](acceptance-plan.md) · 한국어 · [구현 계획](implementation-plan.ko.md) · [테스트](testing.md)

합성 데이터와 폐기 가능한 환경에서 다음 출시 검증을 수행합니다. 일부 시나리오에는 대표 시험 데이터와 운영자 검토가 필요합니다. Git 저장소 루트에서 Node 26 환경으로 `make setup PYTHON=python3.12`을 실행하고 [브라우저 준비](browser-testing.md)를 따릅니다.

## PR 검증

기준 버전에서 테스트 도우미 가져오기 오류를 재현합니다. CI-1 이후 아키텍처 시험과 두 엔진이 모두 통과해야 합니다. 건너뛴 시험 목록도 기준과 대조합니다. pip-audit는 별도 감사 환경에서 실행합니다. 상위 패키지 수정 대기는 미해결로 기록합니다.

```bash
.venv/bin/python -m pytest -q backend/tests/contracts/test_architecture.py
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make check
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
.venv/bin/python -m pip check
python tools/audit_dependencies.py backend/requirements-runtime.lock
npm --prefix frontend audit --omit=dev --audit-level=high
```

## 출시 후보 시험

### 1. 화면 반응 속도

동일한 장비, 자원 제한, 브라우저와 난수 시드로 기준 버전과 후보를 비교합니다. 캐시 유무를 구분하고 시나리오별로 최소 30회 측정해 p50·p95, 요청 수, 전송량, 최대 메모리를 기록합니다. 대표 대화형 조회에서 조작 피드백은 100ms 이내, 첫 유효 결과는 p95 기준 3초 이내가 목표입니다. 장기 작업은 3초 내 진행 표시와 완료 시간을 분리합니다. [응답 시간](../operations/response-time.md)을 참고합니다.

```bash
npm --prefix frontend run build
.venv/bin/python tools/chart_draft_browser.py
.venv/bin/python tools/workspace_load_browser.py frontend/dist --samples 30 --verify
.venv/bin/python tools/performance_review_browser.py --dist frontend/dist --output /tmp/prism-performance-ui --optimized
```

### 2. 데이터 형태와 정확성

브라우저에서 128행 × 1만 열을 확인하고 별도 자원을 확보해 1억 1행 × 4열을 시험합니다. 대량 행 시험은 DuckDB로도 반복합니다. 뒤쪽 컬럼 선택, 차트 합계, CSV 일치 여부와 행 수를 검증합니다. 메모리 예산 안에서 다열 데이터의 행 수도 늘려 최대 성공 규모를 기록합니다. 이 결과로 1억 행 × 1만 열의 처리를 보장하지 않습니다.

```bash
.venv/bin/python tools/wide_chart_browser.py --output /tmp/prism-wide-chart
PYTHONPATH=backend .venv/bin/python backend/benchmarks/large_scale.py --engine polars --rows 100000001 --report /tmp/prism-tall.json
```

### 3. 동시 작업

먼저 단일 계정으로 측정합니다. 이후 작업공간 세 곳에 계정을 나눠 동시 사용자 1·4·16명으로 표 스크롤, 다중 Y 차트, 대시보드 필터와 분석을 섞어 실행합니다. 단일 사용자 결과와 대조합니다. 무단 표본 추출, 사용자 간 캐시 유출, 메모리 부족 종료와 예기치 않은 재시작이 없어야 합니다. 취소 후 워커 자원이 반환되고 대기열이 비워지는지 확인합니다.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python backend/benchmarks/http_wide.py --rows 30000 --columns 300 --users 4 16 --rounds 2 --report /tmp/prism-http-wide.json
```

### 4. 업그레이드와 복원

전용 Docker 환경에서 클러스터 시험을 수행합니다. 직전 출시 버전의 대표 SQLite 및 PostgreSQL + S3 스냅샷으로 업그레이드를 연습합니다. 재시작 후 소유권, 일정, 모델 서명, 연결과 해시를 검증합니다. 비어 있지 않은 대상에는 복원을 거부해야 합니다. 모의 복원 전 허용 데이터 손실과 복구 시간을 정하고 실측값을 기록합니다. 시험 볼륨을 삭제하는 `make cluster-down` 실행 전에 보고서를 보관합니다.

```bash
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_REPORT=/tmp/prism-mixed.json PRISM_BROWSER_TESTS=1 PRISM_LOAD_REPORT=/tmp/prism-cluster-load.json .venv/bin/python -m pytest -q backend/tests/cluster
```

### 5. 에이전트 동작

자체 시험 전 항목을 두 번 통과해야 합니다. 결측이 많은 3만 행 × 300열 데이터로 추가 질문부터 컬럼 선택, 대시보드 생성까지 확인합니다. 중단, 맥락 압축, 중복 승인 사례를 추가합니다. 같은 변경이 두 번 저장되면 실패입니다. 대상 환경에서 모델 제공자를 활성화할 때는 실제 제공자 시험이 필수입니다. 제공자가 출시 범위에 없으면 명시적으로 생략을 기록합니다.

```bash
.venv/bin/python tools/agent_quality.py --self-test --repeat 2
.venv/bin/python tools/agent_questions_browser.py --all-analysis-columns --report-charts 6 --output /tmp/prism-agent-report
```

### 6. 접근 권한

소유자, 조회자, 권한을 회수한 멤버와 외부 사용자로 UI·API·에이전트·MCP를 시험합니다. 허용된 조회와 금지된 변경을 대조하고 미리 보기와 실행 사이에 권한을 회수해 재검증합니다. 거부 시 변경이 없어야 하며 로그에 비밀값이 없어야 합니다. 두 파드에서 호출 한도도 재검증합니다.

### 7. 화면 검토

영어·한국어 데스크톱 화면을 라이트·다크 테마에서 100%, 80%, 67%로 캡처합니다. 업로드, 탐색, 전처리, 차트 편집, 분석, 대시보드와 고정 채팅의 빈 화면·진행·오류·결과 상태를 대조합니다. 조작부 잘림, 결과 가림, 포커스 유실 또는 저장 실패 후 변경 손실이 있으면 수정합니다.

## 출시 판단

릴리스 기록에 커밋, 이미지 다이제스트, 환경, 민감 정보를 제거한 보고서, 생략한 시험과 롤백 담당자를 남깁니다. 필수 증빙 누락, 감사 실패, 데이터 손실, 무단 접근 또는 목표 초과 시 출시를 보류합니다. 수정 후 새 후보에서 영향받는 시험을 반복합니다. 이전 이미지 복귀 전 스키마 호환성을 확인하고 데이터 복원은 별도 연습합니다.

## 후보 증빙 검사

기준 버전과 후보 버전의 깨끗한 체크아웃을 준비합니다. 리비전마다 새 비공개 디렉터리를 만들고 같은 전용 장비, 자원 제한, 브라우저, 난수 시드와 부하 설정을 사용합니다. 시험 전에 복구 및 부하 한도와 연결자 범위를 정합니다. 레지스트리 매니페스트 다이제스트로 후보를 받은 뒤 이미지 검사와 격리된 배포에 같은 불변 참조를 사용합니다. 클러스터 픽스처 시험은 체크아웃에서 프로세스를 실행합니다. 이어서 대상 플랫폼에서 고정한 이미지로 배포 검사를 수행합니다.

증빙 수집 전에 승인된 기준 커밋과 이미지 ID, 이전 릴리스 다이제스트를 독립적으로 선정해 기록합니다. 기준 버전은 롤백 대상과 다를 수 있습니다. 이전 릴리스 스냅샷과 롤백 이미지가 승인된 다이제스트에 해당하는지 확인합니다. `EVIDENCE`와 `BASELINE`을 절대 경로로 지정합니다. `CANDIDATE`에는 받은 `repository@sha256:…` 참조를, `PREVIOUS_DIGEST`에는 승인된 롤백 이미지 매니페스트 다이제스트를 지정합니다. `BASE_COMMIT`과 `BASE_IMAGE_ID`에는 기준 커밋과 로컬 Docker 이미지 ID를 지정합니다. 동일 부하 환경을 식별하는 `TEST_ENVIRONMENT`를 정하고 환경 설정은 비공개 실행 기록에 남깁니다. `RESTORE_LIMIT`과 `AGE_LIMIT`는 초 단위로 지정하고 `REGRESSION_LIMIT`, `FLOW_LIMIT`, `OPERATION_LIMIT`에는 승인된 백분율과 절대 한도를 지정합니다. 원본 보고서와 증빙 참조는 비공개로 보관합니다.

### 보고서 수집

기준 체크아웃에서는 `PRISM_MIXED_LOAD_REPORT="$BASELINE/mixed-load.json"`으로, 후보 체크아웃에서는 아래 경로로 혼합 부하 시험을 각각 한 번 수행합니다. 각 환경에서 `make cluster-up`으로 폐기 가능한 서비스를 시작한 뒤 같은 시험 도구로 세 라운드 이상 실행합니다.

```bash
umask 077
mkdir -p "$EVIDENCE" "$BASELINE"
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_ROUNDS=3 \
  PRISM_MIXED_LOAD_REPORT="$EVIDENCE/mixed-load.json" .venv/bin/python -m pytest -q \
  backend/tests/cluster/test_release_load.py::test_release_mixed_user_concurrency

.venv/bin/python tools/image_smoke.py --image "$CANDIDATE" &&
  cp .cluster-local/image-smoke.json "$EVIDENCE/image-smoke.json"
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest -q --junitxml="$EVIDENCE/cluster.xml" \
  backend/tests/cluster/test_migration_upgrade.py::test_v1_upgrade_is_repeatable_and_preserves_boards \
  backend/tests/cluster/test_cluster.py::test_worker_death_recovers_without_duplicate_dataset \
  backend/tests/cluster/test_cluster.py::test_broker_outage_keeps_accepted_job \
  backend/tests/cluster/test_cache_scheduling.py::test_request_trace_survives_dispatch_and_worker_retry \
  backend/tests/cluster/test_accounts_cluster.py::test_accounts_cross_pod_permissions_and_suspended_jobs \
  backend/tests/cluster/test_mcp_quota.py::test_mcp_quota_is_atomic_and_isolated_across_replicas

.venv/bin/python tools/workspace_load_browser.py frontend/dist --samples 30 --verify > "$EVIDENCE/workspace.json"
.venv/bin/python tools/agent_quality.py --self-test --repeat 2 > "$EVIDENCE/agent.json"
for engine in polars duckdb; do
  PYTHONPATH=backend .venv/bin/python backend/benchmarks/large_scale.py \
    --engine "$engine" --rows 100000001 --report "$EVIDENCE/benchmark-$engine.json"
done
```

작업공간을 측정하기 전에 후보에서 `frontend/dist`를 빌드합니다. 빈 격리 복원 대상과 복구한 키를 설정한 셸에서 [복구 절차](../operations/backup-restore.ko.md)에 따라 검증한 백업으로 다음 명령을 실행합니다. 대표 객체, 데이터 참조, 권한 부여 내역, 서명된 모델을 준비합니다. 사용하는 연동에는 저장된 자격 증명도 포함합니다.

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py rehearse "$SNAPSHOT" \
  --confirm-empty-target > "$EVIDENCE/recovery.json"
```

제공자를 활성화한다면 비공개 `PRISM_AGENT_EVAL_*` 환경 변수에 승인된 엔드포인트, API 키와 모델을 지정하고 승인된 합성 입력으로 실행합니다. Trino 프로필을 배포한다면 감사를 마친 프로필 환경과 폐기 가능한 Docker 호스트에서 실제 서비스 시험을 실행합니다. 의존성 감사와 대상 환경의 예약 갱신 결과를 운영 기록에 포함합니다.

```bash
.venv/bin/python tools/agent_quality.py --live > "$EVIDENCE/provider.json"
PRISM_RUN_LOCAL_SERVICES=1 PYTHONPATH=backend .trino/bin/python -m pytest -q \
  --junitxml="$EVIDENCE/trino.xml" 'backend/tests/local_services/test_sql.py::test_sql_database_roundtrip[trino]'
```

### 운영 검증 기록

`operations.json`에는 `release`, `qa`, `operations`, `rollback`을 키로 갖는 `owners` 객체와 아래 항목을 키로 갖는 `checks` 객체를 저장합니다. 각 검증 항목에는 `status`, `owner`와 비공개 `evidence_ref`를 지정합니다. 통과한 항목의 예는 `{"status":"passed","owner":"qa-team","evidence_ref":"run-1049"}`입니다. 담당자는 개인 또는 팀 식별자로, 참조는 내부 기록 식별자로 남깁니다. 각 참조에서 보고서를 확인할 수 있도록 보관합니다.

| 검증 항목 | 통과 증빙 |
| --- | --- |
| `dependency-audits` | 출시 후보의 필수 Python 및 npm 감사 결과 |
| `previous-release-migration` | 승인된 이전 릴리스의 대표 SQLite 및 PostgreSQL + S3 스냅샷을 업그레이드하고 해당 `previous_image_digest`를 추가합니다. 반복 실행 후 재시작하여 소유권, 일정, 링크, 모델 서명과 데이터를 검증합니다. |
| `cross-replica-tracing` | 고정한 API·워커·디스패처를 시작하기 전에 마이그레이션합니다. 복제본을 오가는 제출, 전달과 실제 재시도에서 한 요청 ID를 추적합니다. 결과가 한 번만 게시되고 로그에 민감 정보가 없는지 검증합니다. |
| `restored-application` | 검증한 격리 복원 대상에서 대표 데이터 조회와 내보내기, 서명 모델 추론, 보드 접근 허용 및 거부를 확인합니다. 모의 복구 중에는 트래픽을 차단합니다. |
| `rollback` | 업그레이드한 스키마에서 승인된 이전 이미지로 복귀하거나 호환되는 복구 지점을 복원한 뒤 복귀합니다. `previous_image_digest`와 `method`를 추가하고 `method`는 `image-rollback` 또는 `restore-and-rollback`으로 지정합니다. |
| `access` | UI·API·에이전트·MCP에서 역할과 권한 회수 시나리오를 검증합니다. 거부 시 변경이 없고 복제본 간 호출 한도가 지켜지며 로그에 민감 정보가 없는지 확인합니다. |
| `visual-review` | 영어 및 한국어 화면 조합과 검토 결과를 기록합니다. |
| `database-postgresql` | 대상 PostgreSQL 연결, 신뢰할 수 있는 TLS, 마이그레이션, 준비 상태와 의도한 역할로 대표 조회 및 쓰기를 검증합니다. |
| `database-<driver>` | 운영에 쓰는 추가 DB 드라이버마다 추가합니다. 실제 대상의 인증·TLS, 쿼리 미리 보기, 등록, 데이터셋 조회를 검증하고 지원하는 경우 갱신도 확인합니다. |
| `provider` | 출시 범위에 포함되면 구성한 제공자의 결과를 검토하고 `provider.json`을 첨부합니다. |
| `trino` | 출시 범위에 포함되면 후보 프로필 감사와 예약 갱신 결과를 기록하고 실제 서버 왕복 시험의 `trino.xml`을 첨부합니다. |

제공자 또는 Trino가 승인된 범위 밖이라면 `"status":"skipped"`와 `"reason":"outside-release-scope"`를 지정하고 담당자와 범위 결정 참조를 남깁니다. 필수 항목은 통과해야 합니다. 실패 및 차단 결과도 비공개 기록에 보관합니다.

### 증빙 연결과 출시 판단

각 체크아웃과 환경에서 보고서를 수집한 뒤 매니페스트를 생성합니다. 후보 매니페스트는 커밋, 로컬 이미지 ID, 레지스트리 매니페스트 다이제스트와 각 보고서의 SHA-256을 연결합니다. 기준 매니페스트는 독립적으로 확인한 기준 버전과 혼합 부하 보고서를 연결합니다. 검사 도구는 운영자가 기록한 출처를 사용해 보고서 바이트가 교체됐는지 확인합니다. 매니페스트만으로 보고서가 지정된 이미지에서 생성됐는지 또는 로컬 이미지 ID가 레지스트리 다이제스트와 일치하는지 증명할 수 없으므로 이미지 다운로드 및 배포 기록에서 별도로 확인합니다. 매니페스트는 원본 보고서와 같이 보관합니다.

```bash
COMMIT="$(git rev-parse HEAD)"
IMAGE_DIGEST="${CANDIDATE##*@}"
IMAGE_ID="$(docker image inspect --format '{{.Id}}' "$CANDIDATE")"
python tools/release_evidence.py manifest "$BASELINE" --baseline --commit "$BASE_COMMIT" \
  --image-id "$BASE_IMAGE_ID" --environment "$TEST_ENVIRONMENT" > "$BASELINE/manifest.json"
python tools/release_evidence.py manifest "$EVIDENCE" --commit "$COMMIT" --image-id "$IMAGE_ID" \
  --image-digest "$IMAGE_DIGEST" --environment "$TEST_ENVIRONMENT" > "$EVIDENCE/manifest.json"

python tools/release_evidence.py "$EVIDENCE" --baseline "$BASELINE" \
  --baseline-commit "$BASE_COMMIT" --baseline-image-id "$BASE_IMAGE_ID" \
  --commit "$COMMIT" --image-id "$IMAGE_ID" --image-digest "$IMAGE_DIGEST" \
  --previous-image-digest "$PREVIOUS_DIGEST" --max-rehearsal-seconds "$RESTORE_LIMIT" \
  --max-snapshot-age-seconds "$AGE_LIMIT" --max-regression-percent "$REGRESSION_LIMIT" \
  --max-flow-p95-seconds "$FLOW_LIMIT" --max-operation-p95-seconds "$OPERATION_LIMIT" \
  > "$EVIDENCE/decision.json"
```

기능을 활성화한 범위에 따라 `--require-live` 또는 `--require-trino`를 추가하고 추가 운영 DB 드라이버마다 `--database-driver DRIVER`를 지정합니다. 예를 들어 `database-mysql` 검증에는 `--database-driver mysql`을 사용합니다. 검사 도구는 p95 측정값 15개 모두에 두 절대 한도와 상대 회귀 한도를 적용해 기준 버전과 다시 비교합니다. 종료 코드가 0이 아니거나 판정이 불완전하면 출시를 보류합니다. 스냅샷 경과 시간과 연습 소요 시간은 백업 시점과 도구 실행 시간을 보여 줍니다. 운영 복구 목표에는 서비스 정상화까지 걸린 시간과 훈련에서 관찰한 데이터 손실도 반영합니다.
