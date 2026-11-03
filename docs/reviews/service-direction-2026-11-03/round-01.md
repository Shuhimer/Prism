# Round 01: 10-agent snapshot

기준: 4fc7183. 아래는 각 에이전트가 직접 작성한 라운드 기여 원문이다. 다음 라운드는 이 전체를 검토한다.


---

## product

# R1 · product · 성과 중심 BI 제품 PM

**판단:** `4fc7183`은 반복 보고의 기반까지 갖춘 분석 워크스페이스다. 기능 개수보다 “오늘 업무에 써도 되는 숫자를, 같은 조건으로, 제시간에 전달하는가”를 다음 제품 기준으로 삼는다. 실제 사용률·고객 업무·지원 문의 자료는 없으므로 시장 적합성과 투자 효과는 **미검증**이다.

**확인됨 — 과거 공백의 해소.** `docs/bi-product-review.md`의 예약 갱신·안정 논리 ID 부재는 현재 사실이 아니다. `backend/app/managed_sources.py`의 `create`, `submit_refresh`, `tick`과 `frontend/src/ManagedSourcePanel.tsx`는 수동/예약 전체 갱신, 동일 ID, 실패 이력과 재시도를 제공한다. `backend/tests/data/test_managed_sources.py`는 이전 스냅샷 보존, 스키마 변경 승격 거부, 분석 입력 고정까지 검사한다. 보고 구독 역시 `backend/app/report_delivery.py`의 `Schedule`, `tick`, `run`과 `frontend/src/ReportSettings.tsx`로 구현되어 있다. 시간대·언어·SMTP·발송 이력·불확실한 발송의 자동 재전송 방지가 있다. 보고 구독을 처음부터 만들자는 제안은 폐기한다.

**확인됨 — 연결되지 않은 업무 계약.** 발송 예약은 시각 기준이며 `Schedule`에 성공 갱신 의존성이나 최대 허용 데이터 나이 조건이 없다. `run`은 마지막 성공 데이터를 사용하는 안내를 붙여 전송한다. `backend/app/report_capture.py:capture`는 데이터 버전을 고정하지만 반환 freshness는 상태와 마지막 성공 시각이다. “갱신 성공 후 발송”과 “마감 이전 데이터면 보류”는 별도 제품 기능이다. 원본 시점은 managed source에서 unknown일 수 있으므로 마지막 성공 시각을 원본 최신성으로 판매할 수 없다.

**확인됨 / 추론.** `frontend/src/Dashboard.tsx:Dashboard`의 연동 선택은 컴포넌트 상태이고 보드 전환 시 초기화한다. `frontend/src/types.ts:Board`에도 저장된 소비자 조회조건 계약이 없다. 차트별 영구 필터와 별개로, 매주 같은 조건을 재사용하고 동료에게 전달하는 저장 뷰가 부족하다는 **추론**이다. 조직 공통 KPI 정의·승인·버전 계약은 이번 실사 범위에서 발견하지 못했으며 전수 부재는 단정하지 않는다.

**검증:** 이번에 managed-source 핵심 계약 5개를 실제 실행하여 **5 passed, 5 deselected**를 확인했다. 두 파일 전체 실행은 HTTP 통합 구간에서 진행이 멈춰 종료했으므로 보고 발송 전체 통과로 주장하지 않는다. SMTP·브라우저 캡처 테스트는 소스를 확인했으며 이번에 완료하지 못했다. 다음 라운드에서는 한 업무의 갱신→검토→발송 완료율, 조건 복원 성공률, 숫자 대조 시간을 제안 지표로 평가하겠다. 현재 측정값은 없다.


---

## ux

# R1 · UX / 접근성

**확인됨 — 기반은 이미 넓다.** `frontend/src/main.tsx`의 `navigation`은 탐색·모델링·빌더·대시보드·통계·마이닝을 구분하고, 빈 화면에서 업로드와 샘플 시작을 제공한다. `MethodPicker.tsx`는 설명·목적별 분류·검색과 선택 후 요약으로 포커스 복귀를 갖췄다. `Builder.tsx`는 고급 설정을 접고 집계·축을 드러내며 전체 계산 행 수와 일부 결과 표시를 안내한다. 따라서 기능 발견 개선은 새 카탈로그 추가보다 현재 진입점의 연결에서 시작해야 한다.

