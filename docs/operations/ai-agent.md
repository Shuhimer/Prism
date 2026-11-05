# AI server configuration and execution

AI uses the visible shared/personal model registry when configured. Without a registry configuration, the legacy server default remains disabled until all three server environment variables are set:

```sh
PRISM_AI_BASE_URL=https://provider.example/v1
PRISM_AI_MODEL=your-text-tool-model
PRISM_AI_API_KEY=<server-secret>
PRISM_AI_TIMEOUT_SECONDS=60
PRISM_AI_TOKEN_PARAMETER=max_completion_tokens
```

The server appends `/chat/completions` to the API root. Use a text model supporting OpenAI function tools and JSON-schema tool arguments. Set `PRISM_AI_TOKEN_PARAMETER=max_tokens` for providers that require that older parameter. The response token budget defaults to 8,192 and is configurable per registered model (`max_output_tokens`, 256–65,536), or via `PRISM_AI_MAX_OUTPUT_TOKENS` for server defaults; redirects are rejected. Configure the API root and key only on the server. No `VITE_*` configuration, browser storage, request job payload or status response contains the key. `/api/agent/status` exposes only enabled/model/timeout. TLS verification remains enabled. Provider exceptions return fixed messages without response bodies or exception chains.

For Helm, set `runtime.aiBaseUrl`, `runtime.aiModel`, `runtime.aiTimeoutSeconds` and optionally `runtime.aiTokenParameter`; add `PRISM_AI_API_KEY` to the preexisting `runtime.existingSecret`. The API reads status/configuration and validates requests; batch Celery workers execute model calls and statistics. The API and workers need consistent AI configuration, and workers need outbound access to the configured provider. Provider base URLs and credentials are supplied only through authorized model registry settings, never through chat requests or tool arguments. Local mode uses the existing bounded thread pool and SQLite jobs. All three AI endpoints always return HTTP 202 with the existing job envelope, whose successful `result.value` contains the reply. Metadata works without model credentials.

`agent_chat`, `agent_metadata` and `agent_insight` use the durable cluster batch queue and existing workspace identity, lease fencing, retries and resource admission. Tools may enqueue up to three standard analysis child jobs and immediately return their IDs in `analysis_jobs`; the parent worker never waits for a child. Cluster child submissions use an idempotency key derived from the stable parent job ID and canonical analysis payload, so a parent retry reuses an already-submitted child rather than running it twice. The `get_analysis_result` tool reads authorized completed runs for subsequent conversation, returning bounded aggregate metrics and approved aggregate tables while omitting plots, prediction rows, ECDF/QQ observations and other individual values. The screen can carry up to twelve recent scoped analysis IDs. The standard analysis result and `/api/analysis-runs/{id}` provide actual computed statistics or mining results. Analysis filters are validated and preserved. Model persistence cannot be requested through the agent. Cancellation follows the existing cluster job endpoint; abandoning a local request stops client polling, while its bounded local task may finish.

The chat loop permits six model rounds and twelve tool calls. Per-message history/context, tool arguments/output, proposals, category output and provider response bytes are bounded. Server-owned schemas accept only allowlisted tools; arbitrary Python, SQL, shell, URL, file access and permission mutation are unavailable. Tool inputs and datasets are validated in the worker's workspace. Client context and model output never prove authorization. Screen text, dataset names, history and tool output are explicitly treated as untrusted data.

Metadata uses DuckDB's existing lazy Parquet/relational source and spill-enabled session, even when interactive charts use Polars. Only requested columns (at most 32) and filter columns enter the aggregate query. Registered profiles provide unfiltered count/mean/min/max/distinct/null statistics; new exact sample standard deviation (ddof=1) and median are computed in the database. Above 100,000 scoped rows, median uses a bounded reservoir of up to 10,000 finite values and distinct uses an approximate aggregate. The output describes both approximation and filtered population. Small populations use exact median. Null/NaN/infinite numeric values do not enter numeric aggregates. No source table is collected into pandas or returned to the model. Search and column offset/limit support wide datasets. Category discovery returns at most 20 aggregate categories with counts and an explicit omitted-category scope.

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

An applied card confirms **UI state**, not durable storage. Builder changes require the normal dashboard save action; dashboard changes use the existing autosave and conflict/retry UI. Dashboard filter commands activate widget linking and are transient view state. Test with `tools/agent_actions_browser.py` against the disposable provider runner (`tools/improvement_acceptance.py --agent-only`); production model instruction-following must also be verified with the selected provider.


When automatic UI application is enabled and a reply contains no action or analysis job, the runner performs one bounded execution check. It asks the model to issue a validated action for actual create/edit/filter requests or answer normally for explanations/recommendations. It never executes prose or promotes an unvalidated draft into a mutation. `application_reason` distinguishes a missing command from tool validation failure; the client displays this in “Workspace application details”. Providers still need function-tool support; a model that ignores both requests cannot be made to execute arbitrary text as a trusted command.


Reasoning models may spend their completion budget before producing function arguments. A `finish_reason: length` response is now reported as an output-limit failure, never as a successful text-only answer. Set **Maximum output tokens** in the shared/personal model settings (default 8192), and respect the actual provider/model limit. Helm server defaults use `runtime.aiMaxOutputTokens`. Model names such as GLM-5.3 do not by themselves prove the endpoint's tool support; verify the actual compatible-server response.

Recommended prompts are model-generated through `POST /api/agent/prompts`, dispatched as `agent_prompts` on the existing local/cluster worker. The request contains bounded text screen context and recent conversation, selected model, readonly and image-presence flags, not image bytes. This tool-free completion returns 0–3 plain prompts (at most 240 characters each); invalid JSON, truncation and tool calls are rejected without performing any workspace action. The client debounces context changes, limits request starts to once per 10 seconds while mounted, cancels stale requests, and refreshes after conversation/context changes. Used suggestions are not locally blacklisted. On failure there is no hardcoded fallback. These provider calls consume the same workspace AI usage limit as chat.


When a compatible reasoning provider returns `reasoning_content`, the runner preserves that provider-owned field only in transient assistant messages for subsequent tool rounds. It is not included in chat replies, recommended prompts or stored action history. This supports providers that require continuation fields without exposing internal reasoning in the UI.

## 자동 분석 → 대시보드 진단

한 번의 사용자 요청이 여러 `/agent/chat` 작업으로 나뉠 수 있다. `continuation.job_ids`는 실제 분석 작업이며 부모 에이전트 작업은 먼저 완료되는 것이 정상이다. 클라이언트가 자식 작업 종료 후 `analysis_job_ids`와 함께 원래 요청을 재전송한다. 최대 3회 이어가기 후에는 추가 분석 제출이 비활성화된다. 화면 이동·채팅 닫기는 자동 진행을 중단하지만 이미 제출한 분석을 취소하지 않는다.

`analysis_widgets`는 완료된 같은 데이터셋의 분석만 허용한다. 결과 보존 정책으로 작업이 사라졌거나 접근 권한이 없으면 첨부가 거절된다. 분석 위젯은 고정 실행 결과이며 데이터 필터에 따른 자동 재계산과 구분한다. `continue_analysis` 기본값은 false이므로 기존 API 클라이언트는 수동 결과 확인 흐름을 유지한다.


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
