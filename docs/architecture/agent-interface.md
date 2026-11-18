# 에이전트 API와 앱 도구

[에이전트 아키텍처](ai-agent.md)

## HTTP API와 응답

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

## 차트·대시보드 수정과 분석 실행

추천뿐 아니라 실제 작업까지 연결한다. 현재 화면 맥락에 대시보드 revision, 현재 객체 ID, 허용된 위젯 설정/위치, 활성 필터와 분석 설정을 포함한다. 서버는 이 client snapshot을 권한 증명으로 사용하지 않는다.

- `update_chart`, `update_dashboard` 도구는 대상 ID와 원래 상태를 명시한 검증된 변경 제안을 만든다. UI는 적용 시 현재 객체/revision과 비교하여 오래된 제안이나 읽기 전용 대상의 변경을 거부한다. 다른 객체와 데이터 연결을 암묵적으로 삭제하지 않는다.
- `run_analysis` 도구는 실제 기존 통계/마이닝 엔진 작업을 제출한다. 부모 에이전트 워커가 자식 분석 작업을 기다리지 않고 작업 핸들을 응답하여 큐 교착을 피한다. UI는 완료 결과를 표/차트로 보여주고 저장된 runId로 대시보드에 보낼 수 있다.
- `get_analysis_result`는 후속 대화에서 작업 상태와 계산된 집계 결과를 다시 조회한다. 개별 관측값·예측 행·산점도 원본 포인트는 모델에 전달하지 않는다.
- 현재 필터로 분석할 때 `sql_analysis.run(identifier, config, filters)`가 실제 소스에 검증된 필터를 적용한다. 관측 행 수와 provenance에도 범위를 남긴다. 필터를 무시하거나 전체 데이터 결과를 필터 결과처럼 설명하지 않는다.
- “이 차트 수정” 요청의 대상이 모호하면 객체 이름과 식별자를 모델에게 제공하고 선택을 유도한다. 모델이 존재하지 않는 객체를 수정하거나 임의 JSON을 저장할 수 없다.
- 차트 카드의 질문 버튼은 `widget_id`와 차트 설정을 범위로 하는 대화를 연다. 메인 패널은 대시보드 전체 범위로 동작한다. 사용자가 대화 범위를 항상 확인할 수 있게 제목/배지를 표시한다.
- `set_filters` 도구는 실제 스키마로 검증한 CrossFilter 제안을 생성한다. 적용은 기존 대시보드 교차 필터 상태에 통합하고 칩으로 표시한다. 같은 데이터셋의 차트·테이블·AI 객체에 일관되게 적용한다. 다른 데이터셋에 이름만 같은 열이 있다는 이유로 필터를 전파하지 않는다.
- 범주 값 확인이 필요하면 제한된 집계 빈도 도구를 사용한다. 원본 행 전체를 모델에 전송하지 않는다. 외부 공유에서는 기존 허용된 위젯/컬럼 범위를 넘어선 도구 호출을 허용하지 않는다.

차트 제안은 `chart_catalog`로 47종의 입력 역할과 시간축·시간 집계·시간대 계약을 조회합니다. `supported_features`는 기능 개수·분야와 상세 카탈로그 도구 포인터를 제공합니다. 입력·파라미터의 전체 계약은 `chart_catalog`와 `analysis_catalog`에서 별도로 조회하며, 같은 카탈로그를 결합 응답에 중복하지 않아 기존 64,000자 도구 응답 한도를 유지합니다. 실행과 제안 검증은 `features/visualization/contracts.py`를 공유하며 날짜처럼 보이는 문자열을 시간 좌표로 허용하지 않습니다. [차트 가이드](../product/charts.md)의 제한과 근사 여부를 설명해야 합니다.

## UI 실행 신뢰성

- 검증된 `apply_visualization` 결과가 있으면 해당 명령 검증 직후 즉시 반환한다. 해당 응답에서 뒤에 나열된 도구는 실행하지 않으므로 메타데이터·분석 도구를 먼저 완료해야 한다. 실행 결과 전달을 위한 추가 모델 호출을 하지 않으므로 후속 답변 timeout이 이미 준비된 변경을 유실시키지 않는다. 한 응답에는 적용 명령 하나만 허용한다.
- 클라이언트는 응답 시점의 최신 적용 함수와 권한을 사용한다. 페이지·데이터셋·선택 위젯·설정·필터·대시보드 내용 변경을 검사하고, 데이터셋을 비동기로 읽은 뒤에도 다시 검사한다. 취소 신호는 해당 읽기까지 전달된다.
- 화면 내용이 같고 자동 저장으로 revision만 증가한 경우에는 클라이언트 적용을 허용한다. 실제 내용 변경은 차단한다. 클러스터 도구에서도 권한 확인 후 최신 서버 스냅샷의 이름·위젯이 요청 맥락과 같을 때만 버전 차이를 허용한다. 실제 저장의 revision 비교와 권한 검증은 유지한다. 차트 수정으로 데이터셋을 바꿀 수 없다. 빌더 필터는 `chart.cross_filters`, 대시보드 연동 필터는 `set_filters` 유형의 적용 명령을 사용한다. 명시적 대시보드 필터 적용은 꺼진 위젯 연동을 활성화한다.
- 후속 대화는 실제 UI 적용 결과(`applied`, `failed`, `not_applied`)을 포함한다. 원본 오류·데이터 행은 포함하지 않는다. 자동·수동 적용 모두 상태를 기록하고 이미 적용한 제안의 중복 적용 버튼을 숨긴다.
- 빌더 설정과 일시적 필터 적용은 서버 자산 저장과 구분한다. agent 대시보드 생성/수정은 기존 revision 기반 저장 응답을 확인한 뒤 적용 완료로 처리한다. 서버가 반환한 application_id로 새 보드/위젯 ID를 안정화해 재적용 중복을 줄인다. 서버 run의 `ready`는 게시 전 검토 대기이며 `completed`는 클라이언트 적용 확인을 포함할 수 있다. 권한·revision 충돌을 우회하지 않고 실패한 게시 결과는 다시 검토한다.
- 잘못된 도구 인자는 모델에 필드 경로·오류 유형·복구 안내를 돌려준다. 원본 입력값이나 예외 문자열은 노출하지 않는다. 텍스트로만 “완료”를 답한 모델은 UI를 바꾸지 못하며 채팅은 변경 없음 상태를 표시한다.