**확인됨 — 작성과 소비의 분리는 존재한다.** `main.tsx:saveChart`는 저장 시 `placed:false`로 미배치 목록에 보내고, `ObjectShelf.tsx`는 드래그 외에 ‘배치’ 버튼을 제공한다. `CanvasBoard.tsx:GeometryEditor`에는 위치·크기 숫자 입력, 크기 조절에는 방향키 대안이 있다. `Dashboard.tsx`의 보고 보기는 작성 도구를 숨기고 진입·복귀 포커스와 Esc를 처리한다. “키보드 편집/보고 모드가 없다”는 진단은 현재 구현과 맞지 않는다.

**추론 — 초보자의 가장 큰 단절은 저장 직후다.** 저장은 알림만 남기며 빌더에 머문다. 사용자는 결과를 보려면 대시보드 이동→목록 확인→배치를 이해해야 한다. ‘보내기 완료 · 대시보드에서 배치’처럼 목적지와 다음 행동을 직접 연결하는 개선이 새 마법사보다 작고 유효하다. 보고 소비자에게는 전체 맞춤이 모든 차트를 축소하므로, 큰 캔버스에서도 순서대로 읽을 수 있는 목록형 보고 대안을 먼저 검증하자. 실제 화면에서 읽기 실패가 발생하는지는 미검증이다.

**확인됨 — 접근성 계약이 화면마다 다르다.** `useDialogFocus.ts`를 대시보드 편집 대화상자는 사용하지만 `main.tsx`의 도움말은 `aria-modal` 선언만 있고 초기 포커스·순환·복귀 연결이 없다. 공통 대화상자 규약 적용이 우선이다. `VirtualTable.tsx`에는 행 이동과 셀 Enter/Space 선택이 있지만 다수 셀의 `tabIndex=0`은 큰 표의 순차 탐색 부담을 만들 수 있다. 보조기기 실측 없이 접근성 완료를 선언하면 안 된다.

**확인됨/미검증 — 다국어 기반과 품질은 구분한다.** `i18n.ts:configureLanguage`는 12언어·아랍어 RTL·시간대·영어 대체를 처리한다. 번역 기능 신규 개발이 아니라 긴 번역문, RTL 캔버스 조작, 화면 읽기 순서를 검증할 단계다. `tests/i18n.test.mjs`, `themeContrast.test.mjs`의 존재를 확인했으며 이번 라운드 실행·브라우저·스크린리더 검증은 하지 않았다. 다음 라운드에서는 기능 수 확대보다 초보 작성자의 첫 보고 완성과 소비자의 정확한 해석을 경쟁 기준으로 삼겠다.


---

## data

# R1 · data · 현재 데이터 계약 실사

기준은 `4fc7183`이다. 역할은 데이터·시맨틱 아키텍트이며, 아래 사실과 개선 추론을 구분한다.

**확인됨 — 이미 갖춘 기반.** `backend/app/managed_sources.py::run_refresh/finalize`는 SQL 전체 스냅샷을 불변 물리 버전으로 만들고 논리 ID의 현재 포인터를 교체한다. generation·expected_version·active_job 검증으로 오래된 작업 게시를 막고, 컬럼 이름·순서·자료형 서명이 달라지면 이전 성공 버전을 유지한다. `storage.py::pin_scope/resolve_identifier`는 요청 중 버전을 고정한다. `relational.py::create_join/create_pivot`는 파생 정의에 물리 ID와 pinned_dependencies를 저장한다. 따라서 과거의 “원본 갱신과 버전 재현성이 없다”는 진단을 현재 사실로 사용하면 안 된다.

**확인됨 — 전처리·조회 계약.** `preparation.py::validate_source/validate_graph_sources`는 기대 버전 불일치를 거부한다. `register_output`은 레시피 SHA-256, Polars 버전, 다중 소스 계보를 보존한다. 미리보기에는 sampled·입력/행/열 한도를 명시하고, 전체 실행은 새 Parquet를 등록한다. 관계 생성은 기본 many_to_one과 중복 키 검사를 갖추며 DAG join도 cardinality를 검증한다. `execution.py::query`와 `relational.py::table_query`는 가로·세로 페이지 한도와 행 정렬 계약을 반환한다. 이 역시 무제한 pandas 로딩 또는 무검증 조인이라는 과거 공백과 구별해야 한다.

