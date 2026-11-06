# UI/UX 재검토와 개선 — 6c7a47d 이후

2026-11-06, 임시 로컬 서비스의 실제 화면을 먼저 촬영하고 수정했습니다. 기능을 줄이기보다 **현재 작업의 위치, 기본 설정과 선택 설정, 계산 의미, 실행 가능 상태**를 명확히 하는 데 집중했습니다. 기존 라이트·다크 테마 토큰을 유지했습니다.

기본 화면·분석 8개 분야·설정 16개 항목을 데스크톱 1440px, 태블릿 780px, 모바일 390px에서 확인했습니다. 수정 전후 각각 **110개 화면 상태**를 촬영했고 별도로 문제 재현과 실제 저장·갱신·이전 흐름을 검사했습니다. 대표 이미지 18개와 [촬영 환경·파일 해시](../images/ux-review-6c7a47d/capture.json)를 보관했습니다. 대시보드는 합성 영업 데이터 2,400행과 **차트 8개·테이블 1개**를 배치했습니다. 빈 캔버스와 빈 분석 결과는 각각 초기 상태의 검토 자료입니다.

## 확인한 문제와 수정

| 우선순위 | 근거와 사용자 영향 | 반영 |
| --- | --- | --- |
| 높음 | 긴 차트 설정 끝에서 분석 메뉴로 이동하면 제목이 화면 위로 사라짐. 재현 시 scrollY 773 → 418, 제목 y=-279 | 메뉴 전환 후 문서 맨 위와 main 포커스로 이동. 차트 초안은 유지 |
| 높음 | 고유값 지표 상세가 `SUM(region)`으로 표시되어 실제 계산과 혼동 | `COUNT DISTINCT(region)` 및 `SUM(revenue) ÷ SUM(cost)`로 저장 계산을 정확히 표시 |
| 높음 | 지표 편집에 설명·단위·행 고유키·필터가 기본 입력과 함께 펼쳐져 저장까지 길게 스크롤 | 필수 입력과 계산식은 바로 표시, 선택 설정은 묶어서 펼침. 조인처럼 행 고유키가 필요한 경우에는 열어 둠 |
| 높음 | 비율에서 문자형 컬럼을 합계로 지정하거나 분모를 빠뜨린 상태를 저장 후에야 발견 | 가능한 컬럼만 제시하고, 잘못된 설정은 저장 전 설명 및 비활성화. 고유값 수에서는 불필요한 집계 선택 제거 |
| 중간 | 자동 갱신 설정과 소유권 이전 설정이 데이터셋 이름·SMTP 화면 제목보다 먼저 나옴 | 데이터셋 이름 다음, SMTP 설정 다음에 각각 배치. 공통 아이콘·경계·간격·반응형 입력 배치 적용 |
| 중간 | 소유자 변경에도 기존 수신자 동의·발송 재개 선택이 남아 의도와 다른 이전 가능 | 소유자·스케줄·검색 변경 시 동의와 재개 선택 초기화. 수신자 강조, 로딩·빈 검색·오류 구분 |
| 중간 | 갱신형 전처리 데이터가 원천 데이터로 분류됨 | 생성 데이터 태그와 즉시 원천 계보를 표시. 계보에는 접근 가능한 원천 이름만 포함 |
| 중간 | 결과 없는 분석 화면에서 다음 동작이 설명 문장에만 있음 | **분석 설정으로 이동** 버튼으로 설정 영역에 스크롤·포커스 이동 |
| 낮음 | 테이블 본문 11px, 일부 공통 문자 버튼의 조작 높이 약 21.5px | 테이블 본문·헤더 기본 12px, 공통 문자 버튼 기본 최소 높이 28px로 보강. 가상 행 높이 32px 유지 |

### 재현 근거

[![이전: 분석 유형과 제목이 화면 밖에 남는 메뉴 전환](../images/ux-review-6c7a47d/before-navigation.png)](../images/ux-review-6c7a47d/before-navigation.png)

[![이전: 고유값 수가 SUM으로 표시됨](../images/ux-review-6c7a47d/before-distinct-label.png)](../images/ux-review-6c7a47d/before-distinct-label.png)

## 화면 순서와 점검 결과

| 단계 | 화면 | 상태와 확인 범위 |
| --- | --- | --- |
| 1 | 홈 | 워크스페이스·대시보드 진입 배치 확인 |
| 2 | 데이터 관리 | 이름·원천/생성 태그·계보·갱신 설정 순서 개선, 실제 갱신형 데이터 생성 확인 |
| 3 | 데이터 탐색 | 표 가독성 개선, 가상 스크롤·분포 표본·컬럼 지연 조회 회귀 통과 |
| 4 | 데이터 전처리 | 초기 노드 캔버스와 모바일 배치 확인, GUI 레시피 실행은 실제 API로 확인 |
| 5 | 데이터 관계 모델 | 초기 캔버스·도구 배치 확인. 이번에는 연결 그래프 전체 조작을 재실행하지 않음 |
| 6 | 차트 빌더 | 선택형 지표 설정·계산식 개선, 실제 고유값/비율 저장·버전 적용 확인 |
| 7 | 분석 | 8개 분야 배치 확인, 메뉴 전환·설정 이동·초안 보존 확인 |
| 8 | 대시보드 | 9객체 배치와 라이트·다크 확인. 기존 브라우저 gate에서 실제 연동 필터·차트 수정·보고 보기 회귀 통과 |
| 9 | 개인·관리 설정 | 16개 항목·모바일 배치 확인. 소유권 이전의 확인 상태 초기화와 실제 예약 API 상태 변경 확인 |
| 10 | AI 에이전트 | 우측 패널·설정 진입·미연결 안내 배치 확인. 외부 모델 응답은 미검증 |

