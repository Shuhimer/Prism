# d854190 검토 후 개선 구현

기준: [10개 역할 × 10라운드 검토](service-review-dc83ecc.md). 추진 14건과 추가 승인된 조건부 6건을 구현했습니다. SMTP 목적지 승인 `SEC-01`은 제외했습니다. 아래의 구현 여부와 검증 범위를 구분합니다. 운영 배포는 수행하지 않습니다.

| 항목 | 구현 내용 | 확인 범위 |
| --- | --- | --- |
| DATA-01 | 안전하지 않은 정수 토큰의 부동소수점 자동 추정 방지 | Int64 경계·큰 정수·결측·실제 CSV 저장 회귀 |
| DATA-03 | 행/미리보기 응답에서 안전 정수 초과 값 문자열화 | Polars/DuckDB HTTP 조회·필터, 실제 UI 복사/필터 |
| UX-02 | 작은 유효 수의 과학적 표기 | 5개 언어·극소값·0·문자열 구분 |
| ANALYTICS-01 | 생존 곡선 표시를 전체 시간 범위에서 간추림 | 5,000 경계·종료 시점·곡선 값, 추정 모집단 유지 |
| ANALYTICS-02 | 최종 적합과 CV 수렴 경고 구분 | 최종 적합 경고 및 fold 경고 회귀 |
| AGENT-01 | 제안 ID별 적용 확인, 부분 완료 복원 | API 재시도·부분 완료, 실제 AgentPanel 적용/재열기 |
| AGENT-02 | JSON/SSE 중첩 메시지 구조 검사 | 잘못된 choice/delta/message/tool/usage 구조 회귀 |
| PERF-01 | 대형 join/pivot 분포의 spill 가능 SQL 실행 | 결과 일치 및 합성 데이터 동시 실행 측정 |
| PERF-02 | 로컬 대기 분포 작업 취소 시 즉시 예약 반환 | 실행 전 취소·중복 반환 방지, 실행 중 native 취소 제외 |
| SRE-03 | 원천 스케줄러 성공/시도 진행 지표 | 실제 PostgreSQL stall/성공 복구, 경보 값 |
| PRODUCT-02 | 저장 분석과 고정 지표의 산출 근거 표시 | 분석 위젯 근거 재사용, 지표 정의/단위/고정 버전 정보 |
| QA-01 | 실제 PostgreSQL 필수 검사 skip 실패 처리 | 필수 지표 테스트 2건 실제 실행 |
| QA-02 | 현재 분포/반응형/표/Agent UI CI 인수 검사 | 실제 앱과 Chromium, 기존 3개 스크립트 및 추가 통합 검사 |
| QA-03 | 실패 시 허용한 진단만 보관 | 로그·JUnit 민감 정보 제거, 심볼릭 링크/설정 파일 제외 |
| PRODUCT-01 | 고유값 수와 집계 후 비율 KPI | 양 엔진 설정, 0 분모·집계 비율, 불변 버전 유지 |
| DATA-02 | 선택형 갱신 전처리 데이터셋 | 단일/다중 소스 DAG, 무변경 중복 방지, 실패 시 이전 결과 유지 |
| PRODUCT-03 | 관리자 보고서 스케줄 소유권 이전 | revision·동의·활성 계정·발송 중 차단·기본 정지; 로컬 편집 권한 거부는 주입한 경계로 검사 |
| SRE-01 | GC를 객체별 짧은 재검사 트랜잭션으로 분리 | 실제 PostgreSQL/S3의 참조·활성 공간·inbox 삭제 보호 및 객체별 서로 다른 transaction ID |
| SRE-02 | 1,000개 이후 실행 가능 후보 탐색 | 실제 PostgreSQL에서 차단 후보 1,001개 뒤의 작업 배분 |
| ARCH-01 | 기능별 쓰기 잠금과 공통 권한 회수 fence | 실제 PostgreSQL에서 서로 다른 기능 동시 쓰기와 독점 회수 대기 |