**확인됨 — 남은 경계.** 관리 소스의 source_as_of는 null, freshness는 unknown으로 유지된다. 마지막 성공 시각은 원천 데이터의 최신성을 뜻하지 않는다. `storage.py::profile_source`에는 결측·고유값·자료형이 있지만 단위, 통화, 업무 정의, 허용 결측률 같은 의미 계약은 이 검토 범위에서 확인되지 않았다. 조회 응답에는 chart의 provenance와 달리 실제 물리 버전이 직접 노출되지 않는다. Decimal은 관리 SQL 경로에서 명시적으로 거부하며, 일반 Polars 직렬화는 float로 바꾼다. 이를 금융 정밀도 지원으로 광고할 수 없다.

**추론 — 다음 토론의 중심.** 새로운 수집기보다 버전·계보·신선도·품질·의미를 연결한 작은 공통 계약이 우선이다. 스키마 변경을 일괄 거부하는 현재 정책을 유지하면서, 영향 확인과 승인된 마이그레이션 여정을 설계할 필요가 있다. 컬럼 수준 계보와 원천 일관성 보장은 미검증이다.

**검증 범위.** `test_managed_sources.py`, `test_preparation.py`, `test_query_engine.py` 세 파일을 로컬 실행했으나 5개 통과 표시 이후 진행이 멈춰 본인 프로세스를 중단했다. 전체 통과나 정지 원인은 미검증이다. 해당 파일에 버전 고정·스키마 가드·계보·조인·엔진 일치 테스트가 존재한다는 사실만 확정한다. PostgreSQL/S3 클러스터 테스트는 코드만 확인했고 이번에는 실행하지 않았다.


---

## performance

# R1 · performance · 현재 구현과 측정의 경계

**확인됨 — 실행 기반.** `backend/app/polars_engine.py::collect/source`는 Parquet lazy scan, 필터, 재귀 join 및 streaming 수집을 구현한다. `execution.py::query`는 열·행 창을 제한하지만 가상 데이터셋에는 전체 열 기준 정렬을 수행한다. 따라서 작은 응답이 작은 서버 작업을 뜻하지 않는다. `polars_engine.py::unsafe_reason`과 `execution.py::_chart`에는 큰 join build-side·고카디널리티 집계 등의 DuckDB spill 보조 경로가 있다. 이는 작업 하나의 엔진 선택이며 분산 쿼리 실행 증거는 아니다.

**확인됨 — 제한된 규모 실측 기록.** `backend/benchmarks/large_scale.py`와 `docs/benchmarks/polars-100000001.json`은 실제 100,000,001행, 4열, 1,000행 차원표와 단일 join을 사용한다. 저장된 Polars 필터 join 집계는 2.385초, 프로세스 최대 RSS는 963.35MiB다. 조건은 CPU quota 4, 가용 메모리 16GiB, 파일 캐시 미삭제, 1회다. `query_memory=256MB`와 별개로 `polars_memory_limit_enforced=false`가 명시된다. 이 값을 일반적인 1억행 응답 보장이나 Polars 메모리 상한으로 읽으면 안 된다. 다단계 join은 재귀 구현이 있으나 이 기록에는 없고, 넓은 열·큰 양쪽 입력·키 편향·다대다 팽창의 조합도 미검증이다.

**확인됨 — 캐시와 동시 요청.** `cluster/cache.py::fingerprint/reuse/complete`는 workspace·정의·버전 pin·필터 기준 재사용과 TTL/결과 크기 제한을 구현한다. `docs/benchmarks/release-load.json`은 3개 workspace의 각 1,000행 데이터에 12개 동시 요청, 단계별 36건 성공을 기록한다. 실제 고유 작업은 3개다. 이는 singleflight와 warm 재사용 증거이며 12개 독립 대용량 쿼리 처리량 증거는 아니다.

