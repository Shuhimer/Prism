# 텍스트 기반 분석 에이전트 설계

## 목적과 기존 구조

React 화면 상태 → FastAPI → 로컬 작업 큐 또는 Celery/PostgreSQL 작업 큐 → Polars/보조 DuckDB → Parquet 구조를 유지한다. 대시보드는 로컬 모드에서는 SQLite, cluster 모드에서는 PostgreSQL의 revision 기반 서버 저장을 사용한다. 외부 공유는 별도 grant 경로로 원본 데이터 접근을 제한한다.

AI는 OpenAI 호환 `/chat/completions`의 text + function tools를 사용한다. API 키와 base URL은 서버 환경 또는 권한이 있는 모델 등록 화면에서 설정하며 채팅 도구 인자로 받지 않는다. 저장된 키는 조회 응답·작업 payload·로그에 포함하지 않는다. 기본 응답 중단 대기 시간은 60초이며 모델별 1~3600초로 변경 가능하다. 채팅·인사이트·추천 프롬프트는 SSE로 수신하며 답변·추론·도구 인자 조각이 들어오면 대기 시간을 갱신한다. 전체 생성 시간으로 종료하지 않는다. 도구 실행에는 별도 제한을 유지한다. 미설정 상태에서는 기존 기능을 그대로 제공하며 AI 설정 필요 상태를 명시한다.

최종 요구에 따라 서버 환경 단일 설정 외에 **관리자 공용/사용자 개인 모델 등록부**를 지원한다. 등록 UI는 base URL과 쓰기 전용 API 키를 받되 키는 서버에서 암호화하여 저장한다. 조회 응답과 작업 payload에는 복호화한 키를 포함하지 않는다. 모든 내부 기능은 텍스트 모델과 도구 호출만으로 동작한다. 멀티모달은 선택 사항이며 텍스트 질의에도 명시적으로 선택할 수 있다. 사용자가 이미지를 첨부하면 지원이 확인된 멀티모달 모델만 선택한다. 화면 이해를 위해 이미지 캡처를 요구하지 않는다.

등록 시 모델 정보와 bounded 시험 요청으로 멀티모달 지원을 판정하고 지원/미지원/확인 불가, 판정 근거·시각을 저장한다. 호환 API에는 보편적인 capability 규격이 없으므로 이름만으로 지원을 확정하지 않는다. 자동 라우터는 접근 가능한 모델 중 입력 종류·분석 작업 태그·우선순위를 기준으로 선택하고 이유를 표시한다. 개인 모델은 동일 workspace+subject만, 공용 모델 관리는 서버 지정 관리자만 허용한다. 등록부와 암호화 키는 API/worker pod에서 공유해야 한다.

## 구성

1. **Metadata tool**: 기존 등록 프로파일(컬럼, 자료형, 결측, distinct, mean/min/max)을 재사용한다. 필요한 열만 요청하고 std/median을 추가한다. 대규모 입력의 median은 bounded sample/근사임을 명시하고 원본 전체를 pandas로 적재하지 않는다. 필터 통계는 동일 CrossFilter 검증과 데이터 실행 엔진을 사용한다. 검색/offset/limit으로 300개 이상 피쳐도 탐색한다.
2. **Agent runner**: 서버가 관리하는 system prompt, 제한된 tool loop, Pydantic 도구 인자 검증, 호출 횟수·시간·출력 크기 상한. 메타데이터/사용자 문서/화면 텍스트는 비신뢰 데이터로 취급한다. 임의 Python/SQL/URL/파일/셸 실행 도구는 제공하지 않는다.
3. **Control tools**: 데이터 목록, 메타데이터, 현재 화면 설명, 차트 추천/설정 검증, 대시보드 초안 작성, 지원 기능 안내. 명시적 생성·수정·필터 요청은 `apply_visualization`으로 검증해 현재 UI에 자동 반영하고, 추천·초안은 `propose_visualization`으로 반환해 적용 버튼으로 반영한다. 클라이언트가 `apply_changes`를 허용한 경우에만 자동 적용 도구를 노출한다. 모델이 직접 공유 권한이나 데이터 삭제를 변경하지 않는다.
4. **Text screen context**: DOM 전체나 스크린샷 대신 페이지, 선택 데이터셋, 차트 설정, 대시보드 제목·객체 종류/배치, 활성 필터, 분석 방법을 구조화하고 사람이 읽는 텍스트로 직렬화한다. 화면에 표시되지 않은 데이터 행, 토큰, 연결정보는 제외한다. UI에서 실제 전달 맥락을 확인할 수 있다.
5. **Agent panel**: 일관된 오른쪽 패널, 질문/응답/실행 도구와 제안 표시, 로딩·오류·취소/재시도. 등록 완료 시 추천 진입점을 제공하고 사용자가 켠 자동 추천은 등록한 데이터에 대해 실행한다. 화면 변화는 이후 질문에 최신 상태로 반영한다.
6. **AI insight canvas widget**: `kind: 'agent'`, datasetId, 선택 columns, prompt. 같은 데이터셋의 활성 교차 필터를 사용하며, 사용자의 명시적 생성/재생성 요청에서 worker가 통계와 설명을 생성·저장한다. 재열람은 저장 결과를 읽고 필터 변경은 조건 변경을 표시한다. 요청 취소/세대 확인으로 늦은 응답이 새 필터 설명을 덮지 않게 한다. 필터 범위·관측 행수·근사 여부·생성 시점을 표시하고 생성 중/빈 결과/실패를 구분한다. Markdown은 기존 안전한 렌더링 사용. 숫자는 도구 근거로만 설명, 인과관계/유의성은 통계 검정 없이 단정하지 않는다.
7. **Isolation**: 기존 workspace identity와 jobs scope를 사용한다. cluster에서 모델 호출·통계는 API pod가 아닌 worker에서 처리한다. 외부 공유 위젯은 persisted prompt/columns만 사용하고 grant/revision을 매 조회·poll에 재검증한다. 수신자가 원본 dataset ID, 임의 컬럼/프롬프트를 지정할 수 없다.

