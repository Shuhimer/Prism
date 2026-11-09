# 소스 구조와 모듈별 검증

[문서 목록](../README.md) · [설치](../install/README.md) · [데이터 처리·API 참고](data-reference.md)

## 검증 산출물과 가이드 이미지

자동 촬영·벤치마크·브라우저 검사 결과는 `.tools/` 또는 `/tmp/`에 저장하고 Git에 추가하지 않습니다. 기존 도구의 기본 출력인 `docs/validation/evidence/`, `benchmarks/`, `reviews/`와 `docs/images/`도 Git에서 제외합니다. CI에서는 실행 결과를 artifact로 보관합니다. 검증 코드와 재현 설명은 계속 관리합니다.

사용자 가이드에 필요한 이미지만 문서와 함께 명시적으로 등록합니다. 새 이미지는 가이드에 연결한 뒤 `git add -f docs/images/guide/<image>.png`로 추가하고 `python scripts/update_source_archive.py`로 설치 ZIP 보존 목록을 갱신하세요. 촬영 JSON·로그는 가이드 자산이 아닙니다. `backend/tests/contracts/test_source_archive.py`가 미사용 이미지의 추적, 끊어진 가이드 이미지, 원시 결과의 재등록을 검사합니다.

## 역할과 의존 방향

기능 모듈은 화면/업무 단위로 묶고, 기능에 종속되지 않는 기술 처리는 공통 기반에 둔다. 파일 이동만으로 기존의 모든 도메인 간 의존성이 해소되었다고 보지는 않는다. 기존 저장소·연산 엔진의 계약을 유지하면서, 현재 분리한 경계는 아래와 같다.

```text
backend/app/
  main.py                       ASGI 진입점 (앱 생성만 호출)
  bootstrap/                    앱 조립·프로세스 시작/종료
  api/                          공용 HTTP 응답·상태·세션·작업 조회
  features/visualization/       차트 입력·선택 계약·SQL context·확장 집계
  features/analytics/           분류·예측·생존·안전한 시뮬레이션
  features/datasets/            데이터셋 API와 공통 업무 서비스
  features/dashboards/          대시보드 API·스키마·검증·저장 서비스
  features/tables/operations.py 공통 필터 검증·정렬 정책, 엔진별 적용
  infrastructure/persistence/
    sqlite.py                   연결 소유권·트랜잭션·스키마 초기화
  storage.py                    데이터셋 카탈로그·버전 핀·파일 계약
  accounts.py, managed_sources.py ... 기존 업무 모듈
  cluster/                      영속 작업·인증·공유·객체 스토리지
frontend/src/
  main.tsx                      언어 초기화·홈/작업 공간 지연 진입
  WorkspaceApp.tsx              작업 공간 조립과 최상위 상태
  features/
    analytics/                  방법별 설정·예측 시나리오 UI
    tables/                     데이터 표·위젯·가상화·필터·선택
    charts/
      chartOptions.ts           React·DOM에 의존하지 않는 옵션 계산
      localizedChartOptions.ts  언어별 라벨을 주입하는 UI adapter
      ChartView.tsx             렌더러 수명·이벤트·선택·내보내기
      GpuScatter.ts             WebGL 경로
      chartTheme.ts             차트 테마
    ai/                         채팅·모델 설정·설명·화면 맥락
  lib/async/                    debounce·취소·가시성 polling·동일 snapshot 재사용
  api.ts, types.ts, i18n.ts      공유 통신·타입·언어 계약
```