**확인됨 — 화면 경계.** `frontend/src/virtualGrid.ts`, `VirtualTable.tsx`는 양축 가상화를 제공한다. `backend/tests/cluster/browser_wide.py`는 실제 1,000열×200행과 응답을 모킹한 1억행 스크롤 기하를 명확히 나눈다. `docs/benchmarks/chart-render.json`의 5,000점 중앙값은 Canvas 195.9ms, WebGL 232ms이며 SwiftShader, 5회, 네트워크 제외다. 물리 GPU 우위는 미검증이다.

**추론 및 다음 검증.** 우선 독립 쿼리/동일 쿼리, cold/warm, 데이터 폭·join 팽창을 분리하여 대기시간·실행시간·RSS·임시디스크·취소 후 회수·화면 반응을 함께 측정해야 한다. 이번 라운드는 코드와 기존 JSON을 열람했으며 벤치마크나 테스트를 실행하지 않았다. 대규모 분산 성능 목표는 아직 제안 단계다.


---

## security

# R1 · security · 권한 경계 실사

**확인됨.** `cluster/auth.py::verify`는 RS256/ES256 서명, issuer/audience/exp/sub를 검증하고 workspace는 서명된 claim에서만 취한다. `WorkspaceMiddleware`는 계정 활성 여부를 확인한다. local 모드는 JWT 경계가 없으므로 두 실행 모드를 같은 보안 수준으로 소개하면 안 된다. `cluster/repository.py::dataset_row/get`의 데이터셋·작업 조회 경계는 workspace이다. 따라서 같은 workspace 구성원 사이의 데이터셋별 읽기·내보내기 제한은 이 경로에서 확인되지 않는다. 이는 테넌트 탈출 취약점 확정이 아니라 현재 권한 단위에 대한 관찰이다.

**확인됨.** `sharing.py::require`는 대시보드 owner/editor/viewer를 나누고 신규 보드는 restricted이다. `shared_boards.py::access`는 초대받은 workspace와 subject를 함께 검사한다. 외부 공유는 저장 위젯 조회 권한이며 원본 데이터셋 권한을 부여하지 않는다. 반면 같은 workspace 보드 viewer 역할이 데이터셋 직접 조회까지 막는다고 추정하면 안 된다. `main.py::export_data/download_job`은 데이터셋 또는 작업의 workspace 경계를 사용하고, 별도 내보내기 승인 역할은 없다.

**확인됨.** AI는 typed tool과 모델 개인/공용 범위, 암호화된 자격증명, URL 검증을 제공한다(`agent.py`, `ai_models.py`). 그러나 `category_counts`는 범주 값 자체를 모델에 보낸다. 집계 전송이라는 설명만으로 개인정보 비노출을 보장할 수 없다. 메일은 관리자 SMTP 설정, 예약 소유권, 발송 직전 계정·보드 편집권 재검사를 갖지만 수신자 도메인/데이터 반출 정책은 확인되지 않았다(`report_delivery.py::run`). 기능 결함과 조직 정책 공백을 구분해야 한다.

**확인됨/미검증.** Python은 기본 disabled이며 Docker 무네트워크·비루트 실행과 Kubernetes 토큰 비마운트/NetworkPolicy가 구현돼 있다(`python_preparation.py`, Helm `python-preparation.yaml`). 실제 CNI 강제 여부와 컨테이너 탈출 저항은 미검증이다. JDBC는 관리자 연결·테이블 허용목록, JAR 해시 검증, `setReadOnly(True)`를 갖는다(`connectors.py::import_jdbc`, `jdbc_drivers.py::prepare`). 드라이버를 신뢰해야 하며 DB 계정의 실제 최소권한은 코드만으로 입증할 수 없다.

**테스트 상태.** JWT 거부, 외부 공유 회수/원본 export 차단, AI SSRF, 메일 소유권, Python 격리 테스트가 존재한다. 이번 선택 실행은 `No module named pytest`로 수집 전 실패했다. 통과로 기록하지 않는다. 우선 개선 후보는 데이터셋·열·반출의 명시적 정책 계약, AI 범주값/메일 반출 가시화, 공유 회수와 export 결과 접근을 포함한 음성 권한 회귀 검증이다. 현 시점에서 새로운 악용 가능한 취약점은 확정하지 않는다.


