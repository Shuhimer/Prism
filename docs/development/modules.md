# 소스 구조와 모듈 경계

[개발 가이드](README.md)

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

## 컬럼 분포와 보고 레이아웃

`features/datasets/distributionPool.ts`는 UI 범위의 요청 동시성·LRU·취소를, `useDistributions`는 실제 API와 React 생명주기를, `DistributionColumnList`는 가상 목록과 미니 분포를 담당합니다. 캐시는 워크스페이스·데이터 버전·조회 방식·N별로 분리합니다. `distribution.ts`의 기본 조회 정책은 10만 행 이하 전체, 초과 시 무작위 10,000행입니다. 백엔드 `features/datasets/distributions.py`는 API 기본 `auto`도 실제 행 수로 판정하고 Polars 집계·중복 없는 표본·처음/마지막 N행을 실행합니다. 전체 행을 Python/브라우저로 수집하지 않고 구간/범주 집계 결과만 반환합니다. 전체 범주 집계의 자원은 고유값 수에 따라 증가합니다. 로컬의 전체/무작위/마지막·가상 데이터 조회와 클러스터 조회는 기존 distribution 작업 큐를 사용합니다.

`features/dashboards/ReportView.tsx`는 보고 시 보기 선택과 읽기 렌더링을 담당합니다. `canvasLayout.readingOrder`는 저장 객체를 수정하지 않는 조회 투영이며 실제 위젯·필터·권한 렌더러는 `Dashboard`에서 공유합니다. `Builder.actionsTarget`은 편집창 하단으로 저장 컨트롤을 이동하되 같은 계산 상태를 사용합니다. [검증·재현](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/exploration-reporting.md)을 참고하세요.

### 탐색·설정 후속 UX

`features/datasets/distribution.ts`는 자료형 분류·검색·원래 순번 보존과 조회 분모 기반 결측률을 계산합니다. 기존 가상 범위·요청 풀을 재사용하고, 필터 변경으로 선택 컬럼을 바꾸지 않습니다. 명시적 선택 이동은 필터를 초기화하고 해당 카드에 스크롤·포커스를 복원합니다.

`features/charts/BuilderSectionNavigation.tsx`는 950px 이하 차트 빌더의 본문 두 영역 이동을 맡습니다. DOM을 숨기거나 차트를 재생성하지 않으며, 고유 영역 ID와 포커스를 함께 이동합니다. 팝업 편집에서는 노출하지 않습니다. `features/analytics/MethodGuidance.tsx`는 서버 feature policy의 짧은 요약과 기존 도움말을 묶습니다. 분석 API와 Agent의 입력 정책·식별자·실행 전 검증은 유지합니다. [화면과 실행 증거](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/ux-remaining-candidates.md)를 참고하세요.

## 모듈·컴포넌트 재사용

[재사용 경계와 표 모듈 계약](reusable-components.md)에서 순수 규칙, controlled UI, 서비스 어댑터의 역할과 다른 프로젝트로 가져갈 때 필요한 의존성을 확인합니다.

설정 공용 변경 잠금은 `features/settings/useExclusiveAction.ts`에 있습니다. 폴링/목록의 `loading`과 변경 작업의 `pending`을 분리하고, 서버 변경에는 기존 revision과 권한 검사를 유지하세요. Join/Pivot의 실행 전 검사는 `features/modeling/validation.ts`, 서버의 중복 키 거절은 `JoinSpec`이 소유합니다.

## 작업 공간 진입점

React named import를 사용하는 모듈은 모든 import 뒤에서 최상위 `lazy()` 화면을 선언합니다. Vite 개발 서버의 CommonJS interop은 named binding을 import 위치에서 초기화하므로 일반 ESM import hoisting에 의존하면 안 됩니다. [실제 개발 서버 진입 회귀](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/home-workspace-dev-fix.md)를 함께 검증합니다.