- `main.py`와 `bootstrap`은 조립 경계다. worker·업무 서비스·복구 경로에서 역으로 import하지 않는다.
- 데이터셋 API와 worker는 `features/datasets/service.py`를 공유한다. 작업 payload, 승인 시 권한 검사, worker의 활성 계정 재검사, 버전 pin, 결과 공개/fencing은 유지한다.
- 대시보드 복구는 HTTP handler가 아닌 저장 서비스를 호출하며 동일한 내용·레이아웃·데이터 권한 검증을 거친다.
- 차트 옵션 검사는 전체 순수 모듈을 로드한다. `.tsx` 소스의 문자열 구간을 잘라 실행하지 않는다.
- `infrastructure`는 업무 라우터·계정·AI 기능을 import하지 않는다. 필요한 경로/스키마는 호출자가 전달한다.
- `lib/async`는 React·API URL·권한을 모른다. 요청 함수와 콜백만 받는다. 공유 보드의 열 제한은 기능/서버에서 유지한다.
- `features/tables`는 표 관련 UI와 순수 변환을 소유한다. API 호출과 공유 권한 검증을 가상 렌더러에 넣지 않는다.
- 양방향 재export나 과거 경로용 중복 구현을 추가하지 않는다. 이동 시 실제 import와 테스트 경로를 수정한다.
- `cluster`의 workspace·fencing·transaction 경계는 공통화 명목으로 생략하지 않는다.

## 분석 입력·설정 공통 경계

- `features/analytics/adaptive.py`: SQL 사전 검증·실행과 DataFrame의 방법별 전체/표본/최근 구간 선택. `scope.py`의 예산·`column_batches.py`의 컬럼별 독립 실행을 공유합니다.
- `parameters.py`: 모델별 컨트롤 카탈로그. `estimators.py`: 적합 옵션 공통화·조합 검증·최종 적용 설정 기록. `schema.py`의 범위와 실제 추정기 생성에 함께 반영합니다.
- 프런트엔드 `CommonModelOptions`와 `NumericParameter`: 모델별 조건부 컨트롤과 숫자 편집. 미완성 숫자는 `numericValidity`에서 차단하여 JSON null과 혼동하지 않습니다.
- 결과의 `automatic_selection`과 `applied_parameters`는 Agent·대시보드에서도 사용합니다. 공유 응답은 표시용 스칼라만 전달하며 모델 상태를 노출하지 않습니다.

관련 테스트: `backend/tests/analytics/test_adaptive_scope.py`, `test_parameter_controls.py`, `test_models.py`, `frontend/tests/ui/numericValidity.test.mjs`. 실제 화면 재현은 [분석 입력·모델 설정 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/analysis-controls.md)을 참고하세요.

## 연결과 스키마 수명

`storage.connect()`와 `models.local_conn()`은 context manager다. 반드시 `with`로 사용하며 종료 시 commit 또는 rollback 후 연결을 닫는다. 연결을 블록 밖으로 반환하거나 재사용하지 않는다. 로컬 기능 스키마 초기화는 업무 트랜잭션 전에 수행한다.

`ensure_schema`는 DB 내부의 스키마 fingerprint를 확인한다. 동일 DDL을 매 API 요청마다 반복하지 않고, DB를 같은 경로에서 다시 만들었을 때도 초기화된다. 실패한 DDL과 초기화 기록은 함께 rollback한다. 이는 기존 idempotent 로컬 CREATE 스키마의 초기화 도구이며, 임의 ALTER migration이나 PostgreSQL ledger를 대체하지 않는다.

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

실행 명령, 의존성, 서비스별 성공 범위와 디스크·이미지 접근·Kubernetes 제약은 [로컬 서비스 통합 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/local-integrations.md)에 기록합니다. 공용 PostgreSQL schema fixture는 `tests/support/cluster_database.py`, 프로토콜 서버는 `tests/support/local_protocols.py`에서 공유합니다.

## Agent 질문·분석·보고서 통합 계약

`python tools/agent_questions_browser.py`는 자체 임시 데이터 디렉터리·API·SSE 제공자를 생성하고 종료 시 정리한다. 기존 서버 주소나 보드는 필요하지 않다. 프런트엔드 빌드와 Playwright Chromium이 필요하며, 브라우저 경로는 `PRISM_CHROMIUM_PATH`, 시스템 Chromium, Playwright 설치본 순으로 선택한다. 기본 fixture는 30,000행·300열이며 페이지 새로고침 후 질문 복원·추천 답변·직접 입력·실제 분석·차트 2개와 분석 표의 대시보드 저장을 검사한다. `--rows 600`으로 빠른 로컬 점검을 할 수 있다. 결과·스크린샷·trace·API 로그는 기본 `.tools/acceptance/agent-questions/`에 저장한다. `make browser-check`와 CI browser job에 포함된다.