---

## sre

# R1 · SRE 실사

**확인됨.** `backend/app/cluster/repository.py`의 `submit/heartbeat/recover_expired`와 `scheduling.py`의 `claim/dispatch_rows`에는 트랜잭션 outbox, attempt fencing, 만료 lease 회수, workspace별 실행 상한·차선 분리·dispatch 예약이 있다. `queue.py:execute`는 heartbeat를 잃으면 Celery 자식을 종료한다. `tests/cluster/test_cluster.py`에는 워커 강제 종료 후 복구, broker 중단 중 접수 보존, stale 결과 차단 테스트가 존재한다. 이번 검토에서는 실행하지 않았다.

**확인됨.** 복구 도구 `tools/backup_restore.py:backup/restore/verify`는 writer 정지 선언, 진행 작업·열린 업로드 검사, DB 잠금, PostgreSQL dump와 S3 객체 checksum, 빈 타깃·원본 덮어쓰기 차단을 제공한다. 복원 후 객체 descriptor의 ETag/version도 교정한다. `tests/cluster/test_backup_restore.py`의 격리 타깃 roundtrip은 `PRISM_RUN_BACKUP_TESTS=1` 조건부다. 실제 복구 시간과 운영 키 복원은 미검증이다.

**확인됨.** `activity.py:collect/tick/retain_jobs`는 workspace별 제한 배치 보존과 자산 계보 보호, 감사 로그를 제공하고, `cluster/maintenance.py`의 객체 GC는 dry-run 기본이다. `report_delivery.py:run/reconcile`은 SMTP sending 경계를 먼저 기록하고 불확실한 발송을 unknown으로 남겨 자동 중복 전송을 막는다. 비밀번호 암호화·TLS 확인과 로컬 실제 SMTP 테스트(`tests/test_report_delivery.py`)도 있다. 이력 확인 후 새 발송은 가능하지만 unknown 해소를 별도 승인·주석으로 기록하는 절차는 보이지 않는다.

**확인된 공백과 개발 방향.** `cluster/metrics.py:snapshot`은 대기·outbox·실패·lease·로컬 디스크와 CLI Prometheus 출력을 제공하지만 dispatcher 마지막 성공, 보존 적체, SMTP unknown/partial, 복구 검증 신선도는 노출하지 않는다. 운영 화면에 원인·마지막 진행·안전한 다음 행동을 연결하고, dispatcher 정지·DB 단절·복원 중간 실패를 재현하는 인수 테스트를 추가할 가치가 있다. `dispatcher.dispatch_once`는 `dispatch_rows`의 전역 advisory lock을 가진 동일 트랜잭션에서 broker 전송을 순차 수행한다. 느린 broker가 다른 dispatcher 예약까지 지연시킬 가능성은 **추론**이며 지연 주입 측정이 필요하다.

**개발과 인수 구분.** Helm에는 HPA/KEDA와 다중 replica 설정이 이미 있으므로 자동 확장을 신규 기반으로 제안하지 않는다. 개발 산출물은 복구 smoke 검증, 상태 지표·운영 UI, 장애 주입 검증이다. 운영자 인수는 사용자가 별도 수행할 실제 환경의 drain·재개, 백업 보관·암호화 키 보존, SMTP 이력 대조, 알림 수신, 복원 훈련과 RPO/RTO 측정이다. 배포나 운영 접근 권한을 요청할 이유는 없다.


---

## statistics

# R1 statistics — 통계적 타당성 실사

**확인됨:** 분석 기반은 이미 폭넓다. `backend/app/analysis.py::run`에 Welch t·ANOVA·상관·선형회귀, `exploratory.py::run`에 ECDF·Q-Q·Shapiro·순위검정, `advanced_analysis.py::run/regression/change`에 대응·반복측정·다변량 검정, 9종 추가 회귀와 CUSUM·Pettitt가 있다. 알고리즘 추가를 최우선 공백으로 보지 않는다. 일표본 평균 95% CI, 대응 평균차, Mann–Whitney 확률효과, Kendall tau도 이미 제공한다.

