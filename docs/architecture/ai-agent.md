# 텍스트 기반 분석 에이전트 설계

## 목적과 기존 구조

React 화면 상태 → FastAPI → 로컬 작업 큐 또는 Celery/PostgreSQL 작업 큐 → Polars/보조 DuckDB → Parquet 구조를 유지한다. 대시보드는 로컬 모드에서는 SQLite, cluster 모드에서는 PostgreSQL의 revision 기반 서버 저장을 사용한다. 외부 공유는 별도 grant 경로로 원본 데이터 접근을 제한한다.

AI는 OpenAI 호환 `/chat/completions`의 text + function tools를 사용한다. API 키와 base URL은 서버 환경 또는 권한이 있는 모델 등록 화면에서 설정하며 채팅 도구 인자로 받지 않는다. 저장된 키는 조회 응답·작업 payload·로그에 포함하지 않는다. 기본 응답 중단 대기 시간은 60초이며 모델별 1~3600초로 변경 가능하다. 채팅·인사이트·추천 프롬프트는 SSE로 수신하며 답변·추론·도구 인자 조각이 들어오면 대기 시간을 갱신한다. 전체 생성 시간으로 종료하지 않는다. 도구 실행에는 별도 제한을 유지한다. 미설정 상태에서는 기존 기능을 그대로 제공하며 AI 설정 필요 상태를 명시한다.

최종 요구에 따라 서버 환경 단일 설정 외에 **관리자 공용/사용자 개인 모델 등록부**를 지원한다. 등록 UI는 base URL과 쓰기 전용 API 키를 받되 키는 서버에서 암호화하여 저장한다. 조회 응답과 작업 payload에는 복호화한 키를 포함하지 않는다. 모든 내부 기능은 텍스트 모델과 도구 호출만으로 동작한다. 멀티모달은 선택 사항이며 텍스트 질의에도 명시적으로 선택할 수 있다. 사용자가 이미지를 첨부하면 지원이 확인된 멀티모달 모델만 선택한다. 화면 이해를 위해 이미지 캡처를 요구하지 않는다.

등록 시 모델 정보와 bounded 시험 요청으로 멀티모달 지원을 판정하고 지원/미지원/확인 불가, 판정 근거·시각을 저장한다. 호환 API에는 보편적인 capability 규격이 없으므로 이름만으로 지원을 확정하지 않는다. 자동 라우터는 접근 가능한 모델 중 입력 종류·분석 작업 태그·우선순위를 기준으로 선택하고 이유를 표시한다. 개인 모델은 동일 workspace+subject만, 공용 모델 관리는 서버 지정 관리자만 허용한다. 등록부와 암호화 키는 API/worker pod에서 공유해야 한다.

## 구성

1. **Metadata tool**: 등록·갱신 시 전체 컬럼에 대해 저장한 버전별 프로파일(자료형, 결측, distinct, count/mean/std/median/min/max)을 재사용한다. 기존 프로파일에 통계가 없거나 불완전하면 최초 사용 시 전체 컬럼을 보강·저장한다. 필터가 없으면 반복 조회 시 원본을 다시 읽지 않는다. 대규모 입력의 median은 bounded sample/근사임을 명시하고 원본 전체를 pandas로 적재하지 않는다. 필터 통계는 동일 CrossFilter 검증과 데이터 실행 엔진을 사용한다. 검색/offset/limit으로 300개 이상 피쳐도 탐색한다.
2. **Agent runner**: 서버에 소유자별 run/phase 체크포인트를 저장하고 기존 local/Celery 작업 큐를 조정한다. 서버가 관리하는 system prompt, 제한된 tool loop, Pydantic 도구 인자 검증, 호출 횟수·시간·출력 크기 상한을 유지한다. 메타데이터/사용자 문서/화면 텍스트는 비신뢰 데이터로 취급한다. 임의 Python/SQL/URL/파일/셸 실행 도구는 제공하지 않는다.
3. **Control tools**: 데이터 목록, 메타데이터, 현재 화면 설명, 차트 추천/설정 검증, 대시보드 초안 작성, 지원 기능 안내. 명시적 생성·수정·필터 요청은 `apply_visualization`으로 검증해 현재 UI에 자동 반영하고, 추천·초안은 `propose_visualization`으로 반환해 적용 버튼으로 반영한다. 클라이언트가 `apply_changes`를 허용한 경우에만 자동 적용 도구를 노출한다. 모델이 직접 공유 권한이나 데이터 삭제를 변경하지 않는다.
4. **Text screen context**: DOM 전체나 스크린샷 대신 페이지, 선택 데이터셋, 차트 설정, 대시보드 제목·객체 종류/배치, 활성 필터, 분석 방법을 구조화하고 사람이 읽는 텍스트로 직렬화한다. 화면에 표시되지 않은 데이터 행, 토큰, 연결정보는 제외한다. UI에서 실제 전달 맥락을 확인할 수 있다.
5. **Agent panel**: 일관된 오른쪽 패널, 질문/응답/실행 도구와 제안 표시, 로딩·오류·취소/재시도, 서버의 최근 작업 조회·질문 복구·중단 작업 재개. 패널 숨김은 작업 취소와 분리한다. 등록 완료 시 추천 진입점을 제공하고 사용자가 켠 자동 추천은 등록한 데이터에 대해 실행한다. 화면 변화는 이후 질문에 최신 상태로 반영한다.
6. **AI insight canvas widget**: `kind: 'agent'`, datasetId, 선택 columns, prompt. 같은 데이터셋의 활성 교차 필터를 사용하며, 사용자의 명시적 생성/재생성 요청에서 worker가 통계와 설명을 생성·저장한다. 재열람은 저장 결과를 읽고 필터 변경은 조건 변경을 표시한다. 요청 취소/세대 확인으로 늦은 응답이 새 필터 설명을 덮지 않게 한다. 필터 범위·관측 행수·근사 여부·생성 시점을 표시하고 생성 중/빈 결과/실패를 구분한다. Markdown은 기존 안전한 렌더링 사용. 숫자는 도구 근거로만 설명, 인과관계/유의성은 통계 검정 없이 단정하지 않는다.
7. **Isolation**: 기존 workspace identity와 jobs scope를 사용한다. cluster에서 모델 호출·통계는 API pod가 아닌 worker에서 처리한다. 외부 공유 위젯은 persisted prompt/columns만 사용하고 grant/revision을 매 조회·poll에 재검증한다. 수신자가 원본 dataset ID, 임의 컬럼/프롬프트를 지정할 수 없다.

