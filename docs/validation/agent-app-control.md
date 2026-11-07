# 에이전트 입력창과 앱 제어 검증

2026-11-07. 기준 `8bda205` 이후 사용자 요청에 따라 상단 설정을 제거하고 모델 선택을 입력창 위로 옮겼습니다. 앱 기능 탐색·서비스 작업·메뉴 이동 및 워크스페이스 전체 메타데이터 탐색 도구를 추가했습니다.

## 구현과 경계

- `AgentComposerControls`: 모델 선택·모델 관리·표시 방식은 입력창 가까이에 있습니다. 상단의 화면 JSON, 대상 데이터셋, 자동 적용 설정 묶음은 제거했습니다. 최근 작업은 복구를 위해 유지합니다.
- `workspace_metadata`: 현재 선택과 별개로 접근 가능한 전체 데이터셋을 페이지 단위로 탐색합니다. 저장 통계를 사용한 역할별 요약을 반환하고, 전체 컬럼은 기존 `dataset_metadata` 검색·페이지로 확인합니다. 처음부터 모든 통계나 원본 행을 모델 컨텍스트에 주입하지 않습니다.
- `app_capabilities`: 허용된 작업과 실제 Pydantic 입력 규격, 전체 메뉴·설정 화면을 발견합니다.
- `app_operation`: **39개** 등록 작업이 기존 서비스의 권한·검증·개정 검사·감사 기록을 그대로 사용합니다. 프로필, 언어·시간대, 보존 정책, AI 모델·접근 정책, 연결, 계정, SMTP·보고 예약, 관계·대시보드, SQL 원본·쿼리, 모델 예측·분석 시뮬레이션·작업 상태를 포함합니다. 개별 외부 DB·메일 서버를 이번에 모두 실행한 것은 아닙니다.
- `open_app`: 데이터·시각화·분석·보고 및 개인·관리자 설정을 열고, 삭제는 기존 영향 안내·동의 창을 엽니다. 비밀번호·토큰·파일 입력도 기존 UI를 사용합니다.
- 전처리 화면에서도 전체 도구를 발견할 수 있습니다. 전처리 대화의 일반 앱 요청은 같은 앱 호스트로 전달합니다. 빈 DAG는 실행 가능한 DAG로 잘못 직렬화하지 않고 빈 GUI 맥락으로 전달합니다.
- `app_changes`와 자산의 `apply_changes`를 분리했습니다. 조회 전용 대시보드에서도 본인 설정을 변경할 수 있으며 대시보드 편집 권한은 그대로 검사합니다. 관리자 도구는 서버에서 실제 관리자 권한을 검사합니다.
- 서비스 변경은 실제 저장/제출 결과가 있어야 반영 상태로 표시합니다. 작업 이력 복원에서는 해당 설정을 다시 읽어 UI를 갱신하고 쓰기를 재실행하지 않습니다. 개정 충돌은 자동 덮어쓰기하지 않습니다.

## 자동 검사

| 범위 | 결과 |
| --- | --- |
| 백엔드 AI + 아키텍처 계약 | 261 통과 (AI 258, 아키텍처 3) |
| 프런트엔드 전체 테스트 | 43 파일 통과 |
| 프런트엔드 빌드 | 통과 |
| 12개 언어 카탈로그 | 각 3,432문구, 키·치환자 검사 통과 |
| 새 앱 제어 브라우저 | 전체 메타 탐색·모델 선택·설정 저장·이력 복구·설정 이동·전처리 연결·반응형 통과 |
| 기존 에이전트 브라우저 | 차트 생성·수정, 대시보드 생성·수정·저장, 필터, 오래된 응답 보호 통과 |
| 오류·모델 선택 브라우저 | 재시도, 패널 닫기·재열기, 별도 창, 선택 모델 ID 유지 통과 |
| 보고서 브라우저 | 3만 행·300컬럼, 질문 복원·자유 답변·실제 분석·차트 6개+분석+Markdown 저장·재접속 통과 |
| 분석 화면 회귀 | 분석 이력 이동·모바일 메뉴·분류 튜닝·예측 시뮬레이션·대시보드 저장 후 재접속 통과 |

