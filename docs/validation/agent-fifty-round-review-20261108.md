# AI 에이전트 최대 50라운드 재검토 — 2026-11-08

**10라운드에서 종료했다.** 최대 50라운드이며, 새 개선 사항이 **3라운드 연속 없을 때만** 조기 종료한다. 새 결함이 나오면 연속 횟수는 0으로 돌아간다. 이번 1–7라운드에서 수정한 뒤 8–10라운드에서 새 개선 사항이 발견되지 않았다. 각 라운드는 범위를 정한 검토·재현·개선·검증 단위이며 테스트 실행 횟수를 라운드로 세지 않는다.

## 라운드 기록

| 라운드 | 검토·발견 | 수정·검증 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 같은 데이터셋에서 차트 매핑·전처리 레시피가 바뀌어도 이전 작업의 요약·참조를 재사용 | 작업 메모리의 일치 조건에 차트·전처리 맥락 추가, 변경 후 이전 메모리 제외 테스트 | 0 |
| 2 | SSE `refusal`이 사라지고 거절·`content_filter` 응답에도 UI 작업 생성을 재요청 | 거절 델타 보존, 공개 거절/필터 응답은 종료하고 새 도구 실행 강요 방지 | 0 |
| 3 | 동일 배치의 중복 도구 ID와 빈 ID·이름을 실행 전 거르지 않음 | 배치 전체의 ID·이름을 검사하고 모호한 응답은 502로 거절, 도구 실행 0회 검사. 정상 테스트 픽스처도 배치별 고유 ID로 수정 | 0 |
| 4 | 잘리지 않은 빈·공백 응답을 정상 응답으로 처리 | 정상 완료·출력 잘림·거절·도구 응답을 구분, 빈 응답은 파싱 오류로 반환 | 0 |
| 5 | 브라우저에 저장한 모델이 삭제되어도 전송 가능 | 모델 목록 확인 중 전송 대기, 사용할 수 없는 선택은 전송 전 차단, 사용자가 자동/다른 모델을 선택해 복구. 자동 추천도 유효한 선택을 기다림 | 0 |
| 6 | 고정 512KB 전송 제한으로 긴 UTF-8 응답이 파싱 오류가 됨 | 공유 완료 응답 파서의 메모리 가드를 4MiB로 통일, SSE 전체 전송 32MiB 가드 유지. 기존 512KB를 넘는 같은 응답의 실패/성공 경계 테스트 | 0 |
| 7 | 스트리밍 미지원 서버의 JSON 대체 응답은 전체 시간 제한 적용 | 완료 응답은 JSON/SSE 모두 진행 중인 데이터 기준 비활성 타임아웃 사용. 모델 목록·오류 본문 조회의 전체 시간 제한은 유지. 실제 HTTP로 전체 실행 시간이 타임아웃보다 길어도 정상 수신 검사 | 0 |
| 8 | 모델·스트림·유휴 타임아웃·요약·참조·권한·실행 계약 회귀 검토 | AI 백엔드 276건, 프런트엔드 전체 47개 테스트 파일, 빌드 통과 | 1 |
| 9 | 질문 선택/자유 입력·재접속, 분석 작업·보고서 생성, 취소·관찰 재시도·설정 변경 | 30,000행·300컬럼 실제 서비스 API, 분석 평균 검증, 6차트+분석+Markdown 8위젯 저장/새로고침. 별도 취소·복원·모델 복구·다중 데이터셋·프로필 변경 브라우저 도구 통과 | 2 |
| 10 | 라이트·다크, 데스크톱·태블릿·모바일, 오류·중단·질문·완료 화면 육안 검토 | 촬영 화면의 입력창·전송·닫기 가시성, 가로 넘침, 대화 유지, 실패 안내와 실제 반영 상태 구분 확인. 새 개선 사항 없음 | 3 |

## 사용자 흐름과 캡처

1. **모델 선택·오류 복구 — 통과.** 삭제된 모델은 선택창과 대화 영역에서 안내한다. 전송 버튼과 Enter 모두 서버 제출을 막으며 사용자가 자동 선택으로 바꾸면 한 번만 제출한다. 모델 목록 확인 전 자동 추천도 보내지 않는다.

