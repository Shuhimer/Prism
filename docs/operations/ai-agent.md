# AI server configuration and execution

AI uses the visible shared/personal model registry when configured. Without a registry configuration, the legacy server default remains disabled until all three server environment variables are set:

```sh
PRISM_AI_BASE_URL=https://provider.example/v1
PRISM_AI_MODEL=your-text-tool-model
PRISM_AI_API_KEY=<server-secret>
PRISM_AI_TIMEOUT_SECONDS=60
PRISM_AI_TOKEN_PARAMETER=max_completion_tokens
```

The server appends `/chat/completions` to the API root. Use a text model supporting OpenAI function tools and JSON-schema tool arguments. Set `PRISM_AI_TOKEN_PARAMETER=max_tokens` for providers that require that older parameter. The response token budget defaults to 16,384 and is configurable per registered model (`max_output_tokens`, 256–65,536), or via `PRISM_AI_MAX_OUTPUT_TOKENS` for server defaults; redirects are rejected. Configure the API root and key only on the server. No `VITE_*` configuration, browser storage, request job payload or status response contains the key. `/api/agent/status` exposes only enabled/model/timeout. TLS verification remains enabled. Provider exceptions return fixed messages without response bodies or exception chains.

For Helm, set `runtime.aiBaseUrl`, `runtime.aiModel`, `runtime.aiTimeoutSeconds` and optionally `runtime.aiTokenParameter`; add `PRISM_AI_API_KEY` to the preexisting `runtime.existingSecret`. The API reads status/configuration and validates requests; batch Celery workers execute model calls and statistics. The API and workers need consistent AI configuration, and workers need outbound access to the configured provider. Provider base URLs and credentials are supplied only through authorized model registry settings, never through chat requests or tool arguments. Local mode uses the existing bounded thread pool and SQLite jobs. The legacy chat/metadata/insight endpoints return the existing asynchronous job envelope, whose successful `result.value` contains the reply. The primary chat UI uses `/api/agent/runs`, which returns a durable run state and orchestrates those existing jobs. Metadata works without model credentials.

`agent_chat`, `agent_metadata` and `agent_insight` use the durable cluster batch queue and existing workspace identity, lease fencing, retries and resource admission. Tools may enqueue up to three standard analysis child jobs and immediately return their IDs in `analysis_jobs`; the parent worker never waits for a child. Durable-run child submissions use the run identifier and canonical input with pinned dataset versions, so continuation/retry can reuse the same child operation; legacy direct-chat submissions retain their parent-job key behavior. The `get_analysis_result` tool reads authorized completed runs for subsequent conversation, returning bounded aggregate metrics and approved aggregate tables while omitting plots, prediction rows, ECDF/QQ observations and other individual values. The continuation context can carry up to 32 scoped analysis/preparation job IDs; structured references have their own bounded ledger. The standard analysis result and `/api/analysis-runs/{id}` provide actual computed statistics or mining results. Analysis filters are validated and preserved. Model persistence cannot be requested through the agent. Run cancellation uses `/api/agent/runs/{id}/cancel`; hiding the panel or disconnecting polling does not cancel the server run. Already-submitted child analyses can continue independently.

Each chat job permits twelve model rounds and twenty-four tool calls. Durable runs also enforce a workspace-configured total call/token budget across phases and summary calls. Per-message history/context, tool arguments/output, proposals, category output and provider response bytes are bounded. Server-owned schemas accept only allowlisted tools; arbitrary Python, SQL, shell, URL, file access and permission mutation are unavailable. Tool inputs and datasets are validated in the worker's workspace. Client context and model output never prove authorization. Screen text, dataset names, history and tool output are explicitly treated as untrusted data.

Unfiltered metadata reuses the persisted dataset-version statistics generated across all columns. Legacy datasets without complete statistics are profiled once and cached. Search/pagination limits the returned columns, not the schema considered by feature recommendations. Filtered metadata uses the existing bounded SQL engine for the selected/filter columns and reports its filtered population. For more than 100,000 filtered rows, median and distinct aggregates are approximate; the response identifies approximation and sample standard-deviation semantics (ddof=1). No source table is collected into pandas or returned to the model. Category discovery returns at most 20 aggregate categories with counts and an explicit omitted-category scope.