`backend/tests/ai/test_agent_http_integration.py`는 로컬 HTTP/SSE 제공자와 실제 API·작업 큐를 통해 분할 tool-call 인자, 모델 고정, 질문 재개, 실분석 결과 참조를 검사한다. 제공자의 답변은 결정적 fixture이므로 실제 GLM/DeepSeek 등의 도구 선택 품질이나 운영 성능을 보증하지 않는다. 자세한 범위는 [Agent 계약 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-contract-e2e.md)을 참고한다.

## UI 배치 회귀 검사

빌드한 프런트엔드를 제공하는 **폐기 가능한 로컬 API**에서 실행한다. 아래 도구는 합성 데이터셋과 점검 대시보드를 생성하고 개인 설정을 변경하므로 운영 서버에 실행하지 않는다. Chromium과 Playwright가 필요하다.

```bash
python tools/ui_layout_browser.py --url http://127.0.0.1:8000 --output /tmp/prism-layout-audit
python tools/ui_detail_audit.py --url http://127.0.0.1:8000 --output /tmp/prism-ui-detail
python tools/ui_audit_regressions.py --url http://127.0.0.1:8000 --output /tmp/prism-ui-regressions
python tools/ui_layout_interactions_browser.py --url http://127.0.0.1:8000
python tools/preparation_connections_browser.py --url http://127.0.0.1:8000
```

첫 도구는 기능 메뉴·분석 11개 주분류·설정 16개 메뉴를 1440/780/390px에서 선택하고 캡처·가로 넘침·JavaScript 오류를 기록한다. 원문의 14개 중첩 방법론 메타데이터는 API와 분석 agent에 제공되며 이 도구가 별도 UI facet 필터를 검사하는 것은 아니다. 두 번째 도구는 같은 API의 점검 대시보드에서 폭 맞춤, AI 패널 열기/닫기, 수동 확대 유지, 전처리 그래프 배치와 탐색 탭을 확인한다. 캡처는 사람이 확인해야 하며, 외부 연결과 모든 분석 알고리즘의 실행 성공을 의미하지 않는다.

`ui_detail_audit.py`는 동일 임시 API에서 42개 분석을 실제 실행·복원하고, 34종 차트 편집창·전처리 노드·21종 연결 폼·설정 하단을 추가 촬영한다. `--sections data,preparation,analysis,charts,dashboard,agent,settings`로 범위를 지정할 수 있다. PNG·DOM snapshot·result.json·오프라인 index.html을 생성하며 실패 흐름은 별도로 기록한다. `ui_audit_regressions.py`는 포털 비활성 상태·자료형 배치·분포 숫자·분석 이력 닫기와 325컬럼 양축 가상 스크롤을 검사한다. [실제 점검과 한계](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/ui-detail-audit.md)를 참고한다.

## 컬럼 분포와 보고 레이아웃

`features/datasets/distributionPool.ts`는 UI 범위의 요청 동시성·LRU·취소를, `useDistributions`는 실제 API와 React 생명주기를, `DistributionColumnList`는 가상 목록과 미니 분포를 담당합니다. 캐시는 워크스페이스·데이터 버전·조회 방식·N별로 분리합니다. `distribution.ts`의 기본 조회 정책은 10만 행 이하 전체, 초과 시 무작위 10,000행입니다. 백엔드 `features/datasets/distributions.py`는 API 기본 `auto`도 실제 행 수로 판정하고 Polars 집계·중복 없는 표본·처음/마지막 N행을 실행합니다. 전체 행을 Python/브라우저로 수집하지 않고 구간/범주 집계 결과만 반환합니다. 전체 범주 집계의 자원은 고유값 수에 따라 증가합니다. 로컬의 전체/무작위/마지막·가상 데이터 조회와 클러스터 조회는 기존 distribution 작업 큐를 사용합니다.