![삭제된 모델의 전송 전 안내](../images/agent-review50-20261108/01-model-missing.png)

2. **질문·답변·복원 — 통과.** 저장된 질문을 새로고침 후 열고 추천 답변과 직접 입력으로 이어간다. 질문은 원래 작업·목표·모델에 연결된다.

![저장 질문과 추천 답변](../images/agent-review50-20261108/02-question-restored.png)

3. **데이터 조회·분석·화면 반영 — 통과.** 합성 데이터 30,000행·300컬럼을 실제 서비스에 등록하고 통계를 검증했다. 실제 분석 평균은 x=15,000.5, y=30,002.0이다. 6차트·분석·Markdown을 생성하고 서버 저장 후 다시 읽었다. 모든 원천 데이터셋 탐색·개인 테마 변경·설정 화면 열기는 별도 실제 SSE 도구 경로로 검증했다.

![차트와 분석이 연결된 보고서 및 대화](../images/agent-review50-20261108/03-report-chat-light.png)

[다크 대화](../images/agent-review50-20261108/03-report-chat-dark.png) · [서버 저장 후 다시 읽은 대시보드](../images/agent-review50-20261108/04-report-saved.png)

4. **취소·중단·작업 복원 — 통과.** 일시적인 상태 조회 실패는 조회만 재시도한다. 최종 관찰 실패에도 마지막 확인 결과를 유지하며 동일 목표를 자동 재제출하지 않는다. 취소·중단된 제안을 적용하거나 완료로 확인하지 않는다.

![중단 후 유지한 결과](../images/agent-review50-20261108/05-paused.png)

5. **입력·표시 방식·반응형 — 통과.** 1440/780/390px와 밝은/어두운 테마에서 가로 넘침과 입력창·버튼 가시성을 검사했다. Enter·줄바꿈·오류 이력·닫기/재열기·명시적 모델 선택·별도 창 닫기도 기존 브라우저 도구로 검사했다.

[다크 모바일](../images/agent-review50-20261108/06-mobile-dark.png) · [보고서 작업 중 모바일 대화](../images/agent-review50-20261108/06-mobile-report.png)

## 재현

```bash
npm run build --prefix frontend
npm test --prefix frontend
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/ai -q
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/agent_questions_browser.py --rows 30000 --report-charts 6 --output /tmp/prism-agent-report
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/agent_model_recovery_browser.py --rows 20 --output /tmp/prism-agent-model-recovery
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/agent_lifecycle_browser.py --rows 20 --output /tmp/prism-agent-lifecycle
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/agent_question_recovery_browser.py --rows 20 --output /tmp/prism-agent-question-recovery
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/agent_app_controls_browser.py --rows 20 --output /tmp/prism-agent-app-controls
```

격리된 임시 API·저장소와 합성 데이터만 사용한다. Playwright·Chromium이 필요하다. [캡처·소스 해시·검증 결과](../images/agent-review50-20261108/capture.json)를 함께 보관한다.

## 범위와 한계

실제 도구·작업 큐·분석·저장을 검증하지만 모델의 결정은 로컬 모의 서버로 재현한다. 내부 GLM·DeepSeek 서버의 모델 품질·지연·모든 호환 구현을 검증했다는 의미는 아니다. 공개 계획과 도구 관찰을 노출하고 모델의 비공개 추론은 노출하지 않는다. 스크린샷만으로 스크린리더 전체 호환이나 접근성 준수를 인증하지 않는다. 운영 K8s 부하·외부 서비스·메일 목적지에 대한 배포/검증은 이번 범위에 포함하지 않는다.

4MiB/32MiB는 서버 메모리·전송 방어 한계이며 모델 출력 토큰 설정이 아니다. 모델 호출에 `max_tokens`/`max_completion_tokens`를 새로 추가하지 않았고 최대 컨텍스트 윈도우 및 80% 요약 정책도 유지했다.