## API 계약 (구현 에이전트 공통)

- `GET /api/agent/status` → `{enabled:boolean, model:string|null, timeout_seconds:number}` (비밀 및 base URL 제외)
- `POST /api/agent/runs` → `{request_id:string, request:ChatRequest}`로 소유자·workspace에 묶인 서버 실행을 시작한다. `GET /api/agent/runs`와 `GET /api/agent/runs/{id}`로 이력/상태를 조회하며 `POST .../{id}/answer`, `/resume`, `/cancel`, `/complete`, `DELETE .../{id}`를 제공한다. 동일 request_id의 같은 입력은 기존 run을 재사용하고 다른 입력은 충돌로 거절한다.
- `POST /api/agent/chat` → `{message:string, context:ScreenContext, history?:[{role:'user'|'assistant',content:string}], model_id?:string, images?:string[], apply_changes?:boolean}` → 작업 또는 `AgentReply`. images는 사용자 첨부 base64 data URL로 최대 4개·각 2 MiB.
- `POST /api/datasets/{id}/agent-metadata` → `{columns?:string[], search?:string, offset?:number, limit?:number, filters?:CrossFilter[]}` → 작업 또는 메타데이터
- `POST /api/datasets/{id}/agent-insight` → `{columns:string[], prompt:string, filters:CrossFilter[]}` → 작업 또는 `InsightReply`
- `POST /api/shared-dashboards/{grant}/widgets/{id}/agent-insight` → `{filters:CrossFilter[]}` → scoped 작업/응답

`ScreenContext`에는 page, dataset_id, board_id, text, board snapshot, filters, analysis_config, widget_id, scope, chart, analysis_job_ids가 포함된다. text 최대 16000자, client context는 권한 증명이 아니다.

`AgentReply`는 message/proposals/tools/model/model_id/model_rationale/analysis_jobs 외에 `run_id`, `task_summary`, `task_references`, `question`, 진행/측정 정보를 포함할 수 있다. `question`은 ID·질문·최대 3개 추천 선택지·이유를 가진다. server run의 request/reply에는 복구에 필요한 목표·답변·화면 기준·결과 참조를 보존하며 API 키나 provider 내부 추론을 저장하지 않는다.

`AgentProposal`의 type은 chart, dashboard, update_chart, update_dashboard, set_filters다. 공통 title/reason/dataset_id/charts 외에 board_id/widget_id/revision/filters/scope 및 widget_updates를 사용한다. dashboard 생성은 최대 100개 위젯 한도 안에서 검증된 차트·분석·텍스트를 사용해 새 대시보드에 격자 배치하고 기존 대시보드를 덮지 않는다. chart는 1~100개 일반 차트의 빌더 모음 또는 대시보드 추가에 사용한다. update_chart는 한 차트 설정만 받는다. 빌더의 builder_batch는 전체 charts, active_index와 template/collection mode를 포함하며, client baseline과 task memory가 이 전체 상태를 비교한다. template은 공통 X와 Y별 차트이며 X 변경은 전체, Y 변경은 첫 Y에 적용한다. collection의 개별 편집은 현재 active_index에만 적용한다. 빌더가 처리할 수 없는 여러 원천·지표·보고서 위젯은 명시적으로 대시보드 경로로 안내한다. 제안 검증은 원천별 스키마를 한 번 읽어 재사용하고 실행 범위 안에서만 연결을 재사용한다. update_dashboard의 widget_updates는 기존 객체의 config/layout/placed만 부분 수정한다.

`GET/POST /api/ai-models`, `PUT/DELETE /api/ai-models/{id}`, `POST /api/ai-models/{id}/probe`로 모델을 관리한다. 등록부는 scope, name, base_url, model, 쓰기 전용 api_key, timeout_seconds, context_window, reasoning_effort, tags, priority, text_only와 서버 계산 vision_status/evidence/checked_at을 사용한다.

`InsightReply = {text:string, metadata:object, model:string, generated_at:string}`. metadata에 filter/rows/statistics/approximation 정보 포함.

에이전트 위젯 추가 필드: `agentColumns?:string[]`, `agentPrompt?:string`; config.title은 기존 위젯 공통 제목 필드.

## 의사코드

```text
on_dataset_registered(dataset):
  show_recommendation_entry(dataset)
  if user_enabled_auto_recommendation: ask_agent('차트와 피쳐를 추천', current_screen())

start_run(request, request_id, identity):
  validate_request_and_referenced_dataset(identity)
  persist_owner_scoped_run_with_pinned_inputs(request_id, request)
  submit_phase_once_via_existing_queue()

scheduler_tick(run):
  recheck_owner_membership_inputs_model_and_policy()
  if phase_finished: persist_reply_summary_references_and_question()
  if waiting_jobs and children_finished: enqueue_next_phase_once()
  if waiting_user or ready or paused: await_explicit_user_action()
  # Browser presence is not required for analysis/preparation continuation.

worker_chat(request):
  messages = [server_system_rules, bounded_history, untrusted_screen_context, user_request]
  proposals = []
  for step in bounded_tool_rounds:
    response = compatible_chat_api(messages, registered_tools, timeout, deadline)
    if response.tool_calls:
      for call in bounded_calls(response):
        args = validate_tool_arguments(call)
        result = scoped_tool_dispatch(call.name, args)
        messages += tool_result(result_without_raw_rows_or_secrets)
    else: return validated_reply(response.text, proposals, trace)
  return bounded_partial_reply_with_explicit_limit()

metadata(dataset, columns, filters):
  authorize_dataset(dataset)
  validate_columns_and_filters()
  if no_filters: reuse_registered_profile()
  scan_projected_lazy_parquet_with_filters()
  calculate_bounded_statistics_with_explicit_method_and_scope()
  return json_finite_values_only()

on_widget_filters_changed(filters):
  abort_previous_wait()
  compare_saved_basis_and_mark_stale(filters)

on_generate_clicked(filters):
  authorize_edit_and_current_inputs()
  reserve_workspace_hourly_call_budget()
  enqueue_insight_and_save_run(filters)

shared_insight(grant, widget, filters):
  access = authorize_grant_and_revision()
  widget = load_persisted_agent_widget(access)
  saved = authorize_saved_run_and_current_dataset_access(widget)
  return_sanitized_saved_explanation_with_basis(saved, filters)

```