추천 질문은 고정 프런트엔드 문구가 아니라 `PromptRequest` → `agent_prompts` 작업 → tools 없는 모델 호출로 생성한다. 0~3개·각 240자 제한, 최근 6턴의 축약 텍스트, 현재 화면 및 읽기 권한을 사용한다. 추천 응답은 UI 실행 명령으로 해석하지 않는다. 패널의 디바운스/최소 요청 간격/취소 처리로 이전 화면의 추천이 늦게 표시되지 않게 한다. 출력 예산은 제공자 기본값을 사용하고 잘린 도구 호출은 실행하지 않는다.

## 긴 분류 클래스명 조회

`get_analysis_result`는 권한 확인된 같은 저장 실행에서 `class_offset`(정수 ≥0, 기본 0), `class_limit`(1–20, 기본 20)로 클래스명 페이지를 조회합니다. 긴 클래스명 때문에 전체 응답이 제한을 넘으면 `class_labels: [{class_index, label}]`에 원문을 그대로 보존하고 페이지 크기만 줄입니다. `class_label_summary.next_offset`을 다음 요청의 `class_offset`으로 넘깁니다. 이 요약에는 전체 클래스 수, 요청/반환 수, 앞/뒤 누락 수, 다음 위치, `labels_truncated:false`, 같은 저장 실행이라는 범위를 기록합니다. 이름을 잘라 같은 클래스로 취급하거나 응답 크기 제한을 올리지 않습니다.

페이지 모드의 혼동행렬은 최대 20×20 전체 개수를 유지하며, 행은 실제 클래스 인덱스, 열은 예측 클래스 인덱스입니다. 이름 매핑은 조회 페이지를 사용합니다. 이진 분류의 관심 클래스도 같은 전역 인덱스로 식별합니다. 짧은 이름의 기본 조회는 기존 전체 이름 형식을 유지합니다. 비기본 클래스 페이지와 진단 선택을 동시에 요청하거나 비분류 분석에 적용하면 422로 안내합니다. 재학습·원본 관측·예측 행·개인 모델 상태를 새로 조회하지 않습니다. 선택 공유된 분류 혼동행렬은 허용된 그림 필드만 전달합니다.

클래스명 **하나만으로도** 응답 한도를 넘으면 `label`을 부분 문자열로 바꾸지 않습니다. 해당 인덱스에 `status: unavailable_label_budget`, 원래 `character_count`, 이유와 같은 권한의 앱/분석 실행 API에서 확인하는 방법을 전달합니다. `returned_exact_labels`와 `unavailable_labels`를 따로 기록하며, 이 항목도 한 인덱스를 소비하므로 다음 페이지로 진행할 수 있습니다. 혼동행렬·평가·클래스 개수는 유지합니다. 관심/비관심 클래스가 너무 길 때 진단 응답도 클래스 인덱스·역할·확률 열을 보존합니다. Agent의 `validate_analysis`도 같은 방식으로 유효 상태·선택 범위의 건수·클래스 순서를 유지하고 이름만 명시적으로 조회 불가 처리합니다. 일반 UI/API의 원래 이름과 저장된 모델·분석 결과는 변경하지 않습니다.

## 저장된 시뮬레이션 결과

`get_analysis_result`는 저장된 시뮬레이션의 기존 마커와 설정·결과를 검증한 뒤 `scenario_output.kind: stored_hypothetical`을 제공합니다. 기본 조회에는 계산된 **기준/변경 두 경우만** 포함합니다. 수치 예측 또는 전역 클래스 인덱스별 확률, 공동 지원 상태, 학습 범위 밖 여부, 원본 실행 참조와 생성 시각을 전달합니다. 긴 클래스명은 같은 인덱스 페이지·조회 불가 상태를 재사용합니다. 원본 모델의 평가 근거는 보존하지만 이를 가상 입력의 정확도·신뢰수준·인과효과로 표현하지 않습니다.

Agent 기본 응답에 전체 시뮬레이션 입력, 모델 상태, 과거 예측 행, 민감도 곡선/격자 행을 추가하지 않습니다. 선택 공유한 그림은 별도 허용 목록을 사용합니다. 검증된 저장 시뮬레이션에 한해 확률 곡선 최대 51×20 또는 표면 최대 21²를 허용하고, 일반 분류 결과의 혼동행렬 검사와 구분합니다. 임의 분류 산점도를 시뮬레이션으로 간주하거나 상위 실행의 비공개 상태를 공유하지 않습니다. 다시 읽기·대시보드 저장·공유로 모델을 새로 학습하지 않습니다.
