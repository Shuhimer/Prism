# 최대 30라운드 후속 점검 — 5라운드 조기 종료

2026-11-08. 시작 기준 `9b299d4`. “수정할 사항이 없으면 중단” 조건에 따라 최대 30라운드로 시작했습니다. 1~3라운드에서 재현한 결함 3건을 수정했고, 4·5라운드 검사에서 추가 문제가 재현되지 않아 **5라운드에서 종료**했습니다.

## 라운드별 기록

| 회차 | 결과 | 검증 |
| --- | --- | --- |
| 1 | 여러 작업의 질문을 열면 이전 질문의 답변 버튼이 최신 질문을 선택할 수 있었습니다. 질문 ID로 해당 대화·run·원래 모델을 선택하게 수정했습니다. 질문 취소 중에는 동기 잠금과 busy 상태를 적용합니다. | 이전 카드의 추천 답변은 task-a/q-a, 입력창의 다음 답변은 task-b/q-b로 전송. 종료·미확인·이미 답한 질문은 새 작업으로 대체하지 않음 |
| 2 | 상태 조회 재시도가 모두 실패하면 마지막 확인 결과가 일반 오류로 바뀌었습니다. 마지막 run ID·결과를 가진 `AgentObservationError`로 보존하고 **서버 상태 미확인**을 표시합니다. | GET 3회 실패 후 기존 결과 보존. 모델 재제출 0회. 권한 오류는 기존대로 즉시 실패하고 취소는 재시도하지 않음 |
| 3 | 중단/취소/관찰 중단 상태의 미적용 제안을 수동 실행하면 적용 확인 API가 거부할 수 있었습니다. UI 버튼과 실행 함수·ACK에서 함께 막았습니다. | paused/cancelled/observation_lost 모두 실행·ACK 차단. 정상 제안과 조회 권한의 화면 열기는 기존 규칙 유지 |
| 4 | 복수 질문과 연결 실패·복구를 실제 앱에서 재현했습니다. 추가 구현 결함 없이 통과했습니다. | 추천·직접 답변의 대상 분리, 마지막 결과 보존, 복구 후 중단 상태, 새 작업 제출·ACK 0회 |
| 5 | 전체 모듈·실행·저장·UI 회귀를 확인했습니다. 추가 재현 결함이 없어 조기 종료했습니다. | AI·아키텍처 268개, 프런트엔드 45파일, 타입·빌드·API 계약·다국어, lifecycle·차트/대시보드 작업·3만 행 보고서 검증 통과 |

## 화면 근거

다음 화면은 실제 앱에 작업 상태 API 응답을 통제해 주입한 검사입니다. 서버에 실제로 존재하는 두 운영 작업의 화면은 아닙니다. 결과 JSON의 답변 요청 경로와 작업·질문 ID를 함께 검사했습니다.

### 질문별 답변 유지

A 질문을 연 뒤 B 질문을 열어도 A의 추천 답변은 A에 전달합니다. 이후 입력창의 답변은 남아 있는 B 질문에 전달합니다. 새 작업 제출 없이 각각의 기존 `/answer` 요청을 사용합니다.

![서로 다른 작업의 질문·답변](../images/agent-followup-20261108/01-task-specific-answers.png)

### 서버 상태를 확인할 수 없는 경우

처음 조회가 성공한 후 상태 조회에 503을 세 번 주입했습니다. 마지막 결과와 작업 ID는 유지하고, 서버 작업은 계속될 수 있다는 안내를 표시합니다. 원래 목표를 자동으로 다시 제출하지 않습니다. 마지막으로 알려진 미적용 제안은 비활성화합니다.

![조회 실패 후 결과 보존](../images/agent-followup-20261108/02-observation-lost.png)

### 복구 후 중단 상태

최근 작업을 다시 열어 서버의 paused 상태를 확인했습니다. 완료 결과는 유지하면서 제안 실행을 막습니다. 일시 중단된 작업은 최근 작업에서 재개한 뒤 새 실행 상태를 확인합니다. 이미 계산된 분석 결과의 조회·별도 대시보드 추가 권한은 기존 정책을 사용합니다.

![복구 후 중단된 제안의 실행 차단](../images/agent-followup-20261108/03-paused-proposal.png)

[질문·복구 결과](../images/agent-followup-20261108/result.json) · [3만 행 보고서 결과](../images/agent-followup-20261108/report-result.json)

## 최종 검증

- 백엔드 AI·아키텍처: **268 통과**.
- 프런트엔드 전체: **45 테스트 파일 통과**. 질문 선택, 관찰 실패, 실행·ACK 차단 사례를 기존 모듈 검사에 추가했습니다.
- 타입 검사·프로덕션 빌드, Run API/TypeScript 계약 검사: 통과.
- 12개 언어 카탈로그: 각 3,456문구, 키·치환자·미등록 문구 검사 통과.
- 새 질문·복구 브라우저: 답변 대상, 결과 보존, 버튼 비활성화, 재제출·ACK 없음, JS 오류 없음.
- 기존 lifecycle 브라우저: 진행 복원, 일시 조회 오류, 중단 결과, 연속 전송, 질문/실행 취소, 백그라운드 제출 구분 통과.
- 차트·대시보드 브라우저: 생성/수정/필터, 저장, 오래된 응답 보호, 수동 중복 적용 방지, 실제 분석 보고서 통과.
- 보고서 브라우저: **30,000행·300컬럼**, 질문 복구·자유 답변, 실제 통계, 차트 6개·분석·Markdown 저장·재접속, 모바일 검사 통과.

중단 판단은 이 범위의 재현 검사에 한정합니다. 외부 GLM/DeepSeek의 자율 도구 선택 품질·운영 부하·실기기 보조 기술 전체 동작은 이번 검증에 포함하지 않았습니다. 보고서 검사에서는 로컬 OpenAI 호환 JSON/SSE 제공자와 실제 서비스 도구·분석·저장 코드를 사용했습니다.

## 재현

```bash
npm --prefix frontend run build
npm --prefix frontend test
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m pytest backend/tests/ai backend/tests/contracts/test_architecture.py -q
python tools/agent_question_recovery_browser.py --output /tmp/prism30/questions
python tools/agent_lifecycle_browser.py --output /tmp/prism30/lifecycle
python tools/improvement_acceptance.py --agent-only
python tools/agent_questions_browser.py --rows 30000 --report-charts 6 --output /tmp/prism30/report
python tools/generate_agent_contract.py --check
node scripts/extract-i18n.mjs --check
node scripts/check-locales.mjs
python tools/check_docs.py
```

핵심 구현은 `agentContext.ts`의 `pendingAgentQuestion`, `agentRunLifecycle.ts`의 마지막 관찰 보존, `agentReceipts.ts`의 실행/ACK 가능 상태 판정입니다. UI가 차단되어도 서버의 원천·소유자·워크스페이스·변경 권한 검사는 계속 적용됩니다.