`features/dashboards/ReportView.tsx`는 보고 시 보기 선택과 읽기 렌더링을 담당합니다. `canvasLayout.readingOrder`는 저장 객체를 수정하지 않는 조회 투영이며 실제 위젯·필터·권한 렌더러는 `Dashboard`에서 공유합니다. `Builder.actionsTarget`은 편집창 하단으로 저장 컨트롤을 이동하되 같은 계산 상태를 사용합니다. [검증·재현](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/exploration-reporting.md)을 참고하세요.

## 전체 회귀와 실제 인프라 검사

```bash
DATA_VIZ_EXECUTION_ENGINE=polars POLARS_MAX_THREADS=2 make test-backend
DATA_VIZ_EXECUTION_ENGINE=duckdb POLARS_MAX_THREADS=2 make test-backend
make cluster-up
PRISM_RUN_CLUSTER_TESTS=1 make test-backend MODULE=cluster TEST_ARGS='-v'
make cluster-down
```

기본 실행에서는 Docker·실제 서버가 필요한 검사가 skip될 수 있다. skip은 통과와 구분해 기록한다. `cluster-down`은 시험 데이터 볼륨까지 삭제하므로 운영 인프라에 사용하지 않는다. fixture HTTP 서버와 FastAPI TestClient는 실행 환경의 로컬 소켓 사용이 가능해야 한다. CI는 두 엔진, frontend, 실제 cluster와 브라우저를 별도 작업으로 실행한다.

## 이번 개선의 검증 대상

- SQLite 정상 commit·예외 rollback·연결 종료·실패 DDL rollback·동시 초기화·DB 재생성.
- 스크롤 debounce 이전 취소, 이미 실행 중인 응답의 늦은 성공/실패 억제, 재시도.
- 기존 필터/정렬·공유 테이블의 서버 권한 및 선택 열 계약.
- 모듈 이동 후 전체 수집, 각 모듈 단독 실행, 두 엔진 회귀, UI 타입·빌드.

단일 작업을 여러 Pod로 분산하거나 테이블의 결정적 정렬을 생략하는 변경은 하지 않았다. 전처리 다중 출력 중간 결과 공유, 대형 UI 번들 분할, API/업무/저장소의 추가 분리는 별도 의미·실측 검증이 필요한 개선 항목이다.

## 분석 확장 계약

현행 기능과 제한은 [분석 가이드](../product/analytics.md)에 기록한다. `features/analytics`는 schema, supervised(학습/CV), forecast, association, survival, simulation(JSON 예측기), scenarios(저장 결과), service(분기)로 역할을 분리한다. 기존 analysis 작업 종류와 저장 실행·대시보드 경로를 재사용하며 새 큐 종류나 DB 마이그레이션은 없다.

`POST /api/analysis-runs/{id}/simulate`는 기존 실행 읽기 권한 검사를 거쳐 저장된 모델에 입력을 적용한다. 본문은 `values`(설명변수 이름→유한 수치), 선택적 `vary`, `lower`, `upper`, `points`(2~51)이다. 시나리오 저장은 기존 데이터셋 analysis API에 `scenario_run_id`, `scenario`, `persist_model:false`를 전송한다. 원본 실행의 데이터셋과 일치해야 하며 필터를 함께 적용하지 않는다. 공유 보드 projection에는 모델 상태를 포함하지 않는다.

예측 상태는 JSON이며 최대 8 MB다. scikit-learn과의 예측·확률 동등성 테스트를 유지한다. 내부 트리 구조를 변환하는 Histogram Gradient Boosting은 라이브러리 업그레이드 시 반드시 이 검사를 수행한다. 프로세스가 임의 pickle을 읽지 않는다. 별도 모델 라이브러리의 신규 데이터셋 추론 지원은 이 실행 결과 기반 시뮬레이션과 다른 계약이다.

