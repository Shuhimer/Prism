# 모듈과 컴포넌트 재사용

기능별 디렉터리는 모듈 경계입니다. 디렉터리 분리만으로 다른 프로젝트에 바로 설치 가능한 패키지가 되는 것은 아닙니다. 현재는 기능 모듈과 서비스 연결 어댑터를 나누는 구조이며, 전체 서비스를 독립 배포 라이브러리로 패키징한 상태는 아닙니다.

## 표 기능의 경계

| 계층 | 위치 | 계약·의존성 |
| --- | --- | --- |
| 프런트엔드 도메인 규칙 | `frontend/src/features/tables/tableView.ts` | 정렬 우선순위·필터·자료형 분류. 외부 import 없음. `TableCell`, `TableView`, `applyTableView`, `nextTableSort`, `setTableSort`, `filterOperators` export |
| 우클릭 동작 구성 | `frontend/src/features/tables/tableActions.ts` | 위 도메인 모듈만 사용. 번역·복사·필터 열기·상태 변경 함수를 주입하여 메뉴 동작 배열 반환 |
| 정렬 편집기 | `frontend/src/features/tables/TableSortEditor.tsx` | controlled React 컴포넌트. 값·컬럼·컬럼명 표시 함수·변경 콜백을 props로 받음. API·저장 기능 없음 |
| 가상 표 | `frontend/src/features/tables/VirtualTable.tsx` | 데이터·컬럼·자료형·viewport 콜백·선택 콜백으로 로컬/서버 표 공용 렌더링 |
| 조회 어댑터 | `frontend/src/features/tables/DatasetTable.tsx`, `frontend/src/features/tables/DashboardTable.tsx` | 서비스 API, 권한 있는 공유 조회, 버전 변경, 취소·오류·재시도 연결 |
| 백엔드 요청 계약 | `backend/app/features/tables/models.py` | Pydantic만 사용. 저장소·HTTP 의존 없음. 필터 연산자, 정렬 방향, 최대 5개·중복 금지 검증 |
| 백엔드 실행 어댑터 | `backend/app/features/tables/operations.py` | 검증한 계약을 Polars·DuckDB 연산으로 변환. 서비스 engine과 HTTP 오류를 사용하므로 다른 저장소로 가져갈 때 교체 |

`query_models.py`는 기존 import 경로 호환을 위해 표 모델을 다시 export합니다. 신규 표 모델 구현은 표 기능 디렉터리에서 관리합니다. 기존 단일 정렬 객체 요청과 새로운 정렬 배열 요청을 모두 수용합니다.

## 다른 프로젝트에서 사용하는 방법

순수 규칙만 필요하면 `tableView.ts`를 가져와 `TableView`와 행 배열을 전달하면 됩니다. 우클릭 메뉴가 필요하면 `tableActions.ts`를 함께 가져와 호스트의 번역·클립보드·상태 변경 함수를 연결합니다. 메뉴의 실제 렌더링 프레임워크를 강제하지 않습니다.

```ts
const view = {sort: null, table_filters: []};
const first = setTableSort(view, 'region', 'asc');
const second = setTableSort(first, 'revenue', 'desc');
const displayedRows = applyTableView(rows, second);
```

React UI를 가져가려면 `SelectField`, 번역 어댑터, Lucide 아이콘, 공통 CSS 토큰, 대화상자 포커스 및 우클릭 provider 의존성도 연결해야 합니다. `DatasetTable`을 그대로 복사하여 기존 서비스 URL·권한 처리가 새 프로젝트에 남게 하지 말고 새 API 어댑터를 작성하세요. 대용량 서버 표에는 `applyTableView`로 현재 페이지만 정렬하지 않고 서버에 전체 조건을 전달합니다.

백엔드에서는 표 모델만 가져오면 Pydantic 이외의 런타임 의존성이 없습니다. 실행 어댑터는 컬럼 허용 범위, 안전한 리터럴 처리, 원천 자료형, 전체 행 정렬 후 투영·페이징을 보장해야 합니다. 다중 정렬 뒤 전체 컬럼의 tie-break 순서를 유지하여 별도 viewport 조회의 행이 섞이지 않도록 합니다.

## 개발 기준과 검증

