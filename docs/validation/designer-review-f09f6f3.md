# 전체 UI 상세 검토와 후속 개선

2026-11-07, 기준 `f09f6f3` 이후 변경을 실제 로컬 서비스와 Chromium에서 검토했습니다. 목적은 기능을 줄이지 않고 탐색·설정·결과 읽기를 쉽게 만드는 것입니다. Product Design audit 방식으로 이번 실행의 화면을 저장·열어 확인하고, 문제를 고친 뒤 다시 촬영했습니다.

## 검토 순서와 판정

| 단계 | 화면·작업 | 판정과 근거 |
| --- | --- | --- |
| 1 | 홈·워크스페이스·메뉴 | 정상. 선택 공간과 보고용 진입 구분. [홈](../images/designer-review-f09f6f3/01-home.png) |
| 2 | 데이터 관리·등록·자료형 | 정상. 원천 태그, 검색·정렬, 등록 패널과 자료형 편집 확인. [관리](../images/designer-review-f09f6f3/02-management.png) |
| 3 | 데이터 탐색·분포·표 | 정상. 행/열 스크롤, 조건과 직접 정렬, 요약·지연 분포 회귀 확인. [탐색](../images/designer-review-f09f6f3/03-explorer.png) |
| 4 | 전처리 그래프·17개 노드 설정·Join·피벗 | 개선 완료. 단순 설정 폭·닫기·필드 간격·체크박스 행 크기 정리. [그래프](../images/designer-review-f09f6f3/04-workflow.png), [작은 설정](../images/designer-review-f09f6f3/11-node-after.png), [Join](../images/designer-review-f09f6f3/12-join-after.png) |
| 5 | 데이터 관계 모델 | 개선 완료. 긴 이름 때문에 오른쪽 목록이 가로로 넘치던 문제 수정. 삭제 버튼 접근 유지. [긴 이름 시험](../images/designer-review-f09f6f3/13-relationships.png) |
| 6 | 차트 빌더·유형 선택·설정 | 기본 배치 정상. 검색·분류·썸네일 선택과 작은 화면의 설정 이동 유지. [빌더](../images/designer-review-f09f6f3/05-chart-builder.png) |
| 7 | 분석 8개 분류·실제 결과·하단 설정 | 개선 완료. 실제 정규성·선형 회귀·Random Forest·ruptures를 실행. 긴 참고 문구는 펼쳐 확인. [정규성](../images/designer-review-f09f6f3/14-normality.png), [회귀](../images/designer-review-f09f6f3/15-regression.png), [변화점](../images/designer-review-f09f6f3/16-change-points.png) |
| 8 | 대시보드 편집·보고·객체 추가 | 개선 완료. 필터 없는 안내 영역 축소. 합성 영업 데이터 2,400행·차트/표 9객체로 확인. [편집](../images/designer-review-f09f6f3/17-dashboard.png), [보고](../images/designer-review-f09f6f3/18-report.png) |
| 9 | AI 패널과 작업 영역 | 개선 완료. 1,100px 이하에서 상하 분할, 넓은 화면은 우측 도킹. [태블릿](../images/designer-review-f09f6f3/07-agent-after.png), [데스크톱](../images/designer-review-f09f6f3/08-agent-desktop.png), [모바일](../images/designer-review-f09f6f3/09-agent-mobile.png) |
| 10 | 개인·관리자 설정 16개·연결 입력 | 개선 완료. 로컬 운영 상태를 바로 표시. 프로필·AI·보고 예약·계정·언어·보존 정책의 화면과 스크롤 확인. [AI 설정](../images/designer-review-f09f6f3/19-model-settings.png), [운영 상태](../images/designer-review-f09f6f3/21-capacity-after.png) |
| 11 | PostgreSQL 실연결 | 통과. 연결 등록부터 SQL 파라미터·전체 추출·원천 변경·갱신·실패 복구까지 [별도 실측](postgres-connector.md) |