## 자연어 생성·수정·분석 실행 확장

추천뿐 아니라 실제 작업까지 연결한다. 현재 화면 맥락에 대시보드 revision, 현재 객체 ID, 허용된 위젯 설정/위치, 활성 필터와 분석 설정을 포함한다. 서버는 이 client snapshot을 권한 증명으로 사용하지 않는다.

- `update_chart`, `update_dashboard` 도구는 대상 ID와 원래 상태를 명시한 검증된 변경 제안을 만든다. UI는 적용 시 현재 객체/revision과 비교하여 오래된 제안이나 읽기 전용 대상의 변경을 거부한다. 다른 객체와 데이터 연결을 암묵적으로 삭제하지 않는다.
- `run_analysis` 도구는 실제 기존 통계/마이닝 엔진 작업을 제출한다. 부모 에이전트 워커가 자식 분석 작업을 기다리지 않고 작업 핸들을 응답하여 큐 교착을 피한다. UI는 완료 결과를 표/차트로 보여주고 저장된 runId로 대시보드에 보낼 수 있다.
- `get_analysis_result`는 후속 대화에서 작업 상태와 계산된 집계 결과를 다시 조회한다. 개별 관측값·예측 행·산점도 원본 포인트는 모델에 전달하지 않는다.
- 현재 필터로 분석할 때 `sql_analysis.run(identifier, config, filters)`가 실제 소스에 검증된 필터를 적용한다. 관측 행 수와 provenance에도 범위를 남긴다. 필터를 무시하거나 전체 데이터 결과를 필터 결과처럼 설명하지 않는다.
- “이 차트 수정” 요청의 대상이 모호하면 객체 이름과 식별자를 모델에게 제공하고 선택을 유도한다. 모델이 존재하지 않는 객체를 수정하거나 임의 JSON을 저장할 수 없다.
- 차트 카드의 질문 버튼은 `widget_id`와 차트 설정을 범위로 하는 대화를 연다. 메인 패널은 대시보드 전체 범위로 동작한다. 사용자가 대화 범위를 항상 확인할 수 있게 제목/배지를 표시한다.
- `set_filters` 도구는 실제 스키마로 검증한 CrossFilter 제안을 생성한다. 적용은 기존 대시보드 교차 필터 상태에 통합하고 칩으로 표시한다. 같은 데이터셋의 차트·테이블·AI 객체에 일관되게 적용한다. 다른 데이터셋에 이름만 같은 열이 있다는 이유로 필터를 전파하지 않는다.
- 범주 값 확인이 필요하면 제한된 집계 빈도 도구를 사용한다. 원본 행 전체를 모델에 전송하지 않는다. 외부 공유에서는 기존 허용된 위젯/컬럼 범위를 넘어선 도구 호출을 허용하지 않는다.

```text
run_analysis_tool(dataset, config, filters):
  validate_dataset_columns_method_filters()
  child = submit_analysis_job(dataset, config, filters)
  return analysis_job_handle(child)  # no wait inside parent worker

apply_update_proposal(proposal):
  assert target_exists_and_is_editable()
  assert target_matches_original_snapshot()
  apply_validated_patch_via_existing_board_update()

on_analysis_job_finished(job):
  show_actual_metrics_tables_plot(job.result.analysis)
  enable_send_to_dashboard(run_id=job.id)
```

## 수용 기준

- 실제 호환 API request/response 형식은 fake HTTP provider로 검증한다. 키 미설정·timeout·invalid JSON·잘못된 도구·반복 상한·허구 컬럼·교차 workspace를 테스트한다.
- 메타데이터: 알려진 작은 데이터의 mean/median/std/distinct/null, 필터, 빈 데이터, 넓은 스키마, 근사 표시, join/pivot 경로 테스트.
- 제안 적용과 분석 객체는 기존 viewer 권한, 저장 검증, 외부 공유 sanitizer/poll의 범위를 지킨다.
- 브라우저로 채팅 → 제안 → 차트/대시보드 적용 → 필터 변경 표시 → 명시적 AI 객체 재생성 흐름과 양 테마를 검증한다.
- 실제 외부 모델 키가 없으면 라이브 모델 검증 완료라고 표기하지 않는다. 샘플 설명을 실 모델 결과처럼 표시하지 않는다.

## 초기 구현 시점 검증 기록

아래 수치와 브라우저 시나리오는 초기 구현 당시 기록이다. 현재 저장 설명 계약은 [구현 상태](../product/result-contracts.md), 재현 명령은 [개발 안내](../development/README.md)를 따른다.

- 백엔드 전체 회귀 검사: **366 passed, 35 skipped**. 생략 항목은 별도 인프라를 요구하는 기존 cluster 검사다.
- 프런트엔드: **11개 테스트 파일 통과**, TypeScript/Vite production build 통과. 기존 대형 번들 경고는 남아 있다.
- 로컬 HTTP/HTTPS 시험 모델 서버를 실제 네트워크로 구동하여 FastAPI → 작업 큐 → 메타데이터 도구 → 차트/수정/필터 제안 → 필터 적용 분석 자식 작업, 모델 등록/지원 판정 → 텍스트/이미지 요청 형식을 검증했다. 실제 상용 모델 추론 품질이나 운영 cluster 부하 검증을 의미하지 않는다.
- Chromium 모의 API 검사: 차트 범위 질문, 대시보드 부분 수정, 자연어 연동 필터와 AI 설명 갱신, 늦은 응답 무시, 분석 결과 표시/대시보드 전송/후속 작업 ID, viewer 변경 차단, 외부 공유의 필터 전용 요청, 모델 선택·설정·이미지 첨부·대화 유지. 런타임 오류 0개.
- 모델 설정 UI 별도 검사: 개인/공용 관리 권한, 생성/수정/삭제/재검사, 오류 시 입력 유지, 빈 키 수정 시 기존 키 유지, timeout 120초 저장, text_only/token_parameter 설정, 키 표시·브라우저 저장 방지, 키보드 조작.