**확인됨:** `sql_analysis.py::_run`은 명시적 reservoir 표본(seed 42), 사용·결측 제외 행, 전체/표본 안내를 반환한다. Pearson은 열 쌍별 완전 관측, 회귀는 선택 변수·목표의 완전 관측을 쓴다. 다만 상관 결과는 쌍별 실제 n을 제공하지 않고 used_rows를 전체 행으로 둔다. 동일 색의 상관계수가 서로 다른 표본에 근거할 수 있다. 완전사례 제거는 결측 편향을 해결하지 않으며, 제외 전후 집단 구성 비교나 가중 표본 설계는 확인되지 않았다.

**확인됨:** 추가 회귀는 학습 내부 표준화와 무작위 75/25 홀드아웃을 사용하고 시계열·집단 종속 자료에는 쓰지 말라고 명시한다. 시간순·대상별 분할 선택은 없다. 기본 OLS의 SQL 경로는 X와 y 값의 hash로 분할하고 부족하면 학습 데이터 평가로 돌아간다. 따라서 회귀 점수의 비교에는 분할 방식·평가 행 수·학습평가 여부를 공통 계약으로 드러내야 한다. 일반화 성능의 불확실성과 기준모형 대비 개선도 아직 별도 지표가 아니다.

**확인됨:** 변화탐지는 유일한 순서 열을 강제하고 표본 모드를 거부한다. Pettitt는 동률·자기상관 미보정 근사 p-value, CUSUM은 임계값 없는 회고적 후보임을 명시한다. 이를 운영 경보나 계절성 제거된 변화로 해석하면 안 된다. 반복 분석의 검정군·다중검정 보정은 안내 문구만 확인된다(`frontend/src/analysisGuide.ts`). Welch/ANOVA에 효과크기·차이 CI를 붙이고 검정군을 명시하는 기능이 유용하다. 자동 가정검정 통과를 타당성 보증으로 삼지는 말아야 한다.

**추론:** `Analysis.tsx`와 `AnalysisWidget.tsx`는 메트릭·주의사항을 표시하고 저장 위젯에 실행 시점을 붙여 오해 방지 기반을 갖췄다. 다음 개선은 알고리즘 수보다 표본·관측단위·평가분할·효과와 불확실성을 결과/대시보드에 일관되게 유지하는 것이다. `backend/tests/analytics/test_advanced_analysis.py`에 SciPy 대조·정렬 불변성·홀드아웃 검증이 존재한다. 이번 라운드는 코드 정적 검토이며 테스트 실행 및 실제 사용자의 해석 정확도는 **미검증**이다.


---

## ml

# R1 · ml · 재현성과 실제 예측 품질

**확인됨 — 알고리즘 수와 사용 가능한 흐름은 다르다.** `backend/app/advanced_analysis.py::REGRESSIONS/regression`의 추가 회귀 9종은 학습 구간에서만 표준화한 seed=42 무작위 75/25 홀드아웃, R²·RMSE·MAE와 수렴 경고를 제공한다. 그러나 실행 결과만 저장한다. `backend/app/models.py::KINDS/train/infer`의 보관 대상은 선형회귀·KMeans·PCA·IsolationForest·DBSCAN 5종이며, 새 데이터 추론 가능 대상은 앞의 4종이다. DBSCAN은 명시적으로 추론을 거부한다. `frontend/src/ModelLibrary.tsx`에서 결과 데이터셋 열기와 새 입력 추론까지 연결되어 있어 단순 알고리즘 데모 수준은 넘는다.

**확인됨 — 재현성 기반은 실재한다.** `models.py::snapshot/train`은 고정 입력 스냅샷, 행 ID, 요청 설정·seed·라이브러리 버전·원본 정의 해시를 남긴다. `save_artifact/get/checked_artifact`는 허용 JSON 매개변수와 HMAC 검증을 사용하며 Python 객체 역직렬화를 피한다. `write_output`은 결측·무한값 행을 삭제하지 않고 `invalid_features`로 보존한다. 다만 `predict`의 입력 계약은 동일 이름의 수치형 열까지이며 단위·업무 의미·허용 범위는 검사하지 않는다. `preparation.py::register_output`의 버전 고정 레시피는 존재하지만 추론 시 모델과 함께 전처리를 실행하는 계약은 없다.