## 수정한 문제

| 우선순위 | 관찰된 문제 | 변경 |
| --- | --- | --- |
| P1 | 780px에서 360px AI 도킹과 자산 목록이 본문 폭을 지나치게 줄임 | 1,100px 이하에서는 작업 화면과 AI를 상하 분할. 고정 목록이 아래 AI를 덮지 않도록 높이 제한. 넓은 화면의 우측 도킹·플로팅·별도 창 선택 유지 |
| P2 | 단순 소스 설정도 1,000px 폭이고 위쪽 닫기 동작이 없음 | 일반 노드 최대 720px, Join/Python은 1,000px 유지. × 추가, 설정 영역과 고정 하단 버튼 분리. 첫 입력에 포커스 유지 |
| P2 | 노드 기본 정보 바로 뒤 입력이 붙고 Join 체크박스 행이 과도하게 큼 | 구획 간 여백 추가. 텍스트 입력의 최소 높이 규칙에서 체크박스·라디오 제외 |
| P2 | 긴 관계명 때문에 오른쪽 목록에 가로 스크롤과 잘림 발생 | 유연한 폭과 줄바꿈 적용. 삭제 아이콘이 밀려나지 않도록 처리 |
| P2 | 로컬 운영 상태 화면이 접힌 상자 하나뿐이라 빈 화면처럼 보임 | 제목 표시, 실행 용량을 기본 펼침. 로딩 상태도 전달 |
| P2 | 변화점 등의 결과에 참고 문구가 길게 반복됨 | 첫 2개 설명은 유지하고 나머지는 개수와 함께 ‘분석 참고’로 펼침. 원문 보존 |
| P3 | 필터가 없는데 대시보드 안내가 두 줄짜리 큰 상자로 표시됨 | 여백 축소, 공간이 충분하면 한 줄에 배치. 활성 필터·해제 동작 유지 |

### AI 패널 전후

![수정 전: 태블릿에서 본문이 지나치게 좁아짐](../images/designer-review-f09f6f3/06-agent-before.png)

![수정 후: 같은 780px 폭에서 상하 분할](../images/designer-review-f09f6f3/07-agent-after.png)

### 전처리 설정 전후

![수정 전: 단순 소스 설정도 1,000px](../images/designer-review-f09f6f3/10-node-before.png)

![수정 후: 작은 설정창과 상단 닫기](../images/designer-review-f09f6f3/11-node-after.png)

## 검증과 확인 범위

- 기본 화면 **110장**: 1440/780/390px, 데스크톱 라이트·다크, 16개 설정의 세 크기.
- 상세 조작 **34장**: 자료형·등록·필터·분포·17개 전처리 노드·Join/Pivot·보고·AI.
- 설정 상세 **43장**: 다크 설정·하단 영역·21개 연결 유형 입력. 연결별 URI placeholder와 파일 업로드 구분 확인. PostgreSQL 외 서버에 접속한 것은 아닙니다.
- 대표 분석 4개와 대시보드는 별도 실제 실행·재촬영. 4개 분석이 전체 분석 모델 정확성 검증을 의미하지는 않습니다.
- 프런트엔드 **41개 테스트 파일**, 연결·온라인 소스·조회 백엔드 **51개 테스트**, 프로덕션 빌드 통과.
- 통합 브라우저 **8개 스크립트** 통과. 마지막 포커스 조정은 집중 UI 검사로 추가 확인. 이번 촬영 배치의 JavaScript 오류는 0개입니다.
- 표·조회·분포, 차트 편집/저장, 모바일 보고, 필터·다중 정렬, 설정 이동/포커스, 헤더 선택과 새 레이아웃 검사를 포함합니다.

`tools/designer_layout_acceptance.py`는 단순 CSS 문자열 비교 대신 작업 폭, 패널 경계, 닫기 접근, 첫 입력 포커스, 체크박스 크기, 긴 관계명과 삭제 동작의 가시성, 실제 용량 응답을 검사합니다. `tools/ui_detail_audit.py --methods normality,regression,random_forest_regression,ruptures`로 분석만 집중 촬영할 수도 있습니다.