브라우저 재현: `scripts/agent-qa.py`. 통신 통합 검사: `backend/tests/ai/test_agent_http_integration.py`. 운영 설정: [AI 운영 안내](../operations/ai-agent.md).


차트 제안은 `chart_catalog`로 47종의 입력 역할과 시간축·시간 집계·시간대 계약을 조회합니다. `supported_features`는 기능 개수·분야와 상세 카탈로그 도구 포인터를 제공합니다. 입력·파라미터의 전체 계약은 `chart_catalog`와 `analysis_catalog`에서 별도로 조회하며, 같은 카탈로그를 결합 응답에 중복하지 않아 기존 64,000자 도구 응답 한도를 유지합니다. 실행과 제안 검증은 `features/visualization/contracts.py`를 공유하며 날짜처럼 보이는 문자열을 시간 좌표로 허용하지 않습니다. [차트 가이드](../product/charts.md)의 제한과 근사 여부를 설명해야 합니다.

## UI 실행 신뢰성

- 검증된 `apply_visualization` 결과가 있으면 해당 명령 검증 직후 즉시 반환한다. 해당 응답에서 뒤에 나열된 도구는 실행하지 않으므로 메타데이터·분석 도구를 먼저 완료해야 한다. 실행 결과 전달을 위한 추가 모델 호출을 하지 않으므로 후속 답변 timeout이 이미 준비된 변경을 유실시키지 않는다. 한 응답에는 적용 명령 하나만 허용한다.
- 클라이언트는 응답 시점의 최신 적용 함수와 권한을 사용한다. 페이지·데이터셋·선택 위젯·설정·필터·대시보드 내용 변경을 검사하고, 데이터셋을 비동기로 읽은 뒤에도 다시 검사한다. 취소 신호는 해당 읽기까지 전달된다.
- 화면 내용이 같고 자동 저장으로 revision만 증가한 경우에는 클라이언트 적용을 허용한다. 실제 내용 변경은 차단한다. 클러스터 도구에서도 권한 확인 후 최신 서버 스냅샷의 이름·위젯이 요청 맥락과 같을 때만 버전 차이를 허용한다. 실제 저장의 revision 비교와 권한 검증은 유지한다. 차트 수정으로 데이터셋을 바꿀 수 없다. 빌더 필터는 `chart.cross_filters`, 대시보드 연동 필터는 `set_filters` 유형의 적용 명령을 사용한다. 명시적 대시보드 필터 적용은 꺼진 위젯 연동을 활성화한다.
- 후속 대화는 실제 UI 적용 결과(`applied`, `failed`, `not_applied`)을 포함한다. 원본 오류·데이터 행은 포함하지 않는다. 자동·수동 적용 모두 상태를 기록하고 이미 적용한 제안의 중복 적용 버튼을 숨긴다.
- 빌더 설정과 일시적 필터 적용은 서버 자산 저장과 구분한다. agent 대시보드 생성/수정은 기존 revision 기반 저장 응답을 확인한 뒤 적용 완료로 처리한다. 서버가 반환한 application_id로 새 보드/위젯 ID를 안정화해 재적용 중복을 줄인다. 서버 run의 `ready`는 게시 전 검토 대기이며 `completed`는 클라이언트 적용 확인을 포함할 수 있다. 권한·revision 충돌을 우회하지 않고 실패한 게시 결과는 다시 검토한다.
- 잘못된 도구 인자는 모델에 필드 경로·오류 유형·복구 안내를 돌려준다. 원본 입력값이나 예외 문자열은 노출하지 않는다. 텍스트로만 “완료”를 답한 모델은 UI를 바꾸지 못하며 채팅은 변경 없음 상태를 표시한다.


추천 질문은 고정 프런트엔드 문구가 아니라 `PromptRequest` → `agent_prompts` 작업 → tools 없는 모델 호출로 생성한다. 0~3개·각 240자 제한, 최근 6턴의 축약 텍스트, 현재 화면 및 읽기 권한을 사용한다. 추천 응답은 UI 실행 명령으로 해석하지 않는다. 패널의 디바운스/최소 요청 간격/취소 처리로 이전 화면의 추천이 늦게 표시되지 않게 한다. 출력 예산은 제공자 기본값을 사용하고 잘린 도구 호출은 실행하지 않는다.

## 분석 완료 후 자동 이어가기

기본 채팅 UI는 `/api/agent/runs`로 서버 실행을 시작한다. 한 run은 여러 `agent_chat` 작업과 분석/전처리 자식 작업을 조정한다. `continuation.job_ids`를 반환한 부모 작업은 종료하고 run은 `waiting_jobs`로 전환한다. cluster dispatcher 또는 local scheduler가 자식 작업 종료를 확인한 뒤 원래 목표·저장 요약·실제 작업 ID로 다음 phase를 제출한다. 대기 중 parent worker를 점유하지 않는다. 기존 `/api/agent/chat`·클라이언트 continuation 경로는 호환 API로 유지한다. 실패/취소된 자식 작업도 결과 조회 도구로 확인해 복구하거나 설명한다.

모델은 `get_analysis_result`로 실제 계산된 요약을 읽고, `apply_visualization`의 `analysis_widgets`에 실제 job ID·표시 방식(summary/plot/table)·표 인덱스를 지정할 수 있다. 서버는 작업 접근 권한, 성공 상태, 데이터셋 일치, 표시할 결과 존재 여부를 검증한다. 차트와 분석 객체는 기존 대시보드 배치/저장 경로를 함께 사용한다. 분석 결과는 저장된 실행 결과이며 필터 변경 시 자동 재학습하지 않는다.

