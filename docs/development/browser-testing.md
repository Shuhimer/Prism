# 브라우저로 기능 검증하기

검사 도구에 따라 필요한 로컬 서비스와 입력이 다릅니다. [개발 가이드](README.md)

## UI 배치 회귀 검사

빌드한 프런트엔드를 제공하는 **폐기 가능한 로컬 API**에서 실행한다. 아래 도구는 합성 데이터셋과 점검 대시보드를 생성하고 개인 설정을 변경하므로 운영 서버에 실행하지 않는다. Chromium과 Playwright가 필요하다.

```bash
python tools/ui_layout_browser.py --url http://127.0.0.1:8000 --output /tmp/prism-layout-audit
python tools/ui_detail_audit.py --url http://127.0.0.1:8000 --output /tmp/prism-ui-detail
python tools/ui_audit_regressions.py --url http://127.0.0.1:8000 --output /tmp/prism-ui-regressions
python tools/ui_layout_interactions_browser.py --url http://127.0.0.1:8000
python tools/preparation_connections_browser.py --url http://127.0.0.1:8000
```

첫 도구는 기능 메뉴·분석 카탈로그의 주분류·설정 메뉴를 1440/780/390px에서 선택하고 캡처·가로 넘침·JavaScript 오류를 기록한다. 원문의 14개 중첩 방법론 메타데이터는 API와 분석 agent에 제공되며 이 도구가 별도 UI facet 필터를 검사하는 것은 아니다. 두 번째 도구는 같은 API의 점검 대시보드에서 폭 맞춤, AI 패널 열기/닫기, 수동 확대 유지, 전처리 그래프 배치와 탐색 탭을 확인한다. 캡처는 사람이 확인해야 하며, 외부 연결과 모든 분석 알고리즘의 실행 성공을 의미하지 않는다.

`ui_detail_audit.py`는 동일 임시 API에서 42개 분석을 실제 실행·복원하고, 34종 차트 편집창·전처리 노드·21종 연결 폼·설정 하단을 추가 촬영한다. `--sections data,preparation,analysis,charts,dashboard,agent,settings`로 범위를 지정할 수 있다. PNG·DOM snapshot·result.json·오프라인 index.html을 생성하며 실패 흐름은 별도로 기록한다. `ui_audit_regressions.py`는 포털 비활성 상태·자료형 배치·분포 숫자·분석 이력 닫기와 325컬럼 양축 가상 스크롤을 검사한다. [실제 점검과 한계](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/ui-detail-audit.md)를 참고한다.

## Agent 질문·분석·보고서 통합 계약

`python tools/agent_questions_browser.py`는 자체 임시 데이터 디렉터리·API·SSE 제공자를 생성하고 종료 시 정리한다. 기존 서버 주소나 보드는 필요하지 않다. 프런트엔드 빌드와 Playwright Chromium이 필요하며, 브라우저 경로는 `PRISM_CHROMIUM_PATH`, 시스템 Chromium, Playwright 설치본 순으로 선택한다. 기본 fixture는 30,000행·300열이며 페이지 새로고침 후 질문 복원·추천 답변·직접 입력·실제 분석·차트 2개와 분석 표의 대시보드 저장을 검사한다. `--rows 600`으로 빠른 로컬 점검을 할 수 있다. 결과·스크린샷·trace·API 로그는 기본 `.tools/acceptance/agent-questions/`에 저장한다. `make browser-check`와 CI browser job에 포함된다.

`backend/tests/ai/test_agent_http_integration.py`는 로컬 HTTP/SSE 제공자와 실제 API·작업 큐를 통해 분할 tool-call 인자, 모델 고정, 질문 재개, 실분석 결과 참조를 검사한다. 제공자의 답변은 결정적 fixture이므로 실제 GLM/DeepSeek 등의 도구 선택 품질이나 운영 성능을 보증하지 않는다. 자세한 범위는 [Agent 계약 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-contract-e2e.md)을 참고한다.

## 실제 PostgreSQL 연결과 상세 UI 검증

```bash
npm run build --prefix frontend
.venv/bin/python tools/postgres_connector_qa.py --output /tmp/prism-postgres-qa
```

Docker 로컬 소켓·프로젝트 Python 의존성·Playwright·Chromium이 필요합니다. 도구는 임시 PostgreSQL 17·로컬 API·비공개 임시 인증정보를 준비해 UI 연결 등록, 날짜 파라미터, 전체 추출, 갱신, 허용 테이블/읽기 경계, 실제 statement timeout과 실패 후 복구를 검사하고 정리합니다. [실측·제한](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/postgres-connector.md)을 참고하세요.

`tools/ux_release_acceptance.py`는 8개 브라우저 흐름을 실행합니다. 마지막 `designer_layout_acceptance.py`는 반응형 AI 도킹, 노드 편집 크기/닫기/초기 포커스, 긴 관계명, 로컬 실행 용량 표시를 확인합니다. `ui_detail_audit.py --sections analysis --methods normality,regression,ruptures`는 지정 분석만 실제 실행하고 촬영합니다. 모두 폐기 가능한 로컬 API를 사용합니다. [전체 디자이너 검토](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/designer-review-f09f6f3.md)도 참고하세요.

## 기능별 독립 검사

[남은 10개 영역 점검](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/remaining-features-review-20261108.md)은 모델링·관리·홈·저장 모델·지표·설정별 `tools/remaining_features_review.py --stage ...` 명령과 실제 클러스터 검사의 근거를 제공합니다. 각 실행은 임시 API·카탈로그를 만들고 종료하므로 운영 서버 주소를 넣지 않습니다. 출력 경로를 재사용해도 SQLite 연결용 fixture는 메모리에서 새로 만들어 등록합니다. 관리/홈의 과거 UI 선택자도 현재 상단 메뉴·우클릭·표 선택 흐름으로 갱신했습니다.

추가10종 차트·10종 분석은 `tools/chart_analysis_expansion_review.py`의 사이클별 실행기와 관련 모듈 시험을 사용한다. [확장 검증 기록](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-expansion.md)에서 실제 전체 범위와 빌드 해시를 확인한다. 기존34종 전용 도구의 개수를 현재 카탈로그47종과 혼동하지 않는다.