- 도메인 로직에 API·컴포넌트·전역 상태를 섞지 않습니다.
- UI는 props와 콜백으로 동작하고 저장·권한·조회는 어댑터에서 담당합니다.
- 프런트엔드 표 테스트는 `npm run test:tables --prefix frontend`로 실행합니다.
- 백엔드 표 계약·양 엔진 회귀는 `PYTHONPATH=backend .venv/bin/python -m pytest backend/tests/dashboard/test_table_view.py`로 실행합니다.
- 실제 UI 연동은 `tools/table_interactions_acceptance.py`와 `tools/ux_release_acceptance.py`로 확인합니다.

서비스의 다른 기능에도 같은 경계를 적용합니다. 기존 최상위 오케스트레이터와 서비스 전용 UI 의존성이 남아 있으므로 모든 파일이 독립 패키지라고 가정하지 않습니다. 새 기능과 수정 기능부터 이 경계를 지키고 공용 도메인 코드의 복제 대신 재사용을 우선합니다.

## 헤더 요약 확장

`headerSummary.ts`의 `summarizeHeader`는 외부 import 없는 로컬 결과 집계 함수입니다. `VirtualTable.tsx`는 `loadHeaderSummary(column, view, signal, options?)` loader와 `summaryRevision`을 받으므로 특정 API나 데이터셋 ID를 알지 않습니다. 이 props는 가상 표에 전달하고, 실제 조회는 DatasetTable·DashboardTable이 연결합니다. loader는 현재 필터 결과를 집계해야 하며 현재 viewport의 행만 집계해서 전체 분포로 표시하면 안 됩니다.

서버 분포 요청의 `table_filters`, `filters`, `related_filters`, `relationship_revision`은 표와 같은 검증·관계 필터 범위를 사용합니다. 공유 표는 `/shared-dashboards/{grant}/widgets/{widget}/distribution`에서 공개된 요약 컬럼과 조건 컬럼만 허용합니다. 순서 변경은 분포 캐시를 무효화하지 않으며 원천 버전·필터 변경은 무효화합니다. 보이지 않는 컬럼 조회는 취소하고, 실패한 요약은 개별 재시도할 수 있습니다.

`tableLabels.ts`는 번역 함수를 주입받아 숫자·시간 조건의 표시 이름을 구성합니다. 조건 편집기·활성 칩에서 같은 함수를 사용하여 의미와 문구를 맞춥니다.

### 분포 선택과 범주 팝업

- `headerSummary.ts`의 `summarySelection`은 막대 구간을 수치 범위 또는 범주 membership 조건으로 변환하는 순수 함수입니다. `tableView.ts`의 `setHeaderSelection`은 같은 컬럼의 기존 헤더 선택만 교체하고 수동 조건·정렬을 보존합니다.
- `useHeaderSummary.ts`는 취소·지연 조회·캐시를 담당합니다. `HeaderSummaryPlot.tsx`는 포인터·키보드 선택과 값 축, `CategoryDistributionDialog.tsx`는 검색·페이지·다중 선택을 담당하며 API 호출은 loader로 주입합니다.
- 선택적 loader 옵션은 `{offset, search}`입니다. 기본 헤더는 상위 10개, 팝업 어댑터는 `top_n=50`, `category_offset`, `category_search`를 전달합니다. 응답의 `category_total`, `has_more_categories`로 페이지를 구성합니다. 검색은 대소문자 무시 리터럴 검색이며 비율 분모는 검색 전 처리 행 수입니다.
- 서버 표 조건은 `in`/`not_in`과 최대 50개의 `values`를 지원합니다. 자료형별 변환·리터럴 검증은 공통 실행 어댑터에서 처리합니다. `source: 'header_summary'`는 프런트엔드의 선택 소유권 표시이며 서버 실행 의미를 바꾸지 않습니다.

## 문맥 도움말

`features/inputs/HelpTip.tsx`는 텍스트 설명을 받는 공용 UI입니다. React·ReactDOM 포털·Lucide·번역 어댑터와 공통 `--surface`, `--text`, `--text-muted`, `--border`, `--accent` 토큰을 사용하며 서비스 API 의존성은 없습니다. 다른 프로젝트에서는 번역과 CSS 토큰을 연결하세요.

반복 사용법·배경 설명은 해당 입력·행동 옆 `?`로 제공하고, 오류·실행 조건·처리 범위·동의·복구 불가 안내는 화면에 남깁니다. 도움말에 링크·버튼을 넣지 마세요. 복잡한 상호작용과 참고 문서는 펼침 영역이나 대화상자를 사용합니다. 키보드 초점·Escape·바깥 클릭·터치와 포털의 화면 경계는 `tools/browser_help.py`를 사용하는 실제 브라우저 도구로 검사합니다. 인쇄·내보내기에서 도움말 UI는 제외합니다.

