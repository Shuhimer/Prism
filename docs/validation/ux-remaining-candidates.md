# 남은 UX 개선 후보: 탐색·설정 이동·설명

기준 커밋 `7408107` 이후 남은 사용성 후보를 구현했습니다. 이미 반영한 분포 목록·차트 편집 팝업·모바일 보고 읽기 보기를 다시 구현하지 않고, 탐색 복구·작은 화면 이동·설명 우선순위를 보완했습니다. 아래 화면은 합성 600행·26컬럼의 실제 Chromium 실행이며 [촬영 명세](../images/ux-remaining-candidates/capture.json)에 소스 해시와 검사 결과를 남겼습니다.

## 1. 분포 탐색 — 유형·결측률·선택 위치

기존 카드는 조회 범위만 표시하여 결측이 많은 컬럼을 구별하거나 자료형별로 훑기 어려웠습니다.

![개선 후: 순번·유형·결측률·선택 체크](../images/ux-remaining-candidates/01-distribution-light.png)

- **정상:** 수치·문자/범주·날짜/시간·기타 필터를 검색과 함께 사용합니다. 원래 순서와 순번을 유지합니다. 선택 체크와 `aria-pressed`를 함께 제공합니다.
- **정상:** 결측률은 실제 분포 조회 행 수가 분모입니다. 600행 중 300개 결측의 50%를 확인했습니다. 표본 조회 시 전체 데이터 결측률로 표기하지 않습니다.
- **정상:** 필터로 선택을 가려도 상세는 유지합니다. 선택 컬럼 이동은 필터를 지우고 먼 카드의 스크롤·키보드 포커스를 복원합니다. 복귀한 카드가 페이지 아래에 가려지지 않도록 실제 화면 내 노출·클릭 가능성도 검사합니다. 검색 실패는 필터 초기화로 복구합니다.
- **유지:** 가상 목록, 낮은 요청 동시성, 버전·조회 기준별 캐시와 10만 행 경계의 기본 조회 정책을 사용합니다. 날짜 필터는 현재 자료형을 분류하며 문자형 날짜를 자동 변환하는 기능은 아닙니다. 날짜 컬럼 분포는 기존 범주 요약을 유지합니다.

![날짜·시간 유형으로 좁혀도 기존 상세 유지](../images/ux-remaining-candidates/02-temporal-filter.png)

## 2. 분석 설정 — 짧은 입력 규칙과 자세한 도움말

기존에는 방법 설명과 긴 컬럼 입력 계약이 설정 상단에 함께 반복됐습니다. [개선 전](../images/ux-remaining-candidates/before-02-analysis.png).

![짧은 분석 입력 조건](../images/ux-remaining-candidates/04-analysis-short.png)

- **정상:** 전체 컬럼 가능·컬럼별 분석·대응 2개·측정/순서 분리·기간/사건·공동 분석을 서버 정책에 맞는 짧은 조건으로 표시합니다.
- **정상:** 자세한 계약·이론·공식 링크는 기존 도움말에 유지합니다. 분류·생존·시계열·연관 규칙 및 입력 계약의 한국어를 보강했습니다. 미번역은 영어 fallback입니다.
- **유지:** 실행 전 오류·주의사항, 처리 범위, 하이퍼파라미터, 실제 분석 로직과 Agent 정책은 바꾸지 않았습니다. 도움말은 키보드로 열 수 있는 기본 `details`입니다.

![입력 계약과 참고 문서는 도움말에 유지](../images/ux-remaining-candidates/05-analysis-help.png)

## 3. 모바일·태블릿 차트 빌더 — 설정과 미리보기 이동

기존에는 설정에서 미리보기로 돌아갈 때 긴 본문 스크롤이 필요했습니다. [개선 전](../images/ux-remaining-candidates/before-03-builder-mobile.png).

![한 번 클릭해 같은 차트 미리보기로 복귀](../images/ux-remaining-candidates/07-mobile-preview.png)

- **정상:** 950px 이하에서는 이동 버튼을 유지하고 390px·780px에서 설정 제목과 미리보기가 앱 메뉴에 가려지지 않게 이동합니다. 1440px에서는 이동 영역을 숨깁니다.
- **정상:** 실제 DOM 차트가 영역 이동으로 재생성되지 않는 것을 검사했습니다. 제목을 수정하면 기존 자동 차트 재계산은 그대로 동작하며, 이후 이동은 새 결과와 입력을 유지합니다.
- **접근성:** 두 버튼은 목적지를 표시하는 `aria-controls`를 사용하고 이동한 영역으로 포커스도 옮깁니다. 이동은 애니메이션 없이 수행합니다. 영역을 숨기는 탭이 아니므로 `tab` 역할을 사용하지 않습니다.
- **유지:** 본문 스크롤·데스크톱 배치·편집 팝업의 고정 저장/닫기 기능을 사용합니다.

![태블릿의 설정 이동](../images/ux-remaining-candidates/09-tablet-settings.png)

## 검증과 범위

- 프런트엔드 38개 테스트 파일 통과: 필터의 원래 순서·객체·순번 보존, 자료형 분류, 빈 결과와 결측 분모·0/빈 값 포함.
- 프로덕션 빌드·12개 언어 계약·Agent 계약 확인. 기존 큰 청크 경고는 유지됩니다.
- 새 브라우저: 유형 필터·빈 검색 복구·먼 선택 위치 복원·방향키 선택, 도움말의 내용 유지, 라이트·다크, 390/780/1440px 이동과 차트 DOM 유지. JavaScript 오류·가로 넘침 없음.
- 기존 312컬럼 지연 조회·재시도, 편집창 3개 크기, 모바일 보고 필터와 저장 배치 보존 검증도 재실행했습니다.
- 스크린리더·실물 터치·다른 브라우저·외부 모델/DB·운영 부하는 이번 검증 범위 밖입니다. 전체 서비스 접근성 적합성을 인증하는 결과는 아닙니다.

```bash
npm --prefix frontend test
npm --prefix frontend run build
# 별도 터미널: 비어 있는 임시 경로에서 시작
DATA_VIZ_MODE=local DATA_VIZ_DATA_DIR=/tmp/prism-remaining-ux PRISM_STATIC_DIR="$PWD/frontend/dist" POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18130
# 같은 임시 API에 순서대로 실행
.venv/bin/python tools/ux_remaining_candidates_browser.py --url http://127.0.0.1:18130 --output /tmp/prism-remaining-captures
.venv/bin/python tools/ux_candidates_browser.py --url http://127.0.0.1:18130 --output /tmp/prism-remaining-regressions
node scripts/extract-i18n.mjs --check
node scripts/check-locales.mjs
python tools/generate_agent_contract.py --check
```
