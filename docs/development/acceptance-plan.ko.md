# 릴리스 인수 시험 계획

[English](acceptance-plan.md) · 한국어 · [구현 계획](implementation-plan.ko.md) · [테스트](testing.md)

아래는 제안하는 출시 기준입니다. 명령은 기존 시험을 실행하며 추가 시나리오에는 새 시험 데이터나 수동 검토가 필요합니다. Git 저장소 루트에서 Node 22 환경으로 `make setup PYTHON=python3.12`을 실행하고 [브라우저 준비](browser-testing.md)를 따릅니다. 합성 데이터와 폐기 가능한 환경만 사용합니다.

## PR 검증

기준 버전에서 테스트 도우미 가져오기 오류를 재현합니다. CI-1 이후 아키텍처 시험과 두 엔진이 모두 통과해야 합니다. 건너뛴 시험 목록도 기준과 대조합니다. pip-audit는 별도 감사 환경에서 실행합니다. 상위 패키지 수정 대기는 미해결로 기록합니다.

```bash
.venv/bin/python -m pytest -q backend/tests/contracts/test_architecture.py
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make check
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
.venv/bin/python -m pip check
pip-audit -r backend/requirements-runtime.lock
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

전용 Docker 환경에서 클러스터 시험을 수행합니다. 기존 마이그레이션 시험에 직전 출시 버전의 SQLite 및 PostgreSQL + S3 스냅샷을 추가합니다. 재시작 후 소유권, 일정, 모델 서명, 연결과 해시를 검증합니다. 비어 있지 않은 대상에는 복원을 거부해야 합니다. 모의 복원 전 허용 데이터 손실과 복구 시간을 정하고 실측값을 기록합니다. 시험 볼륨을 삭제하는 `make cluster-down` 실행 전에 보고서를 보관합니다.

```bash
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_RUN_MIXED_LOAD_TESTS=1 PRISM_MIXED_LOAD_REPORT=/tmp/prism-mixed.json PRISM_BROWSER_TESTS=1 PRISM_LOAD_REPORT=/tmp/prism-cluster-load.json .venv/bin/python -m pytest -q backend/tests/cluster
```

### 5. 에이전트 동작

자체 시험 전 항목을 두 번 통과해야 합니다. 결측이 많은 3만 행 × 300열 데이터로 추가 질문부터 컬럼 선택, 대시보드 생성까지 확인합니다. 중단, 맥락 압축, 중복 승인 사례를 추가합니다. 같은 변경이 두 번 저장되면 실패입니다. 실제 모델 시험은 선택적으로 수행하고 별도 보고합니다.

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

Git으로 받은 소스에서 후보별 새 비공개 디렉터리를 만듭니다. 위 명령을 후보 환경에서 실행하고 아래 파일을 저장합니다. 원본 증빙은 공개 산출물에 올리지 않습니다.

| 파일 | 수집 방법 |
| --- | --- |
| `image-smoke.json` | CI 클러스터 진단 또는 `.cluster-local`의 검사 결과입니다. [이미지 가이드](../install/07-images.ko.md)의 OCI 리비전 라벨을 사용합니다. |
| `mixed-load.json` | `PRISM_MIXED_LOAD_REPORT`로 경로를 지정합니다. `PRISM_MIXED_LOAD_ROUNDS` 기본값은 3입니다. |
| `recovery.json` | 빈 격리 대상으로 `backup_restore.py rehearse`를 수행한 단일 JSON 기록 |
| `workspace.json` | `workspace_load_browser.py frontend/dist --samples 30 --verify` 표준 출력 |
| `agent.json` | `agent_quality.py --self-test --repeat 2` 표준 출력 |
| `provider.json` | 승인된 합성 입력으로 `agent_quality.py --live`를 실행한 결과입니다. 필수 검증이면 `--require-live`를 지정합니다. |
| `benchmark-polars.json`, `benchmark-duckdb.json` | 엔진별 1억 1행 이상 `large_scale.py --report` 결과 |

`EVIDENCE`, `BASELINE`과 두 시간 한도를 지정합니다. 같은 장비와 부하로 비교합니다. 아래 20% 상대 기준과 작업별 3초 절대 기준은 예시입니다. 두 명령을 모두 실행합니다. 증빙 도구는 이미지 ID와 커밋을 컨테이너 시험 기록과 대조합니다. 다른 파일이 같은 후보의 결과인지는 담당자가 확인합니다. 스냅샷 나이와 복원 연습 시간은 서비스 전체 RPO·RTO와 구분합니다.

```bash
python tools/load_regression.py "$BASELINE/mixed-load.json" "$EVIDENCE/mixed-load.json" \
  --max-regression-percent 20 --max-operation-p95-seconds 3
python tools/release_evidence.py "$EVIDENCE" --commit "$(git rev-parse HEAD)" \
  --image-id "$(docker image inspect --format '{{.Id}}' "$CANDIDATE")" \
  --max-rehearsal-seconds "$RESTORE_LIMIT" --max-snapshot-age-seconds "$AGE_LIMIT"
```

`CANDIDATE`는 시험한 로컬 Docker 이미지입니다. 배포에는 레지스트리 매니페스트 다이제스트를 씁니다. 담당자, 별도 수동 검사, 생략 항목, 롤백과 승인을 기록하고 한 명령이라도 실패하면 출시를 보류합니다.