자동 이어가기는 최대 8회이며 마지막 요청에서는 새 분석/전처리 제출을 제외한다. 브라우저가 닫혀도 서버는 분석과 제안 생성을 이어갈 수 있다. 실제 화면 변경·대시보드 게시는 접속한 클라이언트가 원래 화면 기준과 권한을 확인한 뒤 수행한다. 클라이언트가 없거나 기준이 달라지면 계산·제안을 `ready`에 보존하고 최근 작업에서 검토한다. 명시적 취소는 후속 phase를 중단하며 이미 제출된 자식 분석은 별도로 남을 수 있다. 개별 요청의 도구 한도·timeout·사용량 제한은 유지한다.


UI의 `AgentHost`는 하나의 React portal 컨테이너를 우측 패널·플로팅·동일 출처 별도 창 사이에서 이동한다. 표시 전환으로 대화/입력/진행 중 요청을 재마운트하지 않는다. 별도 창은 부모 서비스 창에 연결된 보조 UI이며 독립 세션이 아니다. 스타일과 테마를 복사하고 정상 창 닫힘 시 부모 패널로 반환한다. 우측 패널은 모달이 아니므로 작업 화면으로 키보드 초점 이동을 제한하지 않는다.

## 공개 작업 계획과 단계별 실행 맥락

`plan_task`는 1~6개의 짧은 공개 작업 단계를 받는다. 기존 typed tool 루프에서 모델이 도구 결과를 읽고 다음 도구를 선택하며, 검증 실패 시 복구 지침을 전달한다. 내부 추론 원문(`reasoning_content`)은 진행 내역이나 최종 API 응답에 복사하지 않는다. 계획은 모델이 작성한 의도이며 실행 근거와 구분한다.

`features/agent_progress.py`는 모델 단계, 계획, 도구 시작, 결과 확인, 오류, 분석 대기를 요청당 최대 64개 이벤트로 기록한다. 원시 인자·예외·데이터 행 대신 허용된 집계와 고정 요약을 사용한다. 로컬 큐에서는 ContextVar로 현재 작업에 연결하고, 클러스터에서는 현재 워커의 lease/fence 및 계정 검증 후 작업 결과의 `progress`를 갱신한다. 토큰마다 DB를 쓰지 않는다. 최종 응답에는 동일 내역이 포함된다.

기본 UI는 서버 run polling으로 실행 내역을 갱신한다. 서버는 phase 전환 시 공개 진행·자식 결과 참조를 보존한다. 기존 클라이언트 continuation 경로도 최근 24개 이벤트를 최대 8,000자로 전달하는 계약을 유지한다. 원래 사용자 목표와 실제 분석 작업 ID도 유지한다. UI는 펼침식 내역과 마지막 이벤트 요약을 표시한다. 서버의 명령 검증은 UI 적용 성공이 아니며, 실제 적용 여부는 기존 클라이언트 결과 표시로 확인한다. 취소/화면 변경/실패 시 마지막 이벤트를 완료로 해석하지 않는다. 모델 호출 12회·도구 24회 및 분석 continuation 제한은 유지한다.

검증: `backend/tests/ai/test_agent_progress.py`(계획→검증 실패→복구→실제 집계 맥락, 실행 중 조회, 추론 원문 비노출, 만료 lease 차단), `frontend/tests/ai/agentWorkflow.test.mjs`(분석 대기 후 계획/결과 맥락 유지), `tools/improvement_acceptance.py --agent-only`(결정적 모델 대역과 실제 API·분석·UI).

## 데이터 관계 도구

`dataset_relationships`는 워크스페이스의 저장된 키 매핑과 방향을 읽고, `recommend_relationships`는 선택 데이터셋의 메타데이터로 후보를 반환합니다. 모델 변경은 데이터 관계 모델 UI에서 검토·저장합니다. 대시보드 차트·표는 관계 경로를 통한 서버 필터를 지원하지만, 저장된 AI 인사이트와 분석 스냅샷은 자동 재생성되지 않습니다.

## 불완전한 대용량 스키마와 보고서 생성

- 채팅 시작 시 권한을 확인한 데이터셋의 캐시 개요를 제공한다. `dataset_overview`는 전체 스키마의 타입별 개수와 수치·시간·범주 역할을 고르게 포함한 최대 32개 컬럼을 반환한다. 앞쪽 컬럼만 읽지 않고 결측이 적고 변화가 있는 컬럼을 우선한다. 원본 행이나 문자열 예시는 전달하지 않는다. 생략된 컬럼은 검색·페이지 조회할 수 있음을 명시한다.
- `recommend_analysis_features`는 UI와 동일한 전체 컬럼의 저장 통계·분석별 순위를 사용한다. 후보 근거와 추천 반환은 최대 32개로 제한하며 원본 스키마의 앞 32개만 평가하는 것이 아니다. 목표·그룹 등 역할의 동시 유효 행 수는 추가 집계한다. 필터 없는 통계임을 표시한다.
- `validate_analysis`는 UI 사전 검증을 재사용한다. 원본 입력 조건 검증이며 필터 적용 후 행 수는 달라질 수 있다. 기술통계는 문자·날짜도 허용한다.
- 차트 입력 검증 실패 시 안전한 계약 오류와 도구별 복구 지침을 제공한다. 임의 예외 내용·토큰·서버 주소는 반사하지 않는다. 분석 결과 도구는 이용 가능한 summary/plot/table 종류와 실제 테이블 인덱스도 제공한다.
- 일부 분석 실패는 전체 대시보드 생성 실패를 뜻하지 않는다. 실패 이유를 확인하고 성공한 분석과 적합한 집계 차트로 구성을 이어가도록 지시한다. 실패한 분석의 결과를 꾸미거나 해당 작업을 위젯으로 연결하지 않는다.

`features/datasets/statistics.py`가 통계 완전성·버전 및 최초 보강을 관리한다. 로컬 요청은 제한된 수의 프로세스 내부 잠금으로 합치며, 클러스터는 워크스페이스·물리 버전별 PostgreSQL advisory lock으로 여러 pod의 중복 생성을 막는다. 이 잠금은 일반 조회 풀과 별도 세션을 사용해 대기 요청이 조회 풀을 점유하지 않으며, 세션 종료 시 해제된다. 성공한 통계만 저장하고 실패는 다음 요청에서 재시도한다. 기존 데이터 일괄 재등록이나 원본 복사는 필요하지 않다.

