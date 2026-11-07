# AI 에이전트 실행과 UI 캡처 검증

2026-11-07. 기준 `6ce1eca`에서 시작해 실제 브라우저로 에이전트 흐름을 실행하고 화면을 확인했습니다. 모바일 적용 알림이 채팅 입력창을 가리는 문제를 수정한 뒤 재검증했습니다.

## 결론과 검증 범위

검사한 서비스 흐름은 통과했습니다. 백엔드 AI 테스트 **248개**, 프런트엔드 AI 테스트 **33개**, 실제 API·도구·저장을 연결한 브라우저 흐름과 모델 등록·오류 복구·작업 이력 검사를 수행했습니다.

모델 응답은 **결정적인 로컬 OpenAI 호환 JSON/SSE 테스트 제공자**를 사용합니다. 데이터 조회·기술통계 계산·차트 조회·대시보드 저장은 실제 서비스가 수행합니다. 이 환경에는 외부 모델 접속 설정이 없어 GLM·DeepSeek 등 실제 모델의 추론 품질, 자율 도구 선택 성공률 및 내부망 연결은 이번 결과에 포함하지 않습니다.

## 작업별 결과

| 작업 | 검증한 내용 | 결과 |
| --- | --- | --- |
| 데이터 기반 보고서 | 30,000행·300컬럼, 다수의 희소 컬럼이 있는 CSV 등록 | 통과 |
| 추가 질문 | `ask_user` 질문 → 새로고침 → 최근 작업에서 질문 복원 | 통과 |
| 답변 처리 | 추천 답변 ‘경영진’ 선택 → 보고 기간 자유 입력 → 원래 목표 유지 | 통과 |
| 도구·실제 분석 | `dataset_metadata` → `run_analysis` → `get_analysis_result` → `apply_visualization` | 통과 |
| 수치 검산 | X 평균 15,000.5, Y 평균 30,002.0을 실제 분석 표와 비교 | 일치 |
| 화면·저장 | 차트 6개 + 분석 표 1개 + Markdown 1개, 총 8개 객체 생성·배치·저장 | 통과 |
| 재접속 | 패널 닫기 → 저장한 대시보드 URL 재접속 → 이름·객체 복원 | 통과 |
| 현재 화면 편집 | 차트 생성·제목 수정, 대시보드 생성·수정, 연동 OFF 상태의 명시적 필터 적용 | 통과 |
| 변경 충돌 방지 | 응답 전 화면 이동 및 데이터 로딩 중 이동 시 오래된 자동 적용 차단 | 통과 |
| 입력·표시 | Enter 전송, Shift/Alt+Enter 줄바꿈, IME 보호, 최대 5줄, 공개 실행 내역 | 통과 |
| 실패·복구 | 오류를 대화에 표시, 입력 보존·재시도, 오류를 다음 모델 대화 맥락에서 제외 | 통과 |
| 모델 | 실제 로컬 HTTP 모델 목록 조회·암호화 등록·재조회·키 비노출, 명시 모델 ID 유지 | 통과 |
| 패널·작업 이력 | 3개 폭에서 닫기·재열기, 별도 창 종료, 작업 목록 지연 조회·권한 오류·삭제 확인 | 통과 |
| 모바일·테마 | 390/780px, 라이트·다크, 입력창·닫기 버튼 노출, 문서 가로 넘침 없음 | 통과 |

3만 행 데이터의 실제 분석 대상은 유효한 **X·Y 두 컬럼**입니다. 300컬럼 전부에 모든 분석 모델을 실행했다는 의미는 아닙니다. 작업 로그의 비공개 reasoning fixture가 채팅에 노출되지 않는 것도 확인했습니다. 공개 계획과 도구 실행 관측을 표시하며 내부 추론 원문을 표시하지 않습니다.

[기계 판독 결과](../images/agent-verification/result.json): 단일 작업의 최종 상태 `completed`, 제공자 요청 10회, 사용·자유 답변 요청을 포함한 실행 관련 POST 4회, API HTTP 오류 0건·브라우저 JS 오류 0건, 모바일 알림 겹침 검사 2회 통과.

## 캡처로 확인한 흐름

1. **추가 질문 — 정상.** 현재 선택한 데이터셋을 유지하고 독자를 묻습니다. 추천 답변과 직접 입력을 함께 제공합니다.

![보고 독자 질문](../images/agent-verification/01-question.png)