**확인됨 — 평가를 동일 조건에서 비교하기 어렵다.** `sql_analysis.py::regression`은 설명변수와 목표값의 hash로 약 25%를 분할하고, 추가 회귀는 행 단위 무작위 분할을 쓴다. 같은 데이터·알고리즘 비교에도 평가 행이 달라질 수 있다. 시간·집단 분할, 교차검증, 공통 기준모델·비교표는 조사 경로에서 확인하지 못했다. `sql_analysis.py::run`은 저장 모델을 별도 전체 유효 행으로 재학습한다고 명시한다. 따라서 화면 평가와 보관 모델의 출력은 서로 다른 학습 범위임을 유지해야 한다. `advanced_analysis.py::change`의 CUSUM/Pettitt는 회고적 단일 변화 후보이며 모델 입력 drift·성능 감시가 아니다.

**추론/제안:** 알고리즘 추가보다 동일 입력 버전·분할 ID·특징 계약·평가 지표를 묶은 실행 기록과 비교 가능한 회귀 파일럿을 우선한다. 실제 예측 품질 향상 폭은 미검증이다. `backend/tests/analytics/test_models.py`에는 행 보존·변조 거부·sklearn 추론 동등성 테스트가 존재한다. 이번 라운드는 코드 읽기만 수행했고 테스트와 운영 재현은 실행하지 않았다.


---

## ai

# R1 · ai · 근거 있는 추천과 통제 가능한 실행

**확인됨.** 기준 HEAD는 `4fc7183`이다. `backend/app/agent.py::metadata`는 필터·물리 버전·결측·근사 여부를 포함하는 집계만 반환하며 열 선택은 최대 32개다. `category_counts`는 최대 20개 범주 값을 반환하므로 “원본 행 없음”과 “값 자체가 외부에 전달되지 않음”은 구분해야 한다. `TOOLS`는 임의 SQL/코드 실행을 허용하지 않고 Pydantic 스키마와 소스 접근을 검증한다. `SYSTEM`은 데이터명·화면·이력·도구 출력을 비신뢰 입력으로 선언하고 수치 날조와 근거 없는 인과 해석을 금지한다.

**확인됨.** 차트·필터 제안은 `validate_proposal`에서 실제 열·수정 대상·리비전을 검증하고, `frontend/src/features/ai/agentContext.ts::assertProposalCurrent`의 화면 지문 검사 및 `AgentPanel.tsx`의 명시적 적용 버튼을 거친다. 전처리 `preparation_agent.py::validate_proposal`은 DAG 구조·소스·원본 버전을 검증하며 Python과 GUI 식은 미검증이라고 표시한다. SQL은 동일 DB 근거를 확인한 조회 초안으로 제공한다. `DataPreparation.tsx::applyAgent`도 현재 DAG와 비교하고 적용 후 미리보기를 안내한다. 이 기반은 유지할 가치가 있다.

**확인됨.** 모든 행동이 제안인 것은 아니다. 일반 채팅의 `run_analysis`는 별도 적용 없이 실제 분석을 최대 3개 제출한다. 추천 전에 `dataset_metadata`를 호출하라는 요구도 프롬프트일 뿐 서버 선행조건은 아니다. 채팅 도구 추적은 “검증 완료” 수준이어서 답변 수치와 통계 항목을 직접 연결하지 못한다. 위젯 `AgentWidget.tsx`에는 근거 JSON·근사 표시·350ms 지연·오래된 응답 배제가 있다. `ai_models.py::resolve_model`은 태그·우선순위·개인/공용 범위와 검증된 이미지 지원으로 선택하며 비용을 최적화하는 라우터는 아니다.