## API 계약 (구현 에이전트 공통)

- `GET /api/agent/status` → `{enabled:boolean, model:string|null, timeout_seconds:number}` (비밀 및 base URL 제외)
- `POST /api/agent/chat` → `{message:string, context:ScreenContext, history?:[{role:'user'|'assistant',content:string}], model_id?:string, images?:string[], apply_changes?:boolean}` → 작업 또는 `AgentReply`. images는 사용자 첨부 base64 data URL로 최대 4개·각 2 MiB.
- `POST /api/datasets/{id}/agent-metadata` → `{columns?:string[], search?:string, offset?:number, limit?:number, filters?:CrossFilter[]}` → 작업 또는 메타데이터
- `POST /api/datasets/{id}/agent-insight` → `{columns:string[], prompt:string, filters:CrossFilter[]}` → 작업 또는 `InsightReply`
- `POST /api/shared-dashboards/{grant}/widgets/{id}/agent-insight` → `{filters:CrossFilter[]}` → scoped 작업/응답

`ScreenContext`에는 page, dataset_id, board_id, text, board snapshot, filters, analysis_config, widget_id, scope, chart, analysis_job_ids가 포함된다. text 최대 16000자, client context는 권한 증명이 아니다.

`AgentReply = {message:string, proposals:AgentProposal[], tools:[{name:string,summary:string}], model:string, model_id?:string, model_rationale:string, analysis_jobs:object[]}`

`AgentProposal`의 type은 chart, dashboard, update_chart, update_dashboard, set_filters다. 공통 title/reason/dataset_id/charts 외에 board_id/widget_id/revision/filters/scope 및 widget_updates를 사용한다. dashboard 생성은 검증된 1~8개 차트로 새 대시보드에 격자 배치하고 기존 대시보드를 덮지 않는다. chart는 빌더 열기 또는 미배치 객체 추가 가능. update_dashboard의 widget_updates는 기존 객체의 config/layout/placed만 부분 수정한다.

`GET/POST /api/ai-models`, `PUT/DELETE /api/ai-models/{id}`, `POST /api/ai-models/{id}/probe`로 모델을 관리한다. 등록부는 scope, name, base_url, model, 쓰기 전용 api_key, timeout_seconds, token_parameter, tags, priority, text_only와 서버 계산 vision_status/evidence/checked_at을 사용한다.

`InsightReply = {text:string, metadata:object, model:string, generated_at:string}`. metadata에 filter/rows/statistics/approximation 정보 포함.

에이전트 위젯 추가 필드: `agentColumns?:string[]`, `agentPrompt?:string`; config.title은 기존 위젯 공통 제목 필드.

## 의사코드