## 에이전트 앱 제어

`features/ai/AgentComposerControls.tsx`는 모델 목록·선택값·관리 콜백·표시 옵션을 props로 받는 입력창 UI입니다. 서비스 API를 직접 호출하지 않습니다. `appBridge.ts`는 중첩 전처리 대화가 앱 호스트의 화면 이동·저장 상태 갱신을 요청하는 어댑터이며, 호스트가 없으면 거부합니다.

입력창은 `scopeDescription`과 `suggestionControl`을 선택적으로 받아 대상 확인·추천 재열기를 표시합니다. `AgentHost`는 동일 portal을 유지하면서 작은 화면 확대 버튼을 `headerControls`로 전달합니다. `agentContext.ts`는 완전한 레코드 단위로 화면 설명의 예산을 줄이며 분석·전처리 변경도 자동 적용 검사에 포함합니다. `agentReceipts.ts`는 UI 갱신·적용 확인 콜백 실패 시 이미 저장/적용된 결과를 유지합니다. 모델 호출이나 서비스 변경을 다시 실행하지 않습니다. [10라운드 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-ten-round-improvements.md)을 참고하세요.

`agentRunLifecycle.ts`는 `read`·`delay`·재시도 판정 콜백을 받아 실행 상태를 관찰합니다. 전송 API와 분리되어 읽기 재시도가 새 모델 작업을 만들지 않습니다. `AgentServiceReceipt.tsx`는 제출된 작업과 저장된 변경의 표현을 구분합니다. `agentContext.ts`의 후속 실행 메모리는 화면 원천·버전·필터에 묶이고, 전체 위젯 설정의 짧은 지문은 100개 초과 위젯의 변경도 감지합니다. 지문은 접근 권한 검사를 대신하지 않습니다. [20라운드 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-twenty-round-improvements.md)을 참고하세요.

`pendingAgentQuestion`은 질문 ID를 받아 해당 작업을 선택하고, 명시한 ID가 종료되었거나 존재하지 않으면 다른 질문으로 대체하지 않습니다. `AgentObservationError.reply`는 상태 조회를 재시도한 뒤에도 실패할 때 마지막으로 확인한 실행 데이터를 보존합니다. 권한 실패·취소는 이 예외로 바꾸지 않습니다. `canApplyAgentReply`는 UI와 수동 실행에서 동일한 중단 상태 규칙을 적용하며, ACK도 이를 다시 검사합니다. [후속 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-thirty-round-followup.md)을 참고하세요.

백엔드 `features/agent_support/app_tools.py`는 고정 작업 이름과 Pydantic 계약을 기존 서비스에 연결합니다. 새 기능은 등록·권한·읽기/쓰기 구분·개정 충돌·비밀정보 제한 검사를 함께 추가합니다. `profile.update`는 부분 변경을 기존 설정과 합친 뒤 원래 프로필 서비스로 검증·저장합니다. 임의 모듈/함수/HTTP 경로를 모델 인자로 실행하지 않습니다. [실행 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-app-control.md)을 참고하세요.


## 정밀한 표·미리보기와 파일 내보내기

- 백엔드 `features/tables/wire.py`는 HTTP 표/preview 경계에서 정밀 Decimal·안전 범위 밖 정수를 문자열로 전달합니다. 차트·통계의 기존 산술 타입은 별도 유지합니다. `features/tables/preview.py`는 기존 preview만 한 번 보정하며 전체 통계를 다시 만들지 않습니다.
- `features/datasets/exact_bins.py`는 정확한 숫자 필터 경계를 표시 좌표와 분리합니다. 클라이언트는 `filter_lower`·`filter_upper`를 float로 변환하지 않고 그대로 반환해야 합니다.
- 프런트 `features/tables/numericCell.ts`는 자료형이 있는 정밀 문자열의 비교·필터·정렬을 소유합니다. 모든 문자 컬럼을 숫자로 해석하지 않습니다. `dialogHost`와 `useDialogFocus`는 호출한 창·상위 dialog를 기준으로 팝업, 포커스, 문서별 스크롤 잠금을 관리합니다.
- `features/exports/xlsx.py`는 두 엔진의 XLSX 스트리밍 writer·형식 한도·원문 보존·실패 정리를 공유합니다. 프런트 `features/exports/exportLimits.ts`는 알려진 행·열 한도를 시작 전에 안내합니다. 데이터셋 자체나 CSV·Parquet의 컬럼 제한이 아닙니다.
- `SettingsDraftContext`는 하위 설정의 dirty/busy·명시적 버리기를 부모 닫기·탭 이동과 연결합니다. 성공한 서버 저장과 후속 목록 조회 실패를 구분하고, 저장 결과를 다시 생성하지 않도록 보존합니다.