검증: `PYTHONPATH=backend pytest backend/tests/analytics -q`. 실제 화면 검사는 프런트엔드 빌드 후 `python tools/analytics_acceptance.py`로 수행한다(Playwright·Chromium 필요). 임시 로컬 API/저장소와 합성 400행만 사용하고 문서의 분석 화면을 `.tools/acceptance/analytics/`에 저장한다. 가이드 갱신은 `--output docs/images/analytics`를 명시한다.

두 변수 시뮬레이션은 `scenario.surface` 객체를 추가로 받는다: `x`, `y`, `x_lower`, `x_upper`, `y_lower`, `y_upper`, `points`(축별 2~21), 분류의 `class_label`, `display`(heatmap/surface), `rotation`(0~360), `elevation`(15~75). 모든 범위는 유한하고 증가해야 하며 두 축은 다른 저장 설명변수여야 한다. `response_surface.py`가 최대 442개 예측을 계산하고 `plot.surface`와 결과 표에 저장한다. 모델 상태는 공유 응답에서 제외하고 격자 표시 데이터만 공개한다. 프런트엔드 `ResponseSurface.tsx`는 분석·시뮬레이션·일반/공유 보드에서 같은 SVG 렌더러를 사용한다.

## 메뉴·AI 분석 카탈로그

`backend/app/features/analytics/methodology.py`는 52개 실행 방법을 11개 주분류에 각각 한 번씩 두고, 분야 안의 기본 표시 순서와 원문 기반 14개 중첩 방법론 facet을 정의한다. 생존 분석은 원문 taxonomy 밖의 확장이고, 인과·최적화·딥러닝/비정형·생성형 AI facet은 이 분석 방법 catalog에 실행 ID를 등록하지 않는다. 생성형 AI 기능은 분석 추정 알고리즘 등록과 별개인 앱 agent가 담당한다. 이 레지스트리를 수정한 뒤 `python scripts/update_analysis_catalog.py`로 `frontend/src/features/workbench/popularOrder.ts`와 `frontend/src/features/analytics/analysisCatalog.generated.json`을 갱신하고, `python scripts/update_analysis_catalog.py --check`로 생성 파일 동기화를 확인한다. 프런트엔드 UI와 `GET /api/analysis-runs/catalog`, agent의 `analysis_catalog`는 동일한 주분류·방법 순서 및 교차 방법론 메타데이터를 사용한다. 교차 facet은 API/agent용 메타데이터이며 UI 검색 필터가 아니다. `supported_features`는 개수·분야·상세 도구 포인터의 작은 개요를 반환해 카탈로그 중복으로 도구 응답 한도를 넘지 않게 한다. 프런트엔드 `features/navigation`은 로딩·실패/재시도·선택 상태를 담당하고 기존 statistics/mining page ID는 호환성을 위해 유지한다. 프로필의 기존 mining 시작 화면은 군집 분야로 연결한다.

`ScreenContext.analysis_category`와 `navigation_path`는 현재 위치를 전달하는 비신뢰 입력이며 권한 근거가 아니다. 데이터셋·컬럼·필터 검증은 기존 도구에서 계속 수행한다. 대시보드 필터를 다른 페이지의 agent 요청에 암묵적으로 승계하지 않는다. `AgentAnalysis`의 상세 열기는 실제 job ID·데이터셋·방법으로 이력 화면을 복원한다.

전체 시스템의 책임과 잔여 개선은 [서비스 아키텍처](../architecture/service.md)를 따른다. `contracts/test_architecture.py`는 runtime→tests/HTTP 진입점, 테스트 파일 간 import, 확장 시각화→구형 aggregator 역참조를 검사한다.

## 출력 격리 및 대용량 조회 회귀