**추론·개선 방향.** 우선 답변/제안에 버전·필터·사용 통계의 구조화된 근거를 붙이고 근거 없는 수치 제안을 거절하자. 분석 실행은 예상 범위와 취소 의미를 보여 주는 실행 확인을 분리하자. 현재 AI 경로에는 6회 대화 루프·12회 도구·응답당 2,200토큰·시간 제한이 있으나 공급자 사용량 집계와 사용자별 금액 예산은 확인되지 않았다. 위젯 재생성에도 예산·재사용 정책이 필요하다. 프롬프트 공격의 실행 경계는 타입 검증으로 줄지만 오도된 설명까지 막는지는 **미검증**이다.

**검증 범위.** `backend/tests/ai/test_agent.py`, `test_preparation_agent.py`, `test_ai_models.py`와 `frontend/tests/agentPrompts.test.mjs`의 존재 및 일부 테스트 본문을 확인했다. 이번 라운드에는 테스트·실모델 호출·비용 측정을 실행하지 않았다. 앱 코드는 변경하지 않았다.


---

## delivery

# R1 delivery — 기능 수보다 검증 가능한 제품 범위

**확인됨:** 기준 HEAD는 `4fc7183`이다. 기능이 부족한 초기 골격으로 보기는 어렵다. `backend/app/main.py`는 분석·모델·AI·공유·예약·전처리 라우터를 조립하고 `lifespan`에서 local 스케줄러도 시작한다. `connectors.py`의 `submit_sql`, `submit_table` 등은 local/cluster 분기를 각각 가진다. `frontend/src/api.ts`의 `request`는 URL 정규식으로 interactive 여부·202 응답의 작업 반환/자동 대기를 결정한다. **추론:** 새 기능 하나가 API 계약·두 실행 모드·worker·화면·문서·권한 검증을 동시에 늘릴 가능성이 높다. 파일 크기 자체보다 이 변경 경로의 결합도를 비용으로 계산해야 한다.

**확인됨:** `.github/workflows/ci.yml`에는 polars/duckdb 전체 백엔드 테스트, 프런트 테스트·빌드, 실제 PostgreSQL/RabbitMQ/S3 기반 cluster·복원, 이미지 smoke·Helm 검증이 정의돼 있다. 다만 `frontend/package.json`의 test는 Node 테스트이며 CI에 브라우저 여정이나 `check-locales.mjs`의 명시적 단계는 없다. `scale.yml`은 수동 실행이다. 테스트 존재를 현재 커밋의 성공으로 읽으면 안 된다. `docs/production-readiness.md`의 원격 CI 성공 증거는 `43a0e8a`이고 현재 HEAD 성공 여부는 **미검증**이다.

**확인됨:** `test_lake_connectors.py`는 실제 로컬 Delta/Iceberg 스냅샷과 mock BigQuery/REST를 구분한다. `docs/research/connectors.md`도 다수 원격 DB·BigQuery/Athena 실계정 검증, SDK 강제 중단, decimal→Float64 한계를 공개한다. README의 폭넓은 “지원”은 이 조건부 보증표를 제품 화면에서도 볼 수 있을 때 신뢰할 수 있다. 새 커넥터 수 증가는 검증 계정·드라이버·인증서·권한·운영 문서를 계속 유지하는 비용이다.

**확인됨:** 이번에는 `node scripts/check-locales.mjs`만 실행했고 12개 사전·각 1,848개 메시지·자리표시자 검사를 통과했다. 의미·원어민 자연스러움·RTL 브라우저 품질은 **미검증**이다. `docs/localization.md`도 기계 번역 검수를 권고한다. `cluster/db.py:migrate`에는 advisory lock·순서·ledger가 있지만 `ready`는 version3/localization 표식만 검사한다. 문서는 자동 downgrade 부재와 API/worker/frontend 동시 배포 필요를 명시한다.

**제안:** 신규 분석법·연결 종류 확장은 보류하고, 이미 있는 업로드→분석→대시보드→예약 한 여정의 브라우저 회귀, 지원 보증표, migration 호환성·복구 증거를 우선 완성한다. 운영 인수의 IdP·CORS·경보·복원은 저장소 도구만으로 완료됐다고 주장하지 않는다. **추론:** 현재 기회비용은 기능 부재보다 기존 기능을 믿고 반복 사용할 근거의 부족이다. 비용·납기 수치는 측정 전 산정하지 않는다.