### 1. 홈

![홈의 워크스페이스와 대시보드 진입](../images/ux-review-6c7a47d/01-home-dark.png)

### 2. 데이터 관리

![이름과 원천/생성 분류 뒤에 배치한 자동 갱신 설정](../images/ux-review-6c7a47d/02-data-management.png)

### 3. 데이터 탐색

![스크롤과 컬럼 헤더 조작을 유지한 데이터 표](../images/ux-review-6c7a47d/03-data-explorer-dark.png)

### 4. 전처리

![소스 노드와 기능 목록의 초기 화면](../images/ux-review-6c7a47d/04-preparation-dark.png)

### 5. 데이터 관계

![데이터 관계 모델 초기 화면](../images/ux-review-6c7a47d/05-relationships.png)

### 6. 차트 빌더

![차트 미리보기와 설정](../images/ux-review-6c7a47d/06-chart-builder.png)

![분자와 분모, 계산식과 선택 설정을 분리한 지표 편집](../images/ux-review-6c7a47d/11-metric-ratio.png)

### 7. 분석

![제목·분석 선택이 보이는 위치로 전환하고 설정 이동 버튼 제공](../images/ux-review-6c7a47d/07-analysis.png)

### 8. 대시보드

![라이트 테마의 9객체 대시보드](../images/ux-review-6c7a47d/08-dashboard-light.png)

![다크 테마의 9객체 대시보드](../images/ux-review-6c7a47d/08-dashboard-dark.png)

### 9. 개인·관리 설정

![설정 안의 AI 모델 등록 폼](../images/ux-review-6c7a47d/09-settings-models.png)

![수신자와 확인 절차를 묶은 소유권 이전](../images/ux-review-6c7a47d/13-report-ownership-dark.png)

![한 열로 재배치한 모바일 소유권 이전](../images/ux-review-6c7a47d/13-report-ownership-mobile.png)

### 10. Agent 패널

![작업 화면 옆의 에이전트와 미연결 안내](../images/ux-review-6c7a47d/10-agent.png)

## 검증과 재현

- 프런트엔드: 39개 테스트 파일 통과, TypeScript 검사·프로덕션 빌드 성공.
- 관련 백엔드: 43 passed, 3 skipped. skip은 별도 활성화가 필요한 메일 화면 캡처이며 통과에 포함하지 않았습니다.
- `ui_layout_browser.py`: 수정 후 110개 상태에서 루트 가로 넘침 0, 페이지 JavaScript 오류 0. 배경에 가려진 요소 좌표는 실제 화면 넘침과 구분했습니다.
- `service_ux_acceptance.py`: 실제 고유값·비율 지표 저장, 잘못된 설정의 사전 안내, 초안 보존, 전처리 실행·갱신형 생성·분류/계보, 동의 상태 초기화, 기본 정지 상태의 스케줄 이전, 모바일 배치를 확인했습니다.
- 기존 지표 UI 회귀: 명시적 버전 적용·수정·사용 위치·잘못된 버전 fallback 방지·삭제 경고 확인. 이 검사는 지표 응답을 fixture로 제공합니다.
- `ux_release_acceptance.py`에 새 검사를 포함했습니다. 기존 분포 범위·312컬럼 지연 조회·차트 저장·연동·보고 읽기·자료형 UI 검사와 함께 CI에서 실행합니다.

```bash
npm test --prefix frontend
npm run build --prefix frontend
PYTHONPATH=backend .venv/bin/python -m pytest \
  backend/tests/data/test_dataset_catalog.py backend/tests/data/test_renewable_preparation.py \
  backend/tests/metrics/test_metric_catalog.py backend/tests/dashboard/test_report_delivery.py -q
PRISM_CHROMIUM_PATH=/usr/bin/chromium PYTHONPATH=backend \
  .venv/bin/python tools/ux_release_acceptance.py
```

시스템 Chromium 경로가 다르면 `PRISM_CHROMIUM_PATH`를 바꾸거나 Playwright Chromium을 설치하세요. 전체 화면 촬영은 임시 로컬 API를 실행한 뒤 `tools/ui_layout_browser.py --url http://127.0.0.1:PORT --output /tmp/prism-layout`로 재현합니다. 실제 저장과 계정 상태를 다루므로 운영 주소가 아닌 테스트 환경을 사용합니다.

## 접근성과 검증 한계

메뉴 전환과 분석 설정 이동의 키보드 포커스, 입력 이름과 설명의 연결, 오류·로딩·결과 상태의 구분을 보강했습니다. 실제 스크린리더·모든 브라우저·모든 화면의 대비 비율을 검증한 것은 아니며 WCAG 전체 적합성을 선언하지 않습니다.

외부 DB·IdP·실제 SMTP·AI 제공자 호출은 이번 UI 검토 범위에 없습니다. 소유자 변경 동의 검사는 드롭다운에 후보 두 개를 주입했고, 실제 이전 API 검사는 기존 로컬 소유자로 수행했습니다. 서로 다른 실제 계정 사이의 운영 권한 인수를 대신하지 않습니다. 갱신 설정 UI는 로컬·클러스터에서 동일하게 노출하지만 이번 실제 워크플로 실행은 로컬 모드입니다. 운영 배포는 수행하지 않았습니다.