- `backend/tests/data/test_python_output_boundary.py`: 제한 바이트 전송, 특수 파일 차단, Kubernetes Job의 쓰기 마운트 분리.
- `backend/tests/data/test_preparation.py`: `PRISM_RUN_PYTHON_CONTAINER_TESTS=1`로 실행 이미지 기반 실제 Docker 검증(실행 변수는 해당 fixture 참조).
- `backend/tests/dashboard/test_point_sample_cache.py`: 필터·버전 격리, 권한 재검증, 프로세스 간 표본 재사용, 디스크 예산.
- `backend/tests/cluster/test_cache_scheduling.py`: 실제 PostgreSQL에서 캐시 접수 독립성·miss 잠금 해제·전체 할당량.
- `tools/charts_acceptance.py --port 18117 --output /tmp/prism-chart-review`: 기존 기본34종을 대상으로 다른 개발 서버와 충돌하지 않는 포트로 차트와 시간축·필터 연동을 검증한다. 기본 포트는 18091이다.

## Agent 실행 API 타입 계약

새 실행 API의 응답은 `backend/app/features/agent_support/run_contracts.py`에서 검증한다. 변경 후 저장소 루트에서 `python tools/generate_agent_contract.py`로 프런트엔드 타입을 생성한다. CI는 `python tools/generate_agent_contract.py --check`로 생성물이 최신인지 검사한다. 기존 대화 payload의 상세 타입은 별도 계약을 유지한다.

### ruptures 분석 모듈

`features/analytics/change_points.py`는 `ChangePointSettings`, 사전 검증·행 한도와 실제 구간 분할을 담당합니다. `AnalysisConfig.change_points`가 API·Agent 도구 스키마의 단일 원본이며, `catalog`, `scope`, `feature_policy`, `feature_candidates`와 연결됩니다. 프런트엔드 `ChangePointOptions`는 알고리즘에 맞는 설정을 표시하고 공통 순서 편집기·결과·대시보드 위젯을 재사용합니다. 경계 표와 구간 요약은 역할을 구분하며 Agent에는 구간 집계만 전달합니다. [사용·처리 한도](../product/change-points.md), [모듈·브라우저 재현 검사](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/change-points.md)를 참고하세요.

### 탐색·설정 후속 UX

`features/datasets/distribution.ts`는 자료형 분류·검색·원래 순번 보존과 조회 분모 기반 결측률을 계산합니다. 기존 가상 범위·요청 풀을 재사용하고, 필터 변경으로 선택 컬럼을 바꾸지 않습니다. 명시적 선택 이동은 필터를 초기화하고 해당 카드에 스크롤·포커스를 복원합니다.

`features/charts/BuilderSectionNavigation.tsx`는 950px 이하 차트 빌더의 본문 두 영역 이동을 맡습니다. DOM을 숨기거나 차트를 재생성하지 않으며, 고유 영역 ID와 포커스를 함께 이동합니다. 팝업 편집에서는 노출하지 않습니다. `features/analytics/MethodGuidance.tsx`는 서버 feature policy의 짧은 요약과 기존 도움말을 묶습니다. 분석 API와 Agent의 입력 정책·식별자·실행 전 검증은 유지합니다. [화면과 실행 증거](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/ux-remaining-candidates.md)를 참고하세요.

## 모듈·컴포넌트 재사용

[재사용 경계와 표 모듈 계약](reusable-components.md)에서 순수 규칙, controlled UI, 서비스 어댑터의 역할과 다른 프로젝트로 가져갈 때 필요한 의존성을 확인합니다.

## 실제 PostgreSQL 연결과 상세 UI 검증

```bash
npm run build --prefix frontend
.venv/bin/python tools/postgres_connector_qa.py --output /tmp/prism-postgres-qa
```

Docker 로컬 소켓·프로젝트 Python 의존성·Playwright·Chromium이 필요합니다. 도구는 임시 PostgreSQL 17·로컬 API·비공개 임시 인증정보를 준비해 UI 연결 등록, 날짜 파라미터, 전체 추출, 갱신, 허용 테이블/읽기 경계, 실제 statement timeout과 실패 후 복구를 검사하고 정리합니다. [실측·제한](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/postgres-connector.md)을 참고하세요.