## 재현과 검증

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest \
  backend/tests/data/test_type_inference.py backend/tests/data/test_distributions.py \
  backend/tests/data/test_renewable_preparation.py backend/tests/metrics/test_metric_catalog.py \
  backend/tests/ai/test_stream_compatibility.py backend/tests/ai/test_agent_run_checkpoints.py \
  backend/tests/analytics/test_extended_methods.py backend/tests/dashboard/test_table_view.py \
  backend/tests/dashboard/test_report_delivery.py backend/tests/infrastructure/test_resource_admission_contract.py \
  backend/tests/infrastructure/test_ci_artifacts.py -q
npm test --prefix frontend
npm run build --prefix frontend
PYTHONPATH=backend .venv/bin/python tools/ux_release_acceptance.py
PYTHONPATH=backend .venv/bin/python tools/review_application_browser.py --output .tools/acceptance/review-application
```

최종 주요 회귀 묶음: **202 passed, 3 skipped**. skip은 별도 활성화가 필요한 브라우저 메일 캡처이며 해당 묶음의 인프라 성공으로 세지 않았습니다. 추가 DAG·소유권·진단·진행 지표 경계 묶음도 38 passed, 3 skipped로 통과했습니다. 이후 컬럼 간 동일 표본을 검증한 분포 모듈은 32건 통과했습니다. 프런트엔드는 39개 테스트 파일 통과 및 프로덕션 빌드 성공입니다. 외부 AI 모델의 일반적인 작업 성공률이나 실제 SMTP 서비스의 운영 성공을 주장하지 않습니다.

실제 인프라는 `tools/cluster_infra.py up` 후 `PRISM_RUN_CLUSTER_TESTS=1`로 활성화합니다. `test_lifecycle.py`, `test_review_improvements.py`, `test_metric_catalog.py`의 **7건이 skip 없이 통과**했습니다. 필수 PostgreSQL 지표 gate는 따로 2건 통과했습니다. 전체 클러스터/컨테이너/k8s 인수를 이번 변경에서 전부 다시 실행했다는 의미는 아닙니다.

[분포 측정 원본](benchmarks/distribution-spill-d854190.json): 각 입력 1,000,001행 조인, 250,001그룹 가상 피벗, 요청 수 1/3. 요청별 SQL 메모리 설정 256MB, 쿼리 스레드 2. 기록된 RSS는 준비 작업을 포함한 프로세스 누적 최고치입니다. 공유 캐시가 따뜻한 로컬 엔진 호출이고 HTTP·원격 객체 저장소·1억 행 측정이 아니며, 이전 버전 대비 속도 향상을 증명하지 않습니다.

## 운영상 한계와 적용

- 새 PostgreSQL 테이블 `prism_component_progress`는 기존 migration 경로로 생성합니다. API·worker·dispatcher를 같은 버전으로 갱신하세요.
- GC는 기존 채택 방어 잠금을 유지합니다. 객체별 DB 스캔 예산과 네트워크 timeout을 줄였지만 엄밀한 5초 응답 SLA는 아닙니다. 큰 카탈로그는 보류되거나 timeout으로 중단할 수 있고, 전체 객체 목록 수집 비용은 남습니다.
- 서로 다른 기능 쓰기는 병행하지만 같은 기능은 직렬화됩니다. 계정 권한 회수는 공통 독점 잠금을 계속 사용합니다.
- 갱신 전처리는 입력 버전의 주기적 확인입니다. 실시간 CDC/이벤트 DAG 스케줄러를 추가한 것은 아닙니다.
- 브라우저 Agent 시험은 저장된 결정적 제안을 사용합니다. 실제 UI 적용/복원을 확인하지만 외부 제공자의 추론·도구 선택 성능은 검사하지 않습니다.
- 사용자 안내: [재사용 데이터와 결과](../product/reusable-results.md). SMTP 목적지 승인, 전체 모델 설정 동결, 차트 enum 생성은 포함하지 않았습니다.