권한·충돌 검사에는 관리자 작업 거부, 변경 비활성화 거부, 알 수 없는 작업/필드 거부, 비밀정보 인자 거부, 실제 프로필 감사 기록, 오래된 revision 거부, 부분 프로필 변경 시 나머지 설정 보존, 다른 데이터셋 분석에 선택 데이터의 필터를 강제하지 않음, 유효하지 않은 페이지·데이터셋 거부, 조회용 화면의 개인 설정 변경, 비어 있는 전처리 맥락을 포함합니다. 등록 작업의 입력 규격은 모두 생성 가능한지 검사합니다.

## 실제 UI 캡처

모델 응답은 결정적인 로컬 OpenAI 호환 SSE 제공자입니다. 서비스 API·도구·저장·UI 반영은 실제 코드이며 외부 GLM/DeepSeek의 추론 품질이나 운영 클러스터 부하를 측정한 결과는 아닙니다.

1. **전체 메타 탐색:** 화면에서 하나만 선택한 상태로 두 데이터셋의 통계를 도구의 서로 다른 페이지에서 조회합니다. 모델 선택은 입력창 위에 있고 상단 설정은 없습니다.

![전체 워크스페이스 메타데이터](../images/agent-app-control/01-workspace-metadata.png)

2. **실제 설정 저장:** 자연어 요청으로 개인 테마를 바꾸고 저장한 프로필과 실제 DOM의 다크 테마가 일치하는지 확인합니다. 이후 최근 작업을 복원해 UI를 다시 갱신하고 프로필 revision이 증가하지 않는지 검사합니다.

![저장된 다크 테마와 반영 상태](../images/agent-app-control/02-saved-theme.png)

3. **화면 이동:** `open_app` 결과를 받아 기존 프로필 설정을 엽니다.

![프로필 설정 열기](../images/agent-app-control/03-open-settings.png)

4. **작은 화면:** 390/780px에서 모델 선택·입력창·닫기 버튼이 보이고 문서 가로 넘침이 없습니다.

![390px 입력창 위 모델 선택](../images/agent-app-control/04-composer-390.png)

5. **빈 전처리 연결:** 아직 변환 노드가 없는 전처리 대화에서도 동일한 앱 제어 도구를 사용해 프로필 설정을 엽니다.

![전처리 대화에서 전역 설정 열기](../images/agent-app-control/05-preparation-app-navigation.png)

6. **보고서 회귀:** 새 입력창 구조에서도 실제 통계와 8개 객체를 저장·재접속합니다.

![새 모델 선택 UI와 생성한 보고서](../images/agent-app-control/report.png)

[브라우저 요약 결과](../images/agent-app-control/result.json)

## 재현

임시 로컬 서비스와 합성 데이터만 사용합니다. 외부 모델·운영 데이터·메일 발송은 필요하지 않습니다.

```bash
npm --prefix frontend run build
npm --prefix frontend test
python -m pytest backend/tests/ai backend/tests/contracts/test_architecture.py -q
python tools/agent_app_controls_browser.py --output /tmp/prism-agent-app-controls
python tools/agent_questions_browser.py --rows 30000 --report-charts 6 --output /tmp/prism-agent-report
python tools/improvement_acceptance.py --agent-only
python tools/improvement_acceptance.py --agent-ui-only
node scripts/check-locales.mjs
python tools/check_docs.py
```

모듈 경계는 `backend/app/features/agent_support/app_tools.py`, 입력창 UI는 `frontend/src/features/ai/AgentComposerControls.tsx`, 중첩 대화의 호스트 연결은 `appBridge.ts`입니다. 임의 URL/HTTP/코드를 실행하는 범용 우회 도구를 만들지 않고 명시적으로 등록한 서비스 계약을 사용합니다. 새 작업은 규격과 권한 테스트를 함께 추가합니다.