2. **질문 복원 — 정상.** 새로고침 후 서버에 저장한 대기 질문을 최근 작업에서 다시 엽니다.

![새로고침 후 질문 복원](../images/agent-verification/03-recovered-question.png)

3. **분석·화면 적용 — 정상.** 자유 입력을 받아 실제 분석을 완료하고 차트 6종·분석 표·설명을 배치합니다. ‘현재 작업 화면에 적용했습니다’와 저장 객체를 함께 확인합니다.

![실제 분석 후 대시보드 적용](../images/agent-verification/02-report.png)

![다크 테마의 완료 대화](../images/agent-verification/05-chat-dark.png)

4. **저장 결과 재접속 — 정상.** 패널을 닫고 저장한 보고서로 다시 접속해 서버 저장과 화면 복원을 확인합니다. 아래는 가로폭 맞춤 상태이며 아래쪽 객체는 세로 스크롤로 조회합니다.

![저장된 보고서 재접속](../images/agent-verification/07-saved-report.png)

5. **모바일 — 문제 발견 후 수정.** 수정 전에는 하단 적용 알림이 채팅 입력창을 가렸습니다. 1,100px 이하 도킹 화면에서 알림을 상단 작업 영역의 아래쪽으로 옮겼습니다. 알림과 입력창의 경계가 겹치지 않는지 브라우저 좌표로 검사합니다.

![수정 전: 입력창을 가리는 알림](../images/agent-verification/before-mobile-notice.png)

![수정 후: 입력을 가리지 않는 390px 알림](../images/agent-verification/06-chat-390.png)

![780px 상하 분할](../images/agent-verification/06-chat-780.png)

6. **오류 후 재시도 — 정상.** 이 화면은 대화 UI 계약만 검사하기 위해 HTTP 오류·완료 응답을 브라우저에서 주입했습니다. 서버 도구 실행 검증과 구분합니다.

![대화 내부의 오류와 보존한 입력](../images/agent-verification/01-error.png)

![같은 질문으로 재시도한 정상 응답](../images/agent-verification/01-error-recovered.png)

## 수정 내용

- `frontend/src/features/ai/agentHost.css`: 작은 화면의 도킹 패널에서 적용 알림을 채팅 입력 영역 밖에 표시합니다.
- `tools/agent_questions_browser.py`: 차트 6개 보고서 옵션, 분석 평균 검산, 저장 화면 재접속, 테마·모바일 캡처, API 오류 수집, 알림 겹침 검사를 추가했습니다.
- 기존 오류·모델 선택 브라우저 도구는 이전 `/agent/chat` 가로채기에 의존해 현행 동작을 검사하지 못했습니다. 현재 `/agent/runs` 요청·완료 응답 계약에 맞추고 실제 요청의 명시 모델 ID를 확인하도록 수정했습니다.
- 모델 등록 도구의 영문 선택자를 현행 한국어 카탈로그 기준으로 수정했습니다. 테스트용 고정 API 포트는 이미 바인딩한 임시 소켓 전달 방식으로 바꿔 동시 테스트 간 충돌을 방지합니다.
- 사용자 가이드의 미연결 화면을 실제 실행 캡처로 교체하고 질문 복원·서버 작업과 화면 반영의 차이를 보강했습니다.

## 재현

프로젝트 루트, 설치된 개발 의존성·Chromium·Playwright·빌드된 프런트엔드가 필요합니다. 각 도구는 임시 로컬 API·카탈로그·테스트 제공자를 만들고 종료 시 정리합니다. 운영 데이터나 외부 모델·메일을 사용하지 않습니다.

```bash
npm --prefix frontend run build
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m pytest backend/tests/ai -q
npm --prefix frontend run test:ai
python tools/agent_questions_browser.py --rows 30000 --report-charts 6 --output /tmp/prism-agent-report
python tools/improvement_acceptance.py --agent-only
python tools/improvement_acceptance.py --models-only
python tools/improvement_acceptance.py --agent-ui-only
python tools/agent_task_history_browser.py
python tools/check_docs.py
```

질문 테스트의 기본 차트 수는 기존과 같은 2개입니다. `--report-charts 6`은 화면을 채운 보고서와 Markdown 객체까지 검사합니다. 브라우저 trace와 API 로그는 지정한 임시 출력 경로에 보관하며 배포 문서에는 합성 데이터 캡처와 요약 결과만 포함합니다.