`tools/ux_release_acceptance.py`는 8개 브라우저 흐름을 실행합니다. 마지막 `designer_layout_acceptance.py`는 반응형 AI 도킹, 노드 편집 크기/닫기/초기 포커스, 긴 관계명, 로컬 실행 용량 표시를 확인합니다. `ui_detail_audit.py --sections analysis --methods normality,regression,ruptures`는 지정 분석만 실제 실행하고 촬영합니다. 모두 폐기 가능한 로컬 API를 사용합니다. [전체 디자이너 검토](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/designer-review-f09f6f3.md)도 참고하세요.

## 남은 기능의 독립적인 브라우저 검증

[남은 10개 영역 점검](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/remaining-features-review-20261108.md)은 모델링·관리·홈·저장 모델·지표·설정별 `tools/remaining_features_review.py --stage ...` 명령과 실제 클러스터 검사의 근거를 제공합니다. 각 실행은 임시 API·카탈로그를 만들고 종료하므로 운영 서버 주소를 넣지 않습니다. 출력 경로를 재사용해도 SQLite 연결용 fixture는 메모리에서 새로 만들어 등록합니다. 관리/홈의 과거 UI 선택자도 현재 상단 메뉴·우클릭·표 선택 흐름으로 갱신했습니다.

설정 공용 변경 잠금은 `features/settings/useExclusiveAction.ts`에 있습니다. 폴링/목록의 `loading`과 변경 작업의 `pending`을 분리하고, 서버 변경에는 기존 revision과 권한 검사를 유지하세요. Join/Pivot의 실행 전 검사는 `features/modeling/validation.ts`, 서버의 중복 키 거절은 `JoinSpec`이 소유합니다.

Docker `vfs`는 이미지 레이어를 컨테이너마다 복사합니다. 캐시된 앱 이미지를 사용하는 `local_services/test_runtime.py`는 로컬 이미지와 여유 8GiB(vfs), 2GiB(그 외)를 먼저 검사합니다. 이미지가 없으면 `prism:local`을 빌드하거나 `PRISM_QA_RUNTIME_IMAGE`로 **이미 존재하는** 앱 이미지를 지정합니다. 조건 부족으로 제외된 테스트를 런타임 합격으로 기록하지 마세요. 이 검사는 현재 소스를 읽기 전용으로 마운트하므로 새 이미지 빌드 검증과도 다릅니다. 공급자 DB 전체를 한꺼번에 pull하지 말고 검증할 종류를 `-k`로 한정하고 디스크를 확인하세요.


추가10종 차트·10종 분석은 `tools/chart_analysis_expansion_review.py`의 사이클별 실행기와 관련 모듈 시험을 사용한다. [확장 검증 기록](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-expansion.md)에서 실제 전체 범위와 빌드 해시를 확인한다. 기존34종 전용 도구의 개수를 현재 카탈로그47종과 혼동하지 않는다.


추가 진단은 기존 `result.plot`을 기본값으로 유지하고 `result.diagnostics`의 고정 키로 보관한다. 대시보드는 `diagnosticKey`, Python 도구는 `diagnostic_key`로 선택하며 승인된 완료 실행·실제 자식·방법·진단 상태·선택 표를 검증한다. UI 선택은 재적합하지 않고 공유 응답은 선택한 결과와 최소 근거만 반환한다. 진단 보기만을 위한 중복 알고리즘 ID를 만들지 않는다.