검증: `backend/tests/data/test_column_statistics.py`는 두 실행 엔진, 캐시 무스캔 재사용, 기존 프로파일 보강, 동시 최초 요청, 온라인 버전 갱신과 잠금을 검사한다. `backend/tests/ai/test_dashboard_recovery.py`는 30,000행·300컬럼에서 뒤쪽 30개 완전한 수치 컬럼 추천 → 실제 기술통계 → 결과 조회 → 차트와 분석 위젯을 포함한 대시보드 명령 검증을 수행한다. 모델 응답은 결정적 대역이므로 운영 GLM/DeepSeek의 출력 품질을 보장하지 않는다.


## 워크스페이스 보고서 실행

워크스페이스 전체 요청에는 `list_datasets`를 `next_offset`이 없을 때까지 조회하고 관련 소스의 `dataset_overview`, 관계 그래프와 분석 카탈로그를 읽도록 안내한다. 전체 데이터의 원본 행을 모델에 넣지 않는다. overview는 캐시된 전체 컬럼 통계를 기반으로 균형 있게 선택한 요약과 `version_id`를 제공한다. 사용하지 않은 소스는 이유를 설명하며 의미가 다른 데이터셋을 무조건 합치지 않는다.

대시보드 제안의 `chart_dataset_ids`는 `charts`와 같은 순서/길이로 지정한다. 생략 시 기존 단일 `dataset_id`를 사용한다. 분석 위젯도 개별 `dataset_id`를 가질 수 있다. 모든 소스의 접근 권한·실제 컬럼과 완료된 분석의 소속을 서버가 확인한다. `report_notes`는 최대 4개의 Markdown 설명 위젯이며 상단 전체 폭으로 배치하고 차트/분석은 그 아래에 배치한다. 서로 다른 데이터셋 간 필터 연동은 저장된 관계 매핑이 필요하다.

`run_preparation`은 명시적 적용/자동 이어가기 요청에서만 노출한다. 현재 원본 버전에 고정한 GUI 또는 GUI DAG(Join/Concat 포함)를 기존 prepare worker에 제출한다. 원본 수정 없이 새 데이터셋을 생성한다. Python 노드는 자동 보고서 실행에서 거부하며 기존 격리 전처리 화면에서 사용한다. `get_task_result`는 완료 후 실제 결과 데이터셋 ID를 반환하고 모델은 그 메타데이터를 다시 읽는다. 현재 필터가 있는 자동 전처리는 모호한 범위 적용을 피하기 위해 거부한다.

개별 agent_chat 작업마다 최대 3개의 분석/전처리 job을 제출하고 서버 run scheduler가 완료를 확인한 뒤 원래 요청과 실제 job ID를 가지고 최대 8회 이어간다. 대기 중 worker를 점유하지 않는다. 기존 분석용 필드 `analysis_jobs`/`analysis_job_ids`는 호환성을 위해 준비 작업도 운반한다. run의 후속 요청 context는 최대 32개 ID를 전달하며 구조화 참조 원장은 별도 한도를 유지한다. 마지막 회차에서는 새 작업 제출을 제외한다. 종료·실패한 작업 결과는 기존 작업 이력에 남는다.

모델별 `context_window`(기본 1,048,576, 범위 8,192~2,097,152)를 저장한다. 입력 컨텍스트가 80% 이상이면 작업을 요약한다. 검증된 결과·참조·사용자 결정은 유지한다. 출력 제한 매개변수는 전송하지 않는다.

자유 형식 작업 요약과 별도로 `features/agent_support/references.py`가 구조화된 참조 원장을 보존한다. 허용된 도구 이름과 실제 JSON 결과 필드에서 데이터셋/물리 버전, 작업 ID·상태, 대시보드/위젯 대상과 revision만 수집한다. 모델 문장·내부 추론에서 ID를 추측하거나 임의 문자열을 검색하지 않는다. `compact_messages`는 원장을 별도 메시지로 유지하므로 모델 요약이 ID를 생략하거나 여러 번 재요약해도 참조가 사라지지 않는다. 기존 버전과 새 버전은 모두 남으며 이전 제출 영수증으로 완료 상태를 대기 상태로 되돌리지 않는다. 제안의 대시보드/위젯은 `target`이며 저장 완료를 뜻하지 않는다.

참조 원장은 자유 요약의 모든 의미·수치가 정확하다는 보장이 아니고 접근 권한도 부여하지 않는다. 실제 사용 시 자산/작업 권한과 버전을 다시 확인한다. 원장은 최대 2,048개/256,000 UTF-8 byte이며 초과·손상 시 임의로 삭제하지 않고 중단한다. 요약 실패 시 원래 메시지와 체크포인트는 변경하지 않는다. `test_compaction_references.py`는 ID를 전부 생략한 모델 요약, 반복 요약, 실패 결과 상태, 원장 크기 제한, 내부 추론 제외와 원본 보존을 검사한다.

OpenAI 호환 API에는 공통 tokenizer가 없으므로 최초 호출은 UTF-8 byte 기반의 보수적 토큰 추정과 이미지별 예산을 사용한다. 이후 공급자가 `usage.prompt_tokens`를 반환하면 해당 사용량에 추가 메시지의 보수적 비용을 더한다. 따라서 모든 공급자의 정확한 토큰 수 80%를 측정하는 구현은 아니며, 일찍 요약될 수 있다. 실제 모델의 한도를 UI에 정확히 등록해야 한다. 이미지만의 토큰 비용도 공급자별로 다르다.

요약은 도구 없는 같은 모델 호출이며 이미지 원문·내부 추론을 요약 입력에서 제외한다. 큰 기록은 최대 24개 조각으로 나누어 누적 요약하고 요약 요청 자체의 예산도 확인한다. 요약 출력이 잘리거나 비어 있으면 실패 처리하고 기존 맥락으로 다음 도구를 실행하지 않는다. 요약 후에도 도구·화면·출력 예산이 너무 크면 컨텍스트/출력 설정 또는 화면 범위를 조정하도록 안내한다. 요약 호출에도 기존 사용량 제한·취소·무응답 timeout이 적용된다.