AI statistics retain independent query memory, spill disk and execution time limits, including queue-slot admission. Chat, insight and prompt generation request OpenAI-compatible SSE (`stream: true`). The configured model timeout is an inactivity interval: each text, reasoning or tool-call fragment renews it; heartbeat comments and empty deltas do not. Initial connection/first-response waits remain bounded. Model output can therefore take longer than the configured interval while making progress. JSON-only responses are accepted, but progress inside a provider that buffers its entire response is not observable. Streamed text and tool arguments remain bounded to 512,000 bytes, with separate event/wire limits. Existing large join/pivot definitions use the same spill-capable source engine. Prompt scope and filters are included in insight metadata; causal or significance claims require computed tests.

Board edits and filters return proposals for UI application. Update proposals carry board/widget identity and revision, validate real columns and current snapshot, and recheck server edit permission and revision in cluster mode. Dashboard updates can also include validated `widget_updates` for existing widget IDs, applying chart settings against each target widget’s dataset and bounded layout/placement patches while preserving unrelated widgets. Empty `charts` permits title/layout-only updates. Saving still uses ordinary dashboard validation and revisions. An agent widget stores only `agentColumns` (1–32 existing columns), `agentPrompt` (up to 4,000 characters), dataset reference and the usual title/layout. Viewers receive the same shared rendering path.

Saved insight widgets generate only on explicit action. Reopening or changing filters does not call the provider; changed conditions display a stale-basis indication. Shared insight requests recheck the grant, recipient, persisted widget and saved run, and return only the authorized saved explanation. Shared viewers cannot generate in the owner's context. Public projection removes internal dataset/version/model identifiers. Workspace hourly call admission and usage metadata are described in [the implemented contracts](../product/result-contracts.md).

Verification uses fake provider transport to inspect OpenAI request/response envelopes, tool validation, error/timeout behavior and secret redaction. No production model credentials were available; live provider behavior is unverified. Run focused checks with `PYTHONPATH=backend .venv/bin/pytest backend/tests/ai/test_agent.py backend/tests/analytics/test_analysis_filters.py`.


## Model registry and optional images

Text-only models can use every internal tool: screen context, chart/dashboard creation and updates, validated natural-language filters and real statistical/mining jobs. Vision capability never gates these tools. A verified multimodal model can also serve a text-only request, either explicitly selected or automatically routed. Every reply includes `model_id` and `model_rationale` in addition to the model name.

Chat accepts an optional registry `model_id` and `images` array. At most four local base64 data URLs are accepted; each decoded image is at most 2 MiB and its MIME and PNG/JPEG/WebP/GIF magic bytes must agree. Arbitrary image URLs are rejected. Images are passed as OpenAI `image_url` parts alongside the user text, never embedded in textual metadata or screen context. Images require a model whose capability probe confirmed support; legacy text defaults and unconfirmed models reject image requests. Images are never silently dropped or routed through the text model fallback.

Registry execution resolves the requesting subject/workspace again on the worker. The chosen key and endpoint remain in transient server context and are redacted from model text. Registered destinations use the registry's HTTP/HTTPS validation and DNS-pinned, redirect-free HTTP transport; trusted server environment defaults can still address an operator-controlled internal compatible server. Private insight widgets may automatically use the requesting user’s personal model. External shared widgets read saved explanations and do not select or execute an owner model. A widget never stores a model identifier or credential. Shared recipients cannot borrow the owner’s personal credentials.


## Registry deployment and migration

Set `PRISM_AI_ENCRYPTION_KEY` to a Fernet key through the runtime Secret and share the same value across API pods and workers. Keep the key stable across restarts; changing it prevents existing provider credentials from being decrypted. Registry credentials are encrypted at rest; plaintext is used transiently for capability checks and execution. Configure this key explicitly in both local and cluster modes before storing nonempty provider credentials; no key file is generated automatically. Unauthenticated providers can use an empty API key.

`PRISM_AI_ADMIN_SUBJECTS` is a JSON array of authenticated subjects allowed to manage workspace models; ordinary users manage only their own personal models. Local mode is administrative. Optional `PRISM_AI_ALLOWED_HOSTS` is a server-managed JSON array (or comma-separated list) of exact hostnames explicitly allowed to resolve to private addresses. Public destinations are allowed by default; private destinations require this operator exception, which cannot be supplied by chat clients. Registered provider URLs accept HTTP and HTTPS, with redirect protection and DNS-pinned direct connections. Trusted deployment proxies must enforce equivalent destination policy.