`features/analytics`의 mean_inference·hotelling·partial_autocorrelation·classifier_diagnostics·residual_diagnostics는 과학 커널이고, sql_mean_summary·streamed_residual_diagnostics는 원천 행을 수집하지 않는 SQL 어댑터다. `features/datasets/profile_numeric.py`는 예외적인 숫자 통계의 안정적 복구를 공통화하며 정상 프로파일의 기존 경로는 유지한다. 원인 없는 옛 통계 NULL은 `statistics.ensure`에서 한 번 보강하고, 명시된 overflow/underflow는 재시도하지 않는다. PostgreSQL 연결은 같은 실행 소유자의 중첩 범위에서 savepoint를 사용하고 다른 스레드·자식 task·만료 lease는 공유하지 않는다.

사용법·실제 입력·범위는 [진단 가이드](../product/diagnostics.md), 토론·역할·시험은 [추가5라운드](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-followup.md)를 참고한다. 신규 런타임 패키지나 서비스·DB 스키마 마이그레이션은 추가하지 않았다.

## 차트·분석의 수치·저장 계약

현재 [재검토 가이드](../product/chart-analysis-reassessment.md)와 [라운드별 증거](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-reassessment.md)는 차트 선택, 실행, Agent, 저장·공유를 함께 검증한다. 기능 수를 늘리기 위해 진단을 별도 분석 ID로 만들지 않는다.

- `visualization/forest.py`, `distributions.py`, `numeric_aggregates.py`: 원본 행별 입력 구간, 단위·집단을 유지하는 분포, 정확한 집계·생략·수치 상태. 실제 원본 필터와 표시 좌표를 분리한다.
- `analytics/stable_coordinates.py`, `sql_preprocessing.py`: 큰 원점·작은 단위를 먼저 정규화한 뒤 평균·분산을 계산한다. 학습·CV 내부에서만 적합하고 저장 상태로 같은 변환을 적용한다. K-means 사전 검증도 처리 좌표의 고유 벡터 수를 확인한다.
- `analytics/streamed_ols.py`, `classical_anova.py`, `welch_contrasts.py`: bounded sufficient statistics를 공유한다. 프레임 OLS의 기존 무작위 평가 분할·학습 중앙값과 SQL OLS의 해시 분할·학습 평균 기준값은 각각 유지한다. 삭제된 미사용 `linear_state` 생산자 대신 같은 OLS 계산 경로를 재사용한다.
- `analytics/portable_linear.py`, `finite_affine.py`: 검증된 정규화 모델과 유한 결과를 유지하는 아핀 계산을 제공한다. 표현할 수 없는 예측은 원본 행을 보존한 채 명시적 상태·NULL로 기록한다.
- 새 저장 모델의 좌표 전처리는 아티팩트 **v2**이며 기존 v1을 계속 읽는다. 새 시나리오는 `preconditioned_v2` 봉투에서 버전·실제 모델 종류·변환을 검증한다. 구버전 소비자는 새 의미를 조용히 무시하지 않고 지원 불가로 종료한다. JSON/HMAC·워크스페이스 권한·선택 결과만 공유하는 경계는 유지한다.

전체 suite와 부분 suite는 중복 집계하지 않는다. 새 전처리 상태를 검사할 때 원래 단위의 평균을 복원하고 학습 분할의 경계·행 수를 독립적으로 확인한다. 같은 helper를 호출하는 테스트만으로 학습 누수나 수치 정확성을 주장하지 않는다.

React named import를 사용하는 모듈은 모든 import 뒤에서 최상위 `lazy()` 화면을 선언합니다. Vite 개발 서버의 CommonJS interop은 named binding을 import 위치에서 초기화하므로 일반 ESM import hoisting에 의존하면 안 됩니다. [실제 개발 서버 진입 회귀](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/home-workspace-dev-fix.md)를 함께 검증합니다.

설치 ZIP에서는 테스트·검증 자료를 제외하므로 개발 검증은 `git clone`에서 수행합니다. 공개 가이드의 이미지를 추가·변경하면 `python scripts/update_source_archive.py`로 `.gitattributes`의 보존 목록을 갱신합니다. `--check`와 `contracts/test_source_archive.py`는 실행 파일·가이드 이미지 누락 및 검증 자료 재포함을 검사합니다.
