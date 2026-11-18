# Agent 질문·분석·대시보드 계약 검증

이 검증은 UI와 API를 각각 mock하는 테스트 사이의 빈틈을 확인한다. UI는 실제 API를 호출하고, 서버는 로컬 OpenAI-compatible HTTP/SSE 제공자의 결정적 응답을 파싱해 실제 메타데이터·분석 도구를 실행한다. 마지막 대시보드는 브라우저 적용 흐름을 거쳐 저장 API에서 다시 조회한다.

## 재현

```bash
npm run build --prefix frontend
.venv/bin/python -m playwright install chromium
.venv/bin/python tools/agent_questions_browser.py
.venv/bin/python -m pytest backend/tests/ai/test_agent_http_integration.py -q
```

브라우저 도구는 임시 데이터 디렉터리, 임의의 사용 가능한 loopback 포트, API 프로세스, 가짜 제공자를 직접 준비하고 종료 시 정리한다. 기존 보드·데이터셋·서버·외부 AI 토큰이 필요하지 않다. 바인딩한 소켓을 API 자식 프로세스로 넘기므로 고정 포트 충돌을 피한다. 빌드한 프런트엔드와 Playwright/Chromium은 실행 환경에 설치되어 있어야 한다.

기본 데이터는 30,000행·300열이고 약 10% 컬럼은 전수 값, 나머지는 대부분 결측값이다. `--rows 600`은 빠른 로컬 회귀용이며 30,000행 결과로 보고하지 않는다. `--output`을 생략하면 `.tools/acceptance/agent-questions/`에 결과 JSON·스크린샷·trace·API 로그를 남긴다. CI는 해당 디렉터리를 실패 시에도 artifact로 보관한다. trace와 로그에는 합성 데이터 및 테스트 전용 키만 포함된다.

## 검증 계약

- SSE `reasoning_content`, 분할 tool-call 인자 및 반복되는 tool identity를 실제 HTTP 경로로 파싱한다.
- 에이전트 질문에서 추천 답변을 선택하고 다음 질문에는 직접 입력한다.
- 첫 질문에서 페이지를 새로고침하고 최근 작업 이력에서 질문을 복원한 뒤 답변한다. 최초 요청의 목표, 선택된 모델, 앞선 답변, 작업 요약이 서버 실행에 유지된다. 최초 자동 모델 선택은 API에서 해석하고 이후 모델 ID를 고정한다.
- 메타데이터 조회 뒤 실제 기술통계 작업을 접수하고 완료 결과를 도구로 읽는다.
- 차트 2개와 완료된 분석 표 1개가 포함된 대시보드를 생성하고 저장소의 자산·작업 ID를 다시 검증한다.
- 내부 reasoning 문자열이 사용자 채팅에 노출되지 않고 브라우저 JavaScript 오류가 없어야 한다.
- 별도 pytest는 실제 HTTP/HTTPS 제공자, 선택 필터의 통계값, 질문·답변·SSE 분석 흐름을 검증한다.

## 범위와 한계

가짜 제공자는 사전에 정의한 올바른 도구를 요청한다. 따라서 실제 GLM·DeepSeek 등의 계획 수립, 분석 타당성, 자율 컬럼 선정, 오류 복구 품질을 보증하지 않는다. 실제 제공자는 별도 평가셋으로 확인해야 한다. 이 도구는 최소 설치 모드의 단일 브라우저 계약 검사이며 Kubernetes, 다중 사용자 처리량, worker 재시작·응답 유실에 대한 모든 멱등성 경로를 대신하지 않는다. 아래 실행 원장 테스트는 제한된 장애 시나리오를 별도로 검사한다.

## 로컬 실행 기록

2026-11-06, Python 3.12·Chromium·최소 설치 모드에서 다음을 실행했다.

- HTTP/HTTPS/SSE 통합 pytest: **3 passed**. 화면에 참조하는 보드는 실제 API로 저장해 revision 3을 구성하며, 클라이언트의 화면 정보만으로 권한을 인정하지 않는다.
- 최신 AI 모듈 전체: **227 passed**, 기존 Starlette/httpx 호환성 deprecation 경고 1건.
- 브라우저: **30,000행·300열**, 서버 실행 변경 요청 4회·가짜 제공자 요청 9회, 실제 분석 작업 `succeeded`, 저장된 위젯 3개, JavaScript 오류 0건.
- 문서 링크 검사: 누락 없음.

이 기록은 로컬 실행 결과이며 GitHub Actions 또는 실제 외부 AI 제공자에서 실행한 결과가 아니다. 최신 서버 실행 원장과 프런트엔드 빌드로 재실행한 결과다. 질문 대기 중 새로고침 후 최근 작업을 복원했고 최종 실행 상태는 `completed`였다. 저장된 보드·위젯 ID가 서버의 안정적인 `application_id`에서 생성됨도 실제 응답으로 검증했다. 복원 시 서버 기본값 추가·객체 키 순서 때문에 정상 화면을 변경된 화면으로 오판하던 문제를 수정한 후, 600행 빠른 검사와 30,000행 최종 검사를 모두 다시 통과했다.

### 서버 실행 원장 추가 검증

- `backend/tests/ai/test_agent_runs_contract.py`: **17 passed**. SQLite에서 소유자·workspace 격리, 동일 요청 재사용, 동시 중복 답변 단일 처리, 취소/늦은 phase 차단, 동시 예산 예약/정산, child job 결과 재사용, 큐 포화 중 기존 결과 반환, 로컬 작업 스레드 문맥, 재시작 후 paused, 권한 회수, 모델 설정 변경, 재개 시 답변 보존을 확인했다. 권한을 잃은 100개 실행이 뒤 실행을 막는 starvation 회귀도 포함한다.
- `backend/tests/cluster/test_agent_runs_store.py`: **3개 계약을 실제 PostgreSQL 17 임시 컨테이너에서 통과**. 동시 답변, 소유권·취소 CAS, 16개 동시 요청의 5회 예산 한도, 오래된 phase, stale parent attempt의 child/outbox rollback, 같은 키의 단일 child/outbox를 확인했다. PostgreSQL 저장소 검증이며 이 실행에서 RabbitMQ 전달이나 Kubernetes worker 장애를 재현한 것은 아니다. 일반 cluster CI에서는 기존 cluster fixture를 사용한다.
- `test_agent_run_security.py` 3개 및 `test_agent_run_metrics.py` 1개를 같은 임시 PostgreSQL에서 추가 실행해 **3개 모듈·총 7개 계약**을 통과했다. 개인 Agent job 내용의 owner 격리, 요청/결과에서 발견한 데이터셋 접근 권한 재검사, 실행 이력 삭제 시 해당 phase만 정리, workspace별 운영 집계 격리를 확인했다. 운영 집계는 실제 JWT 검증을 거치는 API 요청으로 검사했다.
- 최신 모델 등록 폼에서 최대 컨텍스트 기본값 **1,000,000**을 확인하고 사용자 가이드 캡처를 갱신했다.

[서버에 보관된 작업 질문](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/agent-questions/01-question.png)



복원한 화면 문맥은 사용자가 명시한 입력 필드를 보존한다. 클라이언트 비교는 객체 키 순서와 선택적 ID의 `null`/미지정 차이를 무시하지만, 데이터셋·차트·필터·위젯 순서·보드 내용의 실제 변경은 계속 거부한다. 이 경계를 프런트엔드 회귀 테스트와 서버 문맥 저장 테스트로 확인했다.