The existing PostgreSQL migration entry point records `ai-models-v1` and creates the `prism_ai_models` table and workspace/owner index. Run the normal cluster migration job before rolling out API and workers; local SQLite initializes the table lazily. Back up the database and encryption key together. No registry configuration or plaintext API key is embedded in dashboard widgets, model replies or broker job payloads.

Each registered model stores its own `token_parameter` (`max_tokens` or `max_completion_tokens`), response inactivity timeout (default 60 seconds, range 1–3600), purpose tags and priority. Automatic routing is deterministic: eligible input capability, matching purpose tag, configured priority, then personal preference. It is a configuration-based policy, not an independent measurement of reasoning quality.

The automatic image capability check sends a known 64×64 image and checks its reported color. This is a bounded compatibility heuristic, not a guarantee of visual reasoning quality. An explicit provider rejection records unsupported; network/authentication failures and inconclusive answers record unknown. The UI shows the evidence and check time and supports rechecking. Unknown models are excluded from image requests. A `text_only` setting can further restrict a supported model to text.


Model discovery uses `POST /api/ai-models/discover` with `base_url`, optional `api_key`, and `timeout_seconds` (default 60). The server performs a bounded, redirect-free `GET {base_url}/models`; it sends an Authorization header only when a token is supplied. IDs from the OpenAI-compatible `data[].id` response can be selected in the settings form; manual IDs remain supported when discovery is unavailable. Discovery does not save credentials or register a model. Private HTTP services still require the exact host in `PRISM_AI_ALLOWED_HOSTS`.

