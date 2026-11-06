# 전체 UI 사용성 재점검 및 개선

주요 화면을 1440×1000, 780×1000, 390×1000에서 실제 Chromium으로 다시 촬영하고 상호작용을 확인했다. 수정 전·후 각각 110개 화면 상태에서 JavaScript 오류와 viewport 가로 넘침은 0이었다. 2,400행 합성 데이터와 차트·테이블 9개 대시보드를 사용했다. 재촬영으로 같은 이름의 독립 데이터셋이 두 개 보인다.

[수정 전 측정](../images/ux-detail-followup/before-metrics.json) · [수정 후 측정](../images/ux-detail-followup/after-metrics.json)

## 화면별 흐름과 판단

| 단계 | 화면 | 판단·확인 범위 | 화면 |
| --- | --- | --- | --- |
| 1 | 홈·워크스페이스 | 작업 공간과 대시보드 진입을 구분한다. 로컬 데이터의 기본 흐름 확인 | [홈](../images/ux-detail-followup/home.png) |
| 2 | 데이터 관리 | 원천/생성 태그, 목록·상세 분리, 모바일 목록 흐름 유지. 모든 삭제·외부 연결 조합의 재검증은 아님 | [관리](../images/ux-detail-followup/management.png) |
| 3 | 데이터 탐색 | 가상 표와 네 개 탭 전환 확인. 키보드 방향키·끝/처음 이동 통과. 전체 컬럼 분포를 훑는 UX는 후속 개선 과제로 남음 | [탐색](../images/ux-detail-followup/explorer.png) |
| 4 | 데이터 전처리 | 태블릿 팔레트·캔버스 겹침 없음. 노드 키보드 추가·선택·이동 검증 | [전처리](../images/ux-detail-followup/preparation-tablet.png) |
| 5 | 데이터 관계 모델 | 기본 빈 상태와 진입 동작, 반응형 배치 확인. 모든 관계 생성·필터 전파 조합은 이번 실행 범위 밖 | [관계](../images/ux-detail-followup/relationships.png) |
| 6 | 차트 빌더 | 날짜 축 가독성과 긴 표의 스크롤 개선. 갤러리·미리보기 배치는 유지 | [개선 후](../images/ux-detail-followup/after-date-labels.png) |
| 7 | 분석 8개 카테고리 | 모델 선택·컬럼 설정·실행 전 안내와 모바일 설정 우선 배치 확인. 이번 UI 점검에서 모든 알고리즘을 다시 실행하지는 않음 | [모바일 분석](../images/ux-detail-followup/analysis-mobile.png) |
| 8 | 분석 이력 | 비어 있는 상태의 다음 작업 안내 확인. 저장된 실행의 모든 복원 조합은 미검증 | [이력](../images/ux-detail-followup/history.png) |
| 9 | 대시보드 | 9개 객체, 가로폭 맞춤, AI 열기/닫기 리사이즈, 수동 줌 유지 확인. 작은 화면의 복잡한 보고서 가독성은 추가 과제 | [대시보드](../images/ux-detail-followup/dashboard-dark.png) |
| 10 | AI 패널 | 미설정 시 직접 연결 동작 추가. 모델 설정을 공통 설정 안에서 열도록 통일. 실제 외부 모델 품질은 미검증 | [개선 후](../images/ux-detail-followup/after-ai-empty.png) |
| 11 | 개인 설정 | 닫기·Escape·새로고침 시 미저장 프로필/화면 설정 보호 추가. 계속 편집/버리기 동작과 복원 검증 | [선택 창](../images/ux-detail-followup/settings-discard.png) |
| 12 | 설정 전체 16개 탭 | 메뉴·본문·모바일 배치 확인. SMTP·실제 DB·IdP 연결 성공을 의미하지 않음 | 전체 상태는 측정 JSON 참고 |

## 확인된 문제와 반영한 수정

### 저장하지 않은 설정이 조용히 사라짐

프로필 표시 이름을 바꾸고 닫은 뒤 다시 열어 변경이 사라지는 것을 실제 재현했다. 닫기와 새로고침에 계속 편집/변경 버리기 선택을 추가했다. Escape는 편집을 유지하며, 저장 중에는 닫기를 차단한다. 선택 창이 떠 있는 동안 아래 설정은 inert 상태로 두고 포커스를 분리한다. 이 보호는 프로필·화면 설정에 적용되며 모든 개별 연결·모델 양식의 변경 감지를 보장하지 않는다.

![미저장 설정 보호](../images/ux-detail-followup/settings-discard.png)

### AI 미설정에서 다음 행동이 불명확함

안내문만 있던 상태에 AI 모델 설정 버튼을 추가했다. 에이전트의 모델 설정 경로도 별도 빠른 창 대신 공통 설정의 AI 모델 메뉴로 연결해 같은 기능의 서로 다른 진입 화면을 줄였다. 모델 등록·정책·권한은 기존 서버 로직을 사용한다.

![AI 개선 전](../images/ux-detail-followup/before-ai-empty.png)

![AI 개선 후](../images/ux-detail-followup/after-ai-empty.png)

### 날짜 축의 정보 밀도

월별 데이터의 축에 자정 `00:00:00.000`까지 반복되어 날짜를 읽기 어려웠다. 날짜만 필요한 자정 레이블은 날짜로, 실제 시간이 있는 값은 필요한 시·분·초·밀리초로 표시한다. 시간대가 적용된 값의 시각과 상세 툴팁은 유지한다. 날짜 데이터를 문자형으로 바꾸거나 집계 조건을 변경하지 않았다.

![날짜 축 개선 전](../images/ux-detail-followup/before-date-labels.png)

![날짜 축 개선 후](../images/ux-detail-followup/after-date-labels.png)

### 짧은 화면과 펼친 표에서 차트 고정 배치

차트 본문 고정은 충분한 높이의 데스크톱이며 원본 표를 접어 둔 경우에만 사용한다. 높이 600px 또는 원본 표를 펼치면 자연스러운 문서 스크롤로 전환한다. 고정 레이아웃이 긴 표와 경쟁하는 상황을 줄였다.

## 검증과 제한

- `tools/ui_layout_browser.py`: 수정 전·후 각 110개 상태, 가로 넘침·페이지 오류 0.
- `tools/ux_detail_recovery_browser.py`: 편집 유지·버리기·Escape·새로고침, 공통 AI 설정 열기, 펼친 원본 표·짧은 화면 배치 통과.
- `tools/ui_layout_interactions_browser.py`: 대시보드 가로폭 맞춤·AI 패널 리사이즈·수동 줌 보존·그래프 배율/배치·탐색 탭 통과.
- `tools/keyboard_accessibility_browser.py`: 표 이동과 노드 조작 통과.
- 프런트엔드 테스트 35개 및 빌드 통과. 날짜 레이블의 자정·시간대·실제 초/밀리초 보존 회귀 검사 포함. 기존 500KB 초과 청크 경고는 남는다.
- 스크린리더 실제 낭독, 모든 브라우저·언어, 모든 오류/권한 상태와 실제 외부 서비스는 이번 결과만으로 보장하지 않는다. 주요 메뉴와 지정한 상호작용의 점검이며 UI 전체의 모든 상태를 검사했다는 의미는 아니다.

재현 도구는 격리된 API에서 합성 데이터를 생성하므로 운영 서비스에서 실행하지 않는다. 캡처의 실제 서버·데이터 디렉터리는 실행 후 정리했다.