```text
on_dataset_registered(dataset):
  show_recommendation_entry(dataset)
  if user_enabled_auto_recommendation: ask_agent('차트와 피쳐를 추천', current_screen())

chat(request, identity):
  validate_request_and_referenced_dataset(identity)
  enqueue('agent_chat', request)  # local bounded queue / cluster durable worker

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


차트 제안은 `chart_catalog`로 34종의 입력 역할과 시간축·시간 집계·시간대 계약을 조회합니다. `supported_features`에도 동일 카탈로그를 포함합니다. 실행과 제안 검증은 `features/visualization/contracts.py`를 공유하며 날짜처럼 보이는 문자열을 시간 좌표로 허용하지 않습니다. [차트 가이드](../product/charts.md)의 제한과 근사 여부를 설명해야 합니다.

## UI 실행 신뢰성

- 검증된 `apply_visualization` 결과가 있으면 해당 명령 검증 직후 즉시 반환한다. 해당 응답에서 뒤에 나열된 도구는 실행하지 않으므로 메타데이터·분석 도구를 먼저 완료해야 한다. 실행 결과 전달을 위한 추가 모델 호출을 하지 않으므로 후속 답변 timeout이 이미 준비된 변경을 유실시키지 않는다. 한 응답에는 적용 명령 하나만 허용한다.
- 클라이언트는 응답 시점의 최신 적용 함수와 권한을 사용한다. 페이지·데이터셋·선택 위젯·설정·필터·대시보드 내용 변경을 검사하고, 데이터셋을 비동기로 읽은 뒤에도 다시 검사한다. 취소 신호는 해당 읽기까지 전달된다.
- 화면 내용이 같고 자동 저장으로 revision만 증가한 경우에는 클라이언트 적용을 허용한다. 실제 내용 변경은 차단한다. 클러스터 도구에서도 권한 확인 후 최신 서버 스냅샷의 이름·위젯이 요청 맥락과 같을 때만 버전 차이를 허용한다. 실제 저장의 revision 비교와 권한 검증은 유지한다. 차트 수정으로 데이터셋을 바꿀 수 없다. 빌더 필터는 `chart.cross_filters`, 대시보드 연동 필터는 `set_filters` 유형의 적용 명령을 사용한다. 명시적 대시보드 필터 적용은 꺼진 위젯 연동을 활성화한다.
- 후속 대화는 실제 UI 적용 결과(`applied`, `failed`, `not_applied`)을 포함한다. 원본 오류·데이터 행은 포함하지 않는다. 자동·수동 적용 모두 상태를 기록하고 이미 적용한 제안의 중복 적용 버튼을 숨긴다.
- UI 적용 완료는 서버 저장 완료와 다르다. 빌더 설정은 기존 저장 버튼으로 대시보드에 추가하며, 대시보드는 기존 자동 저장 상태와 오류를 확인한다. 권한·revision 충돌을 우회하지 않는다.
- 잘못된 도구 인자는 모델에 필드 경로·오류 유형·복구 안내를 돌려준다. 원본 입력값이나 예외 문자열은 노출하지 않는다. 텍스트로만 “완료”를 답한 모델은 UI를 바꾸지 못하며 채팅은 변경 없음 상태를 표시한다.


추천 질문은 고정 프런트엔드 문구가 아니라 `PromptRequest` → `agent_prompts` 작업 → tools 없는 모델 호출로 생성한다. 0~3개·각 240자 제한, 최근 6턴의 축약 텍스트, 현재 화면 및 읽기 권한을 사용한다. 추천 응답은 UI 실행 명령으로 해석하지 않는다. 패널의 디바운스/최소 요청 간격/취소 처리로 이전 화면의 추천이 늦게 표시되지 않게 한다. 추론 모델의 출력 예산은 모델별 `max_output_tokens`로 설정하며 `finish_reason: length`는 미실행 오류로 처리한다.

## 분석 완료 후 자동 이어가기

자동 적용 채팅은 `continue_analysis=true`와 `continuation_round`(0~3)를 전달한다. 모델이 `run_analysis`로 작업을 제출하면 서버는 `continuation.job_ids`를 반환하고 부모 작업을 종료한다. 부모 worker가 자식 분석을 기다리지 않으므로 작은 worker pool에서도 대기 교착을 피한다. 브라우저가 분석의 종료 상태를 기다린 뒤 원래 사용자 요청과 `context.analysis_job_ids`로 새 채팅 작업을 제출한다. 실패/취소된 분석도 결과 조회 도구로 상태를 확인하여 복구하거나 설명할 수 있다.

모델은 `get_analysis_result`로 실제 계산된 요약을 읽고, `apply_visualization`의 `analysis_widgets`에 실제 job ID·표시 방식(summary/plot/table)·표 인덱스를 지정할 수 있다. 서버는 작업 접근 권한, 성공 상태, 데이터셋 일치, 표시할 결과 존재 여부를 검증한다. 차트와 분석 객체는 기존 대시보드 배치/저장 경로를 함께 사용한다. 분석 결과는 저장된 실행 결과이며 필터 변경 시 자동 재학습하지 않는다.

자동 이어가기는 최대 3회이며 마지막 요청에서는 분석 제출 도구를 제외한다. 화면 변경·취소 후 추가 요청을 중단하고, 최종 적용 시 기존 화면 및 권한 검증을 유지한다. 브라우저를 닫아도 분석 작업 자체는 완료될 수 있지만 자동 대시보드 생성은 해당 채팅 세션이 열려 있어야 한다. 개별 요청의 도구 한도·시간 제한·사용량 제한도 그대로 적용한다.


UI의 `AgentHost`는 하나의 React portal 컨테이너를 우측 패널·플로팅·동일 출처 별도 창 사이에서 이동한다. 표시 전환으로 대화/입력/진행 중 요청을 재마운트하지 않는다. 별도 창은 부모 서비스 창에 연결된 보조 UI이며 독립 세션이 아니다. 스타일과 테마를 복사하고 정상 창 닫힘 시 부모 패널로 반환한다. 우측 패널은 모달이 아니므로 작업 화면으로 키보드 초점 이동을 제한하지 않는다.

## 공개 작업 계획과 단계별 실행 맥락

`plan_task`는 1~6개의 짧은 공개 작업 단계를 받는다. 기존 typed tool 루프에서 모델이 도구 결과를 읽고 다음 도구를 선택하며, 검증 실패 시 복구 지침을 전달한다. 내부 추론 원문(`reasoning_content`)은 진행 내역이나 최종 API 응답에 복사하지 않는다. 계획은 모델이 작성한 의도이며 실행 근거와 구분한다.

`features/agent_progress.py`는 모델 단계, 계획, 도구 시작, 결과 확인, 오류, 분석 대기를 요청당 최대 64개 이벤트로 기록한다. 원시 인자·예외·데이터 행 대신 허용된 집계와 고정 요약을 사용한다. 로컬 큐에서는 ContextVar로 현재 작업에 연결하고, 클러스터에서는 현재 워커의 lease/fence 및 계정 검증 후 작업 결과의 `progress`를 갱신한다. 토큰마다 DB를 쓰지 않는다. 최종 응답에는 동일 내역이 포함된다.

클라이언트는 기존 작업 polling으로 실행 내역을 갱신하고 분석 대기 후 이어지는 요청의 공개 맥락에 최근 24개 이벤트를 최대 8,000자로 전달한다. 원래 사용자 목표와 실제 분석 작업 ID도 유지한다. UI는 펼침식 내역과 마지막 이벤트 요약을 표시한다. 서버의 명령 검증은 UI 적용 성공이 아니며, 실제 적용 여부는 기존 클라이언트 결과 표시로 확인한다. 취소/화면 변경/실패 시 마지막 이벤트를 완료로 해석하지 않는다. 모델 호출 6회·도구 12회 및 분석 continuation 제한은 유지한다.

검증: `backend/tests/ai/test_agent_progress.py`(계획→검증 실패→복구→실제 집계 맥락, 실행 중 조회, 추론 원문 비노출, 만료 lease 차단), `frontend/tests/ai/agentWorkflow.test.mjs`(분석 대기 후 계획/결과 맥락 유지), `tools/improvement_acceptance.py --agent-only`(결정적 모델 대역과 실제 API·분석·UI).

## 데이터 관계 도구

`dataset_relationships`는 워크스페이스의 저장된 키 매핑과 방향을 읽고, `recommend_relationships`는 선택 데이터셋의 메타데이터로 후보를 반환합니다. 모델 변경은 데이터 관계 모델 UI에서 검토·저장합니다. 대시보드 차트·표는 관계 경로를 통한 서버 필터를 지원하지만, 저장된 AI 인사이트와 분석 스냅샷은 자동 재생성되지 않습니다.