For Helm deployments, set `runtime.aiAllowedHosts` to the exact private hostnames or IP literals; the shared ConfigMap exports `PRISM_AI_ALLOWED_HOSTS` to API and worker pods. See [private AI setup and troubleshooting](../install/05-options.md#내부망-ai-모델-주소가-거부될-때). Destination validation failures return a bounded `X-Prism-Error-Code`; the UI maps known codes to fixed translated messages rather than displaying provider response bodies.

`GET /api/ai-models` includes `credential_storage_ready` (configuration validity only; it does not guarantee decryption of existing records). Token discovery does not need this key; token persistence does. A missing/invalid key returns `ai_encryption_unavailable`; a valid but different key for existing ciphertext returns `ai_encryption_mismatch`. No encryption keys or provider tokens are returned.


## Requested UI actions

Chat clients can opt into `apply_changes: true`. This exposes `apply_visualization` in addition to proposal tools. For explicit creation/edit/filter requests, the tool validates the same typed chart configuration, dataset authorization and update baselines, and returns `execution: "apply"`; it does not itself persist a dashboard. The client applies one action per reply only while the page, dataset, chart, widget and board snapshot still match the submitted context. It reports application success or failure, and dashboard persistence retains the existing versioned save path. Recommended drafts and automatic upload recommendations remain manual. Preparation/SQL/code execution is not enabled by this flag. Existing API clients default to draft-only behavior. Models must support OpenAI-compatible tool calls; a textual claim that a chart was created is not an applied action.

## Diagnosing a chat reply that did not change the UI

Expand the reply's tool trace. Explicit create/edit/filter requests must produce a validated `apply_visualization` result; prose and `propose_visualization` drafts do not execute. Keep “Apply explicitly requested UI changes” enabled and use a function-tool-capable model. When enabled, the redundant draft-only `set_filters` tool is omitted to avoid routing an explicit filter into a manual proposal.

A validated application command returns immediately on validation (it is terminal; any later tools in that batch are not executed), without a second provider call to narrate success. Invalid arguments receive bounded field paths/types and recovery guidance for another tool attempt. No raw values or provider exceptions are returned. The client checks latest context and permission, including after asynchronous dataset loading; cancellation aborts that loading. An autosave-only revision change does not invalidate identical UI content; cluster tool validation permits a newer revision only when the authorized normalized board snapshot still matches; persistence still uses the normal compare-and-swap revision. A stale response remains available for review instead of overwriting newer work. Follow-up history includes actual applied/failed/not-applied UI receipts, not just assistant claims.

An applied builder/filter card confirms **UI state**. Agent dashboard creation/update now waits for the ordinary versioned server-save response before reporting application success. The run `ready` state means the proposal awaits review/application; it is not evidence of publication. Stable application IDs reduce duplicate board/widget creation on replay, while revision and conflict handling remain required. Dashboard filter commands activate widget linking and are transient view state. Test with `tools/agent_actions_browser.py` against the disposable provider runner (`tools/improvement_acceptance.py --agent-only`); production model instruction-following must also be verified with the selected provider.


When automatic UI application is enabled and a reply contains no action or analysis job, the runner performs one bounded execution check. It asks the model to issue a validated action for actual create/edit/filter requests or answer normally for explanations/recommendations. It never executes prose or promotes an unvalidated draft into a mutation. `application_reason` distinguishes a missing command from tool validation failure; the client displays this in “Workspace application details”. Providers still need function-tool support; a model that ignores both requests cannot be made to execute arbitrary text as a trusted command.


Reasoning models may spend their completion budget before producing function arguments. A `finish_reason: length` response is discarded in full: no partial tool call is executed or added to the conversation. The agent retries from verified history up to twice, requesting one small complete tool call or a concise answer. Retries keep the selected model and configured output limit, share the normal execution budget, and preserve prior verified results. Repeated truncation returns an explicit output-limit diagnostic. Automatic context compaction remains a separate pre-call operation at the 80% threshold. Set **Maximum output tokens** in shared/personal model settings (new default 16384), respecting the actual provider/model limit. Existing explicitly saved limits are preserved. Helm server defaults use `runtime.aiMaxOutputTokens`.

Recommended prompts are model-generated through `POST /api/agent/prompts`, dispatched as `agent_prompts` on the existing local/cluster worker. The request contains bounded text screen context and recent conversation, selected model, readonly and image-presence flags, not image bytes. This tool-free completion returns 0–3 plain prompts (at most 240 characters each); invalid JSON, truncation and tool calls are rejected without performing any workspace action. The client debounces context changes, limits request starts to once per 10 seconds while mounted, cancels stale requests, and refreshes after conversation/context changes. Used suggestions are not locally blacklisted. On failure there is no hardcoded fallback. These provider calls consume the same workspace AI usage limit as chat.


When a compatible reasoning provider returns `reasoning_content`, the runner preserves that provider-owned field only in transient assistant messages for subsequent tool rounds. It is not included in chat replies, recommended prompts or stored action history. This supports providers that require continuation fields without exposing internal reasoning in the UI.

## 자동 분석 → 대시보드 진단

기본 UI는 `/api/agent/runs`로 실행을 시작하며 한 run이 여러 `agent_chat` 작업을 조정한다. `continuation.job_ids`를 반환한 parent가 먼저 완료되는 것이 정상이다. cluster dispatcher 또는 local scheduler가 자식 작업 완료를 확인하고 원래 목표·요약·실제 작업 참조로 최대 8회 이어간다. 브라우저를 닫거나 패널을 숨겨도 분석·제안 준비는 계속되며 패널의 **최근 에이전트 작업**에서 질문·결과를 복구한다. 명시적 취소만 후속 진행을 중단하며 이미 제출된 분석은 별도 작업으로 남을 수 있다.

`ready`는 게시 검토 대기 상태다. 브라우저가 없을 때 서버가 대시보드를 자동 게시하지 않는다. 복구한 제안을 현재 화면·권한·원래 보드 기준과 비교한 뒤 적용한다. 화면이 바뀐 경우 계산 결과는 유지하고 게시를 보류한다. `analysis_widgets`는 각각 권한이 있는 데이터셋과 성공한 분석 job을 참조한다. 결과가 만료되거나 권한이 없어지면 첨부가 거절된다. 분석 위젯은 고정 실행 결과이며 필터 변경 시 자동 재학습하지 않는다. 기존 `/api/agent/chat`의 `continue_analysis` 기본값은 false로 유지하여 기존 수동 결과 확인 클라이언트를 지원한다.


### AI worker time limits

The dispatcher sends `agent_chat`, `agent_insight` and `agent_prompts` to `prism.execute_ai`, which has no total Celery time limit. The pool has no global timeout fallback; ordinary `prism.execute` jobs retain `PRISM_TASK_TIME_LIMIT` and interactive jobs retain `PRISM_INTERACTIVE_TIME_LIMIT`. AI cancellation, lease renewal, tool count, output size and per-tool query timeouts still apply. Deploy the updated dispatcher and workers together so workers know the AI task name. Model discovery/capability probes keep their bounded total request deadlines.

`backend/tests/ai/test_stream_idle.py` uses real local HTTP/SSE transport to verify progress lasting beyond the timeout, reasoning/tool fragments, stalled sockets, heartbeat-only streams and dispatcher routing. These tests do not call a production model.

### 모델별 추론 강도

AI 모델 설정의 **추론 강도 (Reasoning effort)**에서 제공업체 기본값, `none`, `minimal`, `low`, `medium`, `high`, `xhigh`를 선택합니다. 개인·공용 모델별로 저장되며 채팅, 추천 질문, AI 인사이트 요청의 `reasoning_effort`에 전달됩니다. 기본값은 매개변수를 생략하므로 기존 모델의 동작을 유지합니다. `none`은 추론을 사용하지 않도록 명시적으로 요청하는 값입니다.

지원 단계는 제공업체와 모델마다 다릅니다. 모델 목록 조회와 이미지 지원 검사는 추론 강도 지원을 검증하지 않습니다. 미지원 값으로 요청이 실패하면 제공업체 문서의 지원 값이나 기본값으로 변경하세요. 높은 강도는 응답 시간과 토큰 사용량을 늘릴 수 있으며, 출력 토큰 한도도 함께 확인하세요. 공개 작업 계획/실행 내역과 별개의 모델 설정이며 내부 추론 원문을 표시하는 옵션은 아닙니다.

### 요청 모델 추적과 선택 유지

직접 선택한 모델은 브라우저 탭의 계정·워크스페이스별로 유지됩니다. 자동 선택은 요청 목적과 모델 태그·우선순위를 사용합니다. 작업 큐와 분석 후속 요청에는 선택된 등록 모델 ID를 고정합니다. 삭제되거나 접근할 수 없는 모델은 오류를 표시하며 대체하지 않습니다.

공유 AI 설명에 공용 모델이 없고 개인 모델만 있으면 환경변수 모델로 우회하지 않습니다. 접근 가능한 등록 모델 자체가 없는 기존 설치는 환경변수 설정을 계속 지원합니다.

요청 모델과 서버 보고 모델 이름이 다르면 채팅 상세에 각각 표시합니다. 서버 보고 이름은 게이트웨이 별칭일 수 있으며 실제 추론 모델을 증명하지 않습니다. 예상하지 않은 호출은 요청의 `model` 값과 게이트웨이 라우팅 설정을 함께 확인하세요.

Local AI cancellation is cooperative: cancelling a queued agent prevents it from starting; cancelling a running agent stops further provider/tool steps at the next boundary. An in-flight provider request may finish before the worker releases its slot. Already submitted analysis jobs remain available and keep running. Cancellation remains terminal even when the worker unwinds. Continuation progress preserves existing analysis references and proposals when a later model request fails or is cancelled. Analyses initiated from the builder must preserve the chart's cross-filters.


워크스페이스 보고서 run은 GUI 전처리/분석 job 완료 후 서버에서 최대 8회 이어갑니다. 도구 호출 한도는 한 요청당 24회/모델 12회입니다. 구체적인 컨텍스트 요약·구조화 참조·다중 데이터셋 권한 검증·서버 재개와 게시 경계는 [AI 아키텍처](../architecture/ai-agent.md#워크스페이스-보고서-실행)를 참고하세요. 실제 사용 모델에 대해 결측이 많은 넓은 테이블, 다중 데이터셋, 실패한 전처리 복구 시나리오를 별도로 인수 검사해야 합니다.


개인/공용 모델의 `context_window`는 기본 1000000이며 UI에서 변경한다. 실제 모델 한도와 맞추고 `max_output_tokens`는 그 80% 미만으로 설정한다. 자동 요약은 입력·도구·예약 출력 합의 80% 기준이며, 공급자 usage와 보수적 사전 추정을 이용한다. 작은 컨텍스트가 도구 정의/현재 화면을 담지 못하면 요약 후에도 명확한 오류로 중단한다. 요약은 과금/호출 한도에 포함되므로 운영 용량에 반영한다. 환경변수 기본 모델은 1000000을 사용하며 다른 한도는 모델 UI에 등록해 지정한다.

### 워크스페이스 AI 접근 정책

설정 → AI 모델 설정 → **워크스페이스 AI 접근 정책**에서 워크스페이스 관리자가 개인 AI 모델 허용 여부와 승인된 목적지만 사용할지 설정한다. 정책은 모델 등록·조회·지원 확인 및 실제 AI HTTP 호출 직전에 서버에서 적용한다. 실행 중 정책이 변경되면 이미 시작한 HTTP 요청을 회수하지는 않지만 다음 호출부터 차단한다. 등록 모델의 삭제·변경도 다음 호출 전에 확인하며, 캐시된 설정으로 계속 실행하거나 다른 모델로 자동 우회하지 않는다.

승인 목적지는 `https://models.example.com` 또는 `http://inference.internal:8000`처럼 **scheme, host, port**를 지정한다. `/v1` 같은 API 경로와 와일드카드는 넣지 않는다. `승인된 목적지만 허용`을 켜고 목록을 비우면 모든 목적지가 차단된다. 이는 개인정보 반출 통제를 위한 정책이며 DNS/SSRF 검증을 대체하지 않는다. 내부망 목적지는 기존 `PRISM_AI_ALLOWED_HOSTS` 허용도 필요하다. 모델 목록 조회 자체에도 목적지 정책이 적용된다.

기존 설치 호환을 위해 최초 정책은 개인 모델 허용·목적지 제한 없음이다. 기존 모델을 삭제하지 않고 정책만 집행하며, 정책 저장은 revision 충돌 검사와 관리자 변경 이력을 남긴다. 정책은 workspace별로 격리된다. 클러스터 업그레이드는 `ai-egress-policy-v1` 마이그레이션이 필요하다. 컬럼별 민감도 분류·승인 워크플로는 이 최소 정책 범위에 포함되지 않는다.

로컬 모드는 단일 사용자 환경이며 인증을 제공하지 않는다. 설정 화면에서 이 상태를 안내한다. 공동 사용/공개 배포에는 JWT 인증이 구성된 cluster 모드를 사용한다.

같은 정책에서 agent 작업 이력 보존일(기본 30일, 1~3650), 작업당 모델 호출 수(기본 128, 1~1000), 작업당 토큰 예산(기본 8,000,000, 10,000~100,000,000)을 설정한다. 자동 요약 호출도 작업 예산에 포함한다. 이 값은 모델의 최대 컨텍스트(기본 1M, 80% 요약 기준)와 별개이다. 활성 실행은 이력 정리에서 제외한다.

모델 호출 예산은 HTTP 시도별로 계산한다. 제공자가 스트리밍 형식을 명시적으로 거부해 비스트리밍으로 한 번 재시도하는 경우도 별도 호출/예약 토큰을 차감한다. 요약 호출도 동일하다. 실패·워크스페이스 한도 거절·사용량 미보고 시 예약 예산은 보수적으로 유지되며, 성공 응답에 유효한 정수 사용량이 있으면 해당 시도의 예약량을 조정한다. 환경변수 기본 모델에도 워크스페이스 목적지 정책이 적용된다.

작업 이력을 삭제하거나 보존 기간이 만료되면 귀속된 완료/실패/취소 `agent_chat` 단계 작업의 입력·질문·요약·이미지·오류 사본도 같은 트랜잭션에서 제거한다. 운영용 작업 ID/상태/시각과 redaction 표식만 남긴다. 분석 및 전처리 결과 작업은 생성 자산의 근거이므로 이 정리에 포함하지 않는다. 단계 작업이 여전히 실행 중이면 먼저 취소한 뒤 이력을 정리한다.


### 서버 작업 이력·질문 재개 운영

- PostgreSQL에는 `agent-runs-v1`와 `ai-egress-policy-v1` migration을 적용하고 API·dispatcher·worker를 같은 릴리스로 갱신한다. local은 SQLite 테이블을 초기화하고 API 프로세스의 scheduler가 공간별 run을 진행한다. 새 브로커/워크플로 엔진은 필요 없다.
- 최근 작업은 현재 workspace의 본인 소유 run만 표시한다. 기본 목록은 최근 20개이며 질문 대기·실행·게시 준비·중단 상태를 구분한다. 질문 선택/직접 입력은 서버의 질문 ID에 연결하며 같은 답변 재전송은 중복 진행을 만들지 않는다. 다른 답변 재전송은 충돌이다.
- `paused`는 예산 초과, 작업 오류, 모델 변경, 접근 변경 등의 점검 대상이다. 원인 해결 후 최근 작업에서 명시적으로 재개한다. 모델이 삭제되거나 endpoint/model 설정이 바뀐 경우 다른 모델로 자동 대체하지 않으며 새 요청이 필요할 수 있다.
- local API 프로세스가 재시작되면 진행 중이던 로컬 job을 실패로 정리하고 run을 중단 상태로 보존한다. native 분석을 자동으로 되살리거나 실패한 자식 결과를 성공으로 재사용하지 않는다. cluster의 worker 장애는 기존 lease/fence/outbox 복구 경로와 함께 확인한다.
- 서버 원장은 목표·답변·입력 버전·자식 결과 참조·요약과 phase를 보관한다. 요약은 민감한 메타데이터를 포함할 수 있으므로 DB 백업·접근·삭제 정책에 포함한다. 내부 추론 원문·provider API 키는 원장에 넣지 않는다. 구조화 참조는 자유 요약과 별도로 유지하며 권한을 부여하지 않는다.
- 보존 기간은 마지막 변경 시각 기준이다. 활성 `queued/submitting/running/waiting_jobs`는 자동 삭제하지 않는다. `completed/cancelled/paused/ready/waiting_user`는 정책 기간이 지나면 삭제할 수 있으므로 답변 대기나 게시 대기를 무기한 보관한다고 안내하지 않는다. run 이력 삭제와 생성 데이터셋/대시보드 삭제는 별개이다.
- 화면 게시와 백그라운드 분석 완료를 분리해 운영한다. `ready`가 남아 있으면 최근 작업에서 제안을 확인한다. 대시보드 저장 충돌은 최신 상태를 검토하고 해결하며 서버 상태를 강제로 완료 처리해 덮어쓰지 않는다. 빌더 수정·연동 필터는 일시적 UI 상태일 수 있다.

1M/80% compact는 한 번의 모델 입력 예산이고 작업당 호출/토큰 예산은 여러 phase의 누적 비용이다. 요약 요청도 같은 run 예산을 사용한다. 사용량 정보가 없는 호환 API는 보수적 추정치로 예약하며 실제 비용을 정확히 측정했다고 표시하지 않는다. 요약 실패·참조 손상·한도 초과는 기존 체크포인트를 유지한 채 새 도구 진행을 중단한다.

재현 범위는 [Agent 계약 E2E](../validation/agent-contract-e2e.md), [AI 아키텍처](../architecture/ai-agent.md#서버-실행재개게시-경계)와 `backend/tests/ai/test_agent_runs_contract.py`를 확인한다. 이 문서의 이전 테스트 기록은 당시 결과이며 새 전체 회귀 통과 수로 재사용하지 않는다. 실제 운영 모델 품질·CNI·분산 장애 인수는 결정적 provider 대역 테스트와 구분한다.


### 이미지 지원 재검사

모델 등록 및 이미지 지원 재검사는 외부 이미지를 내려받지 않고 생성한 128×64 PNG를 실제 `image_url` 입력으로 전송합니다. 서로 다른 무작위 색상으로 채운 좌우 영역을 분석하고 JSON의 `left`·`right` 색상이 모두 맞으면 지원으로 기록합니다. 정답은 요청 텍스트에 포함하지 않습니다. 설명과 코드 블록, 텍스트 블록 배열의 JSON 응답도 처리합니다.

모델별 출력 토큰 매개변수를 사용하며 출력 예산은 2,048토큰입니다. 명시적 이미지 미지원 오류는 미지원, 오답·파싱 실패·예산 소진·인증/네트워크 오류는 미확인으로 기록합니다. 미확인은 미지원 판정이 아닙니다. 기존 등록 모델은 설정의 이미지 지원 재검사를 실행해야 결과가 갱신됩니다. 이 검사는 간단한 이미지 입력 처리 확인이며 OCR·복잡한 도표 해석 품질을 보장하지 않습니다.
