# 데이터 관리 디자인 개선 검증

2026-11-05 실제 로컬 앱에서 라이트·다크 1440×1000, 모바일 390×844 화면을 점검했습니다. 기존 화면은 갱신/안내 카드 때문에 목록이 아래로 밀리고, 추가 폼을 펼치면 목록을 찾기 어려웠습니다. 모바일 첫 화면에는 목록이 보이지 않았습니다.

## 반영한 흐름

1. 목록·상세: 반복 안내 카드를 제거하고 목록을 우선 배치했습니다. 선택 행만 강조하며 비선택 행은 구분선으로 정리했습니다. 업로드를 주요 동작으로, 내보내기는 보조 동작으로 표시합니다.
2. 등록: 별도 오른쪽 패널에서 연결을 기본 탭으로 제공합니다. 서버 경로 가져오기는 고급 탭입니다. Escape·닫기 버튼·포커스 복귀·입력 변경 시 닫기 확인과 배경 비활성화를 적용했습니다. 서버에 제출한 작업은 패널을 닫아도 유지됩니다.
3. SQL: 데이터셋 명칭과 테스트 안내를 통일하고 테스트/등록을 함께 배치했습니다. 등록 성공 후 생성 데이터셋 확인을 누르면 패널을 닫고 해당 데이터를 선택합니다.
4. 모바일: 목록과 선택 상세를 분리하고 목록 복귀 버튼에서 선택 항목으로 포커스를 돌려줍니다. 가로 넘침이 없는지 확인했습니다.
5. 갱신·기술 정보: 갱신 상세와 이력은 선택한 데이터 안에서 펼칩니다. ID/버전은 기술 정보로 접었습니다. 파일 교체 자동 반영과 정기 예약을 구분합니다.

## 검증

- 백엔드 관련 55 passed: 파일 교체·SQL·관리형 소스 갱신 회귀.
- 프런트엔드 27개 테스트 파일 및 TypeScript/Vite build 통과. 기존 번들 크기 안내는 남습니다.
- Chromium: 목록 위치, 등록 패널 기본 탭, Escape·포커스 복귀, 수정 내용 닫기 확인, 실제 SQL 테스트·등록·생성 데이터 선택, 파일 갱신 상태 문구, 모바일 목록/상세 전환, 가로 넘침 없음, 다크 테마 로딩 완료 후 캡처. pageerror 없음.
- 재현: `tools/data_management_design_browser.py --url http://127.0.0.1:18092 --output /tmp/management-ui` (SQLite 연결과 합성 데이터가 있는 테스트 서버).
- 전체 스크린리더 조합·색 대비 전수 측정·실 외부 DB·Kubernetes 배포는 이번 UI 검증의 범위가 아닙니다.

[목록](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/guide/54-management-light.png)

[모바일 목록](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/guide/56-management-mobile-list.png)

[다크](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/guide/58-management-dark.png)