스크린샷은 라벨·시각적 잘림·계층·상태·스크롤을 판단하는 근거입니다. 전체 WCAG 적합성, 모든 스크린리더, 실제 터치 기기, 모든 확대율을 인증하지 않습니다. 테마 대비 단위 검사는 통과했으나 이미지 배경·차트의 모든 조합을 보장하지 않습니다. AI는 모델 미연결 상태를 확인했으며 실제 외부 모델 추론·도구 실행은 이번 검토에 포함하지 않았습니다. SMTP 발송·공유 사용자 인증·클러스터 운영 부하는 별도 인수 대상입니다.

일부 운영 용량 설명은 번역이 없어 영어 fallback으로 표시됩니다. 날짜·범주가 많은 차트의 라벨은 사용자 설정과 데이터 길이에 따라 추가 조정이 필요할 수 있습니다. 모바일 자유 캔버스의 축소 화면은 배치 편집용이며 보고용 읽기 모드를 구분해 사용합니다.

## 전체 촬영 묶음

주요 원본은 위 링크로, 전체 화면 조합은 아래 contact sheet로 보관합니다. contact sheet는 같은 실행에서 저장한 원본의 축소 모음입니다. 재촬영 전후의 데이터셋 수·현재 선택·스크롤 위치는 다를 수 있습니다. 분석 결과 캡처는 결과 영역을 스크롤해 촬영했습니다.

overview: [1](../images/designer-review-f09f6f3/contact-overview-contact-01.png) · [2](../images/designer-review-f09f6f3/contact-overview-contact-02.png) · [3](../images/designer-review-f09f6f3/contact-overview-contact-03.png) · [4](../images/designer-review-f09f6f3/contact-overview-contact-04.png) · [5](../images/designer-review-f09f6f3/contact-overview-contact-05.png) · [6](../images/designer-review-f09f6f3/contact-overview-contact-06.png) · [7](../images/designer-review-f09f6f3/contact-overview-contact-07.png) · [8](../images/designer-review-f09f6f3/contact-overview-contact-08.png) · [9](../images/designer-review-f09f6f3/contact-overview-contact-09.png) · [10](../images/designer-review-f09f6f3/contact-overview-contact-10.png) · [11](../images/designer-review-f09f6f3/contact-overview-contact-11.png) · [12](../images/designer-review-f09f6f3/contact-overview-contact-12.png) · [13](../images/designer-review-f09f6f3/contact-overview-contact-13.png)

detail: [1](../images/designer-review-f09f6f3/contact-detail-contact-01.png) · [2](../images/designer-review-f09f6f3/contact-detail-contact-02.png) · [3](../images/designer-review-f09f6f3/contact-detail-contact-03.png) · [4](../images/designer-review-f09f6f3/contact-detail-contact-04.png) · [5](../images/designer-review-f09f6f3/contact-detail-contact-05.png) · [6](../images/designer-review-f09f6f3/contact-detail-contact-06.png)

settings: [1](../images/designer-review-f09f6f3/contact-settings-contact-01.png) · [2](../images/designer-review-f09f6f3/contact-settings-contact-02.png) · [3](../images/designer-review-f09f6f3/contact-settings-contact-03.png) · [4](../images/designer-review-f09f6f3/contact-settings-contact-04.png) · [5](../images/designer-review-f09f6f3/contact-settings-contact-05.png) · [6](../images/designer-review-f09f6f3/contact-settings-contact-06.png) · [7](../images/designer-review-f09f6f3/contact-settings-contact-07.png) · [8](../images/designer-review-f09f6f3/contact-settings-contact-08.png)

[촬영 배치·검증 결과·이미지 해시](../images/designer-review-f09f6f3/manifest.json)를 함께 보관합니다.