요약 이후 대화의 전송 보호 한도는 512턴이다. 서버 run은 원래 요청·명시적 답변·모델 식별·입력 버전·요약·구조화 참조와 phase 결과를 저장한다. 브라우저 새로고침 후 최근 작업에서 진행 상태와 질문·결과를 복구할 수 있다. 이는 모든 채팅 메시지와 provider 내부 추론을 무제한 저장하는 대화 아카이브가 아니다. 실행·이력 보존 한도와 `ready`의 게시 경계는 아래 서버 실행 계약을 따른다.

영속 run 추가 전의 과거 검증 기록: AI 백엔드 159개, 프런트엔드 AI 27개 테스트와 웹 빌드 통과. 당시 검증은 다중 데이터셋 권한/매핑, 원본 보존 전처리, Python 자동 실행 거부, 준비 완료 후 실제 출력으로 대시보드 제안, 도구 컨텍스트 축소와 프로토콜 보존을 포함한다. 제공자 응답은 테스트 대역이며 실제 GLM/DeepSeek 서버의 도구 선택 품질을 보장하지 않는다. 현재 서버 run의 별도 검증 범위는 아래 관련 테스트와 최신 검증 문서를 따른다.


## 사용자 질문과 응답 대기

`ask_user`는 필요한 판단이 도구만으로 해결되지 않을 때 쓰는 종료형 도구다. 질문, 질문 이유, 최대 3개 선택지(첫 번째 추천)를 반환하며 자유 입력은 항상 가능하다. 모델이 선택지를 내놓은 것은 사용자 동의가 아니다. 질문 이전에 공개 작업 요약을 만들고 `waiting_user` 진행 상태와 질문 ID를 반환한다. 같은 응답의 뒤쪽 도구는 실행하지 않는다. 요약 실패 시에도 뒤쪽 도구를 실행하지 않는다.

클라이언트는 질문을 채팅 카드로 표시한다. 기본 서버 run에서는 추천 선택 또는 직접 입력을 `/runs/{id}/answer`로 제출한다. 서버가 원래 목표·누적 `user_answers`·요약·모델·입력 버전·작업 참조를 유지하고 다음 phase를 접수한다. 같은 질문에 같은 답변 재전송은 기존 상태를 반환하고 다른 답변은 충돌로 거절한다. 이미 답한 질문을 자동 추천으로 대체하지 않는다. 화면이 바뀌어도 저장된 작업 맥락의 질문을 복구할 수 있지만 기존 대시보드 변경의 최종 적용은 원래 기준과 비교한다. 호환 클라이언트 전용 질문은 기존 화면 변경 시 재개 차단을 유지한다.

질문·답변은 owner/workspace별 서버 run에 저장하며 패널 숨김·페이지 새로고침 후 최근 작업에서 복구한다. `waiting_user`에서는 사용자가 답할 때까지 도구를 실행하지 않는다. 보존 기간이 지나면 질문 대기 이력도 삭제될 수 있으므로 무기한 대기를 보장하지 않는다. 요약·참조·답변은 권한을 부여하지 않으며 조회·재개·도구 호출·실제 게시에서 현재 접근 권한을 검증한다.

검증: `test_questions_compaction.py`는 80% 경계, 모델 요약 실행, 내부 추론 제외, 질문 뒤 도구 중단, 답변 재개, 요약 실패 차단을 검사한다. 모델 설정 저장/기존 설정 기본값과 프런트엔드 요약 이후 대화·작업 대기 테스트도 포함한다. `tools/agent_questions_browser.py`는 결정적 API 대역으로 추천 선택·직접 답변·연속 질문·원래 목표 유지·컨텍스트 설정 UI를 확인한다. 실제 외부 모델 서버의 요약 충실도를 인증하는 테스트는 아니다.


## 서버 실행·재개·게시 경계

`backend/app/agent_runs.py`는 기존 큐 위의 작은 상태 머신이다. 별도 워크플로 엔진을 설치하지 않는다. local은 SQLite와 단일 API 프로세스의 scheduler/thread pool, cluster는 PostgreSQL과 dispatcher/Celery/outbox를 사용한다. `agent-runs-v1` migration이 필요하며 전체 필수 migration은 공통 registry readiness로 확인한다.

| 상태 | 의미·다음 동작 |
| --- | --- |
| `queued` / `submitting` | phase 접수 준비·안정적인 key로 기존 큐 제출 |
| `running` | 활성 agent_chat 작업 실행, 단계별 공개 진행 확인 |
| `waiting_jobs` | 분석/전처리 자식 작업 대기; scheduler가 결과를 확인하고 이어감 |
| `waiting_user` | 질문 보존·사용자 답변 대기 |
| `ready` | 검증된 제안이 준비됨; 게시·화면 적용 전 검토 대기 |
| `paused` | 실패·예산·접근 변경 등으로 정지; 원인 해결 후 명시적 재개 |
| `completed` / `cancelled` | 실행 완료 또는 명시적 취소 |

run은 owner와 workspace에 묶이고 revision/phase로 동시 갱신·오래된 실행을 검사한다. 분석/전처리 제출은 run과 정규화한 도구 입력·고정 데이터 버전으로 안정적인 key를 만들어 기존 작업을 재사용한다. 각 phase의 agent_chat도 안정적인 key를 사용한다. 이를 무제한 exactly-once 실행 또는 모든 외부 부작용의 원자성 보장으로 해석하지 않는다.

브라우저 없이 진행할 수 있는 범위는 도구 분석·전처리와 제안 준비까지다. 복구한 제안은 최근 작업에서 확인하고 현재 권한·원래 화면/보드 기준과 비교한 뒤 적용한다. `ready`를 보고 대시보드가 이미 게시됐다고 판단하지 않는다. 새 대시보드/위젯 ID는 application_id에서 안정적으로 구성하며 보드 저장은 기존 서버 저장과 revision 검사를 사용한다. 빌더 설정·일시적 필터는 여전히 화면 상태다.

local 서버가 종료되면 이미 실행 중이던 native 연산을 되살리지 않는다. 시작 시 중단된 로컬 job을 실패로 정리하고 연결된 run은 `paused`가 된다. 최근 작업에서 원인을 확인한 뒤 명시적으로 재개한다. cluster는 기존 lease/outbox 복구를 재사용하지만 삭제된 모델·권한 회수·만료된 결과를 자동으로 다른 모델/데이터로 대체하지 않는다.

