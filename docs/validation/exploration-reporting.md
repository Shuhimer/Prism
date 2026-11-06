# 분포 탐색·편집·보고 후속 검증

2026-11-06의 [기능별 UI 감사](ui-detail-audit.md)에서 남긴 개선 후보를 구현했습니다. 새 의존성이나 운영 환경변수는 추가하지 않았습니다. [현재 사용자 화면](../product/exploration-reporting.md)과 [촬영 명세](../images/exploration-reporting/capture.json)를 함께 확인합니다.

## 구현 경계

- **컬럼 탐색:** 원래 순서·검색·가상 목록·보이는 항목의 미니 분포·선택한 상세. 같은 결과를 공유하는 컴포넌트 범위 캐시(최대 80개), 동시 요청 3개, 짧은 스크롤 지연, 클라이언트 취소·늦은 완료 억제·명시적 재시도를 적용합니다. 워크스페이스·데이터셋·버전이 바뀌면 캐시를 교체합니다. 버전 갱신 시 남아 있는 컬럼 선택은 유지합니다. 이미 서버에 제출된 작업의 종료는 백엔드 정책에 따릅니다.
- **차트 편집:** 한 개의 내용 스크롤, 데스크톱 미리보기 고정, 별도의 저장 하단 영역, 앱 상단 메뉴를 덮는 모달 계층. 기존 위젯을 편집할 때 대상 대시보드 선택·미배치 안내를 반복하지 않습니다.
- **보고:** 좁은 화면의 기본 읽기 보기·수동 캔버스 전환·데스크톱 읽기 선택·적용 필터 고정. 동일한 렌더러·조건·권한을 공유하고 저장 배치를 수정하지 않습니다. 장식 배경과 겹침은 캔버스에서 보존합니다.
- **용어:** 분류 목표·기간·사건 컬럼과 자주 보이는 모델 설명의 한국어를 보강했습니다. 모델 식별자·사용자 컬럼명은 바꾸지 않습니다. 미번역은 영어 fallback을 사용합니다.

## 실제 확인

| 검사 | 결과 |
| --- | --- |
| 합성 2,400행·312컬럼 브라우저 | 처음 6개 컬럼만 요청, 선택한 미리보기·상세의 중복 요청 없음. 마지막 컬럼 접근·검색·오류 재시도·모바일 목록 복귀 확인. |
| 조회 기준 UI | 실제 100,000/100,001행으로 기본값 경계 확인. 무작위 500행, 처음/마지막 25행, N=200,000의 전체 행 대체, 전체 행 수동 전환, 390px 가로 넘침 없음. [캡처](../images/distribution-scope/capture.json). |
| 편집창 | 1600×1050, 1440×650, 390×844에서 저장 버튼 접근, 실제 닫기 버튼 hit test, 데스크톱 하단 스크롤 중 미리보기 표시, 변경 제목의 서버 저장 확인. |
| 모바일 보고 | 배치 12개 중 배경을 제외한 11개 객체. 읽기/캔버스 전환, 390px 가로 넘침 없음, 실제 선택으로 2,400 → 800행, 표의 총 행 수 800 확인. 보기 전환 뒤 저장 객체·리비전 동일. |
| 읽기 보기 내보내기 | 작업 화면의 보고 보기에서 실제 PNG 다운로드, 1532×4999 이미지 생성과 전체 위젯 표시 확인. |
| 프런트 단위 검사 | 38개 테스트 파일·186개 테스트 통과. 요청 동시성·캐시 재사용·오류 재시도·지연 응답 억제·정리, 10,000컬럼 가상 범위, 비파괴 읽기 순서 포함. |
| 분포 API 회귀 | 27 passed. 10만 행 경계, 4가지 조회 방식, 표본 재현·컬럼 간 동일 행, N 초과, 전체 집계·결측·오류·권한·작업 큐 확인. |
| 기존 차트 브라우저 | 34종 API·렌더링, 시간축 편집 저장, 라이트·다크 확인 통과. |
| 기존 분석 브라우저 | 분류·튜닝·다변수 시뮬레이션·확률 곡면·대시보드 저장·재조회 통과. 현행 번역·상태 문구·선택한 메뉴 위치에 맞게 도구의 오래된 locator도 수정. |
| 타입·빌드·언어 | 프로덕션 빌드와 언어 계약 확인. 기존 큰 번들 경고는 남아 있음. |

합성 브라우저의 최초 요청 수는 해당 viewport의 측정값으로 고정 SLA가 아닙니다. 조회 기본값은 10만 행 이하 전체, 초과 시 무작위 10,000행입니다. 표본이나 처음/마지막 N행은 모집단 분포와 차이가 있을 수 있습니다. 실제 휴대기기 터치·스크린리더, 운영 Kubernetes 부하, 외부 DB·AI 서비스 품질은 이번 검사에 포함하지 않았습니다.

## 재현

개발 의존성, 현재 프런트 빌드, Chromium이 필요합니다. 빈 임시 데이터 경로의 로컬 API에만 실행하세요. 브라우저 도구는 합성 데이터와 테스트 대시보드를 생성합니다.

```bash
npm --prefix frontend test
npm --prefix frontend run build
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/data/test_distributions.py -q
DATA_VIZ_MODE=local DATA_VIZ_DATA_DIR=/tmp/prism-viewing-data PRISM_STATIC_DIR="$PWD/frontend/dist" POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18120
# 별도 터미널
.venv/bin/python tools/distribution_scope_browser.py --url http://127.0.0.1:18120 --output /tmp/prism-distribution-scope-ui
.venv/bin/python tools/ux_candidates_browser.py --url http://127.0.0.1:18120 --output /tmp/prism-viewing-ui
.venv/bin/python tools/charts_acceptance.py --output /tmp/prism-viewing-charts
.venv/bin/python tools/analytics_acceptance.py --surface --navigation --output /tmp/prism-viewing-analytics
node scripts/extract-i18n.mjs --check
node scripts/check-locales.mjs
```