## 화면 보존과 선택 목록 순서

`frontend/src/features/workbench/RetainedPanel.tsx`는 React만 의존하는 지연 초기화 패널입니다. 첫 활성화 이전에는 자식을 마운트하지 않습니다. 방문 후 숨겨지면 부모 변경으로 인한 자식 트리 재조정을 건너뛰고, 복귀 시 최신 props와 콜백을 반영합니다. 자식의 자체 상태 변경과 이미 실행 중인 작업은 계속됩니다. 데이터셋 등 자원의 수명이 바뀌면 `key`를 바꿔 초기화하세요. 현재 분석 화면에서 사용합니다.

`popularOrder.ts`의 `prioritize()`는 원본 배열을 변경하지 않는 순수 정렬 함수입니다. 대표 항목 뒤에 전문 항목과 신규 항목을 기존 상대 순서로 보존합니다. 표시 순서는 서비스 ID나 저장된 분석·차트 구성을 변경하지 않습니다.

## 성능과 로딩 경계

- `main.tsx`는 홈과 작업 공간 진입만 조립하고, `WorkspaceApp.tsx`는 작업 공간 상태를 소유합니다. 전처리·관계 모델·분석·설정은 `DeferredView`를 통해 필요할 때 불러옵니다. 등록 drawer도 같은 lazy 경계를 사용합니다.
- `lib/async/visiblePolling.ts`는 한 번에 하나의 조회만 실행하고 숨긴 탭을 건너뛴 뒤 복귀 시 갱신합니다. `stop()`은 요청·타이머·listener를 정리합니다. 성공 콜백에서 `signal.aborted`를 확인하세요. `retainSnapshot.ts`는 불변 JSON 응답이 같으면 기존 참조를 유지합니다.
- `tableColumnKinds()`는 명시된 타입이 있으면 셀을 읽지 않고, 미지정 타입은 첫 유효 값까지만 읽습니다. 무필터·무정렬 `applyTableView()`는 원본 배열을 반환하므로 호출자는 결과를 불변으로 취급해야 합니다. 정렬은 복사본에 적용합니다.
- 숫자 formatter는 locale·표기 방식별로 최대 32개를 보존합니다. 데이터 행·계정·토큰을 전역 캐시에 보존하지 않습니다.
- `AgentMarkdown`은 HTML·이미지를 제한하는 동일 렌더링 정책을 유지하며 변경 없는 답변의 파싱을 재사용합니다. `CanvasBoard`는 기하 wrapper와 memo 위젯 본문을 나눕니다. `ChartView`는 옵션 제출과 선택 표시를 분리하고 강조를 batch 처리합니다.
- `canvasLayout.ts`의 `fitCanvasViewport()`는 콘텐츠 경계와 실제 stage의 `clientWidth`·`clientHeight`를 받아 배율·이동 값을 반환하는 순수 함수입니다. 전체 맞춤은 두 치수를, 가로폭 맞춤은 너비만 사용합니다. 편집·보고 화면의 도구 모음 높이가 다르므로 창 높이에서 고정값을 빼서 대체하지 마세요.