워크스페이스 AI 정책의 실행 예산은 기본 모델 호출 128회·총 8,000,000토큰이며 요약 호출도 포함한다. 모델 호출 전 예상 사용량을 예약하고 공급자의 유효한 total_tokens가 있으면 보정한다. 모델별 1M 컨텍스트/80% compact와 전체 run 예산은 서로 다른 한도다. 요청당 12회 모델·24회 도구 한도도 유지한다. 기본 이력 보존은 30일이고 관리자 정책에서 변경한다. 활성 실행은 삭제 대상에서 제외하며 `ready`, `waiting_user`, `paused`를 포함한 비활성 이력은 마지막 변경 이후 보존 기간이 지나면 정리된다. 이력 삭제는 별도 생성 데이터셋/대시보드의 삭제 정책을 대체하지 않는다.

현재 검증 근거는 `backend/tests/ai/test_agent_runs_contract.py`, `test_questions_compaction.py`, `test_compaction_references.py`와 [실제 API 경로 계약 E2E](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/agent-contract-e2e.md)를 함께 확인한다. 과거 테스트 개수와 이번 구현의 전체 테스트 수를 합산하지 않는다. 결정적 SSE/provider 대역은 전송·도구·저장 계약의 근거이며 운영 모델의 분석 품질 보증은 아니다.

### 긴 분류 클래스명 조회

`get_analysis_result`는 권한 확인된 같은 저장 실행에서 `class_offset`(정수 ≥0, 기본 0), `class_limit`(1–20, 기본 20)로 클래스명 페이지를 조회합니다. 긴 클래스명 때문에 전체 응답이 제한을 넘으면 `class_labels: [{class_index, label}]`에 원문을 그대로 보존하고 페이지 크기만 줄입니다. `class_label_summary.next_offset`을 다음 요청의 `class_offset`으로 넘깁니다. 이 요약에는 전체 클래스 수, 요청/반환 수, 앞/뒤 누락 수, 다음 위치, `labels_truncated:false`, 같은 저장 실행이라는 범위를 기록합니다. 이름을 잘라 같은 클래스로 취급하거나 응답 크기 제한을 올리지 않습니다.

페이지 모드의 혼동행렬은 최대 20×20 전체 개수를 유지하며, 행은 실제 클래스 인덱스, 열은 예측 클래스 인덱스입니다. 이름 매핑은 조회 페이지를 사용합니다. 이진 분류의 관심 클래스도 같은 전역 인덱스로 식별합니다. 짧은 이름의 기본 조회는 기존 전체 이름 형식을 유지합니다. 비기본 클래스 페이지와 진단 선택을 동시에 요청하거나 비분류 분석에 적용하면 422로 안내합니다. 재학습·원본 관측·예측 행·개인 모델 상태를 새로 조회하지 않습니다. 선택 공유된 분류 혼동행렬은 허용된 그림 필드만 전달합니다.

클래스명 **하나만으로도** 응답 한도를 넘으면 `label`을 부분 문자열로 바꾸지 않습니다. 해당 인덱스에 `status: unavailable_label_budget`, 원래 `character_count`, 이유와 같은 권한의 앱/분석 실행 API에서 확인하는 방법을 전달합니다. `returned_exact_labels`와 `unavailable_labels`를 따로 기록하며, 이 항목도 한 인덱스를 소비하므로 다음 페이지로 진행할 수 있습니다. 혼동행렬·평가·클래스 개수는 유지합니다. 관심/비관심 클래스가 너무 길 때 진단 응답도 클래스 인덱스·역할·확률 열을 보존합니다. Agent의 `validate_analysis`도 같은 방식으로 유효 상태·선택 범위의 건수·클래스 순서를 유지하고 이름만 명시적으로 조회 불가 처리합니다. 일반 UI/API의 원래 이름과 저장된 모델·분석 결과는 변경하지 않습니다.

### 저장된 시뮬레이션 결과

`get_analysis_result`는 저장된 시뮬레이션의 기존 마커와 설정·결과를 검증한 뒤 `scenario_output.kind: stored_hypothetical`을 제공합니다. 기본 조회에는 계산된 **기준/변경 두 경우만** 포함합니다. 수치 예측 또는 전역 클래스 인덱스별 확률, 공동 지원 상태, 학습 범위 밖 여부, 원본 실행 참조와 생성 시각을 전달합니다. 긴 클래스명은 같은 인덱스 페이지·조회 불가 상태를 재사용합니다. 원본 모델의 평가 근거는 보존하지만 이를 가상 입력의 정확도·신뢰수준·인과효과로 표현하지 않습니다.

Agent 기본 응답에 전체 시뮬레이션 입력, 모델 상태, 과거 예측 행, 민감도 곡선/격자 행을 추가하지 않습니다. 선택 공유한 그림은 별도 허용 목록을 사용합니다. 검증된 저장 시뮬레이션에 한해 확률 곡선 최대 51×20 또는 표면 최대 21²를 허용하고, 일반 분류 결과의 혼동행렬 검사와 구분합니다. 임의 분류 산점도를 시뮬레이션으로 간주하거나 상위 실행의 비공개 상태를 공유하지 않습니다. 다시 읽기·대시보드 저장·공유로 모델을 새로 학습하지 않습니다.

## 워크스페이스 연결 분석

`discover_workspace_relationships`는 전체 인벤토리와 키 후보를 페이지로 탐색합니다. `inspect_relationship`는 원시 값 없이 키 일치·중복·누락의 범위가 명시된 근거를 반환합니다. `plan_connected_analysis`는 저장된 관계의 분석 기준·경로·버전을 검증하고, `run_connected_analysis`가 간결한 실행 인자를 서버에서 준비 DAG로 컴파일해 기존 준비 작업으로 제출합니다. 분석 데이터 생성 권한·후속 작업 재개·참조 보존은 `run_preparation`과 동일합니다. 넓은 스키마의 전체 레시피를 모델 컨텍스트에 넣지 않습니다. [상세 구조](workspace-intelligence.md)와 [사용법](../product/connected-analysis.md)을 참고하세요.