- `lib/async/frameTask.ts`는 최신 입력만 다음 프레임에서 처리합니다. pointerup에는 `flush()`, 취소·unmount에는 `cancel()`을 사용하세요. RAF 함수를 주입해 DOM 없이 검증할 수 있습니다.
- `useChartActivation()`은 최초 화면 진입 시점을 제어합니다. 캔버스·읽기형 보고서의 시각화 위젯은 화면에 가까워질 때 본문을 마운트하여 조회부터 지연하며, `ChartView`는 최초 paint에도 사용합니다. 한 번 활성화한 대시보드 위젯은 상태와 모니터링을 유지합니다. `prism-render-chart` 이벤트로 내보내기 전에 모든 계층을 활성화하고 `data-chart-ready`가 실제 ECharts `finished`를 반영할 때까지 기다립니다. `exportReadiness.ts`와 서버 `report_capture.py`의 계약을 함께 유지하세요.
- `lib/async/sharedRead.ts`는 호출자가 소유한 범위 안에서 **동시에 진행 중인** 읽기만 합칩니다. 완료 응답은 보존하지 않으며 개별 구독 취소는 다른 구독을 취소하지 않습니다. 마지막 구독이 취소되면 원래 요청도 중단합니다. 현재 저장된 분석 결과를 같은 보드의 여러 위젯이 조회할 때 사용하며 보드·공유 여부·권한이 달라지면 인스턴스를 새로 만듭니다. 외부 공유 위젯의 결과 투영은 위젯별 키로 구분합니다.
- `chartRenderKey()`는 외부 제목을 제외한 전체 차트 설정의 안정된 식별자입니다. 제목만 편집하면 옵션을 다시 만들지 않지만 색상·축·향후 추가 설정은 재반영합니다. 조회 식별자인 `chartComputation()`과 역할이 다릅니다.
- `tooltipPointerPolicy.ts`는 비대화형 툴팁이 다음 데이터 클릭을 가로채지 않도록 public tooltip 옵션과 `hideTip` action만 사용합니다. pointerdown capture 단계에서 처리하며 차트 데이터 복제·전체 옵션 재제출은 하지 않습니다. `enterable: true`인 툴팁은 유지하고, 이벤트 해제 함수를 컴포넌트 정리 시 호출하세요.
- `AnalysisProgress`는 실제 작업 상태와 경과 시간을 보여줍니다. 초 단위 타이머는 이 컴포넌트 안에서만 갱신하고, 동일 상태의 폴링으로 전체 분석 설정을 다시 렌더링하지 않습니다. 경과 시간을 완료율이나 잔여 시간 추정으로 표현하지 않습니다.
- 분석 길잡이의 판단 내용은 백엔드 `analytics/guidance/catalog.json` 한 곳에서 관리합니다. `guide()`는 명시적 답변 경로만 해석하며, `scripts/update_analysis_catalog.py`가 같은 그래프를 프런트엔드에 생성합니다. `guidance/guideGraph.ts`는 이동·이전 답변 수정·하위 답변 제거를 담당하는 순수 함수이고 `AnalysisGuide`는 표시와 콜백만 담당합니다. 데이터 수집 설계나 p값을 자동 추론하는 로직을 여기에 추가하지 마세요.
- `ResultReadingGuide`는 방법별 결과를 읽는 순서와 가정을 설명합니다. 계산된 숫자에서 통계적 결론을 생성하지 않으며, 평균 구간·베이지안 구간·정규성·집단 전체 검정은 각각 구분합니다. 실제 결과·사용 행 수·평가 근거는 기존 결과 컴포넌트가 표시합니다.
- `analytics/sample_requirements.py`는 실행 계약에서 도출한 필요 표본 하한을 공유합니다. `analytics/availability.py`는 저장된 컬럼 통계로 97개 방법의 가능 여부와 선택한 방법의 역할별 컬럼 상태만 반환합니다. `datasets/persisted_profile.py`는 권한·데이터 버전·상위 데이터 권한을 유지하면서 프로파일 생성이나 미리보기 보정을 수행하지 않습니다. 불완전한 통계는 `unknown`이며 실행 불가로 취급하지 않습니다.
- `useAnalysisAvailability`는 설정 변경을 지연·취소하고 데이터 버전/통계가 바뀌면 이전 응답을 무효화합니다. `analysisColumnOptions`는 사용할 수 없는 항목도 목록에 남기고 이유를 제공합니다. `ExplainedButton`, `SelectField`의 `disabledReason`, `FeatureSelector`의 `unavailable`은 실행 차단과 키보드로 접근 가능한 사유 안내를 공유합니다. 이 판정은 추천 점수나 실제 입력 사전 검증을 대체하지 않습니다.
- `selectionHighlights.ts`는 시리즈별 raw `dataIndex[]`를 반환합니다. 임의 downsampling이나 시리즈 재정렬을 추가하면 선택 계약도 함께 검증하세요. `relationshipVersionKeys()`는 연결된 중간 데이터셋 버전도 포함해 transitive filter의 오래된 캐시 사용을 방지합니다.

[차트·대시보드 렌더링 점검과 재현](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-rendering-review.md)도 참고하세요.

[성능 점검 원장과 재현 방법](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/performance-review.md)을 참고하세요.
