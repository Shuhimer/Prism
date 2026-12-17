# MCP 엔드포인트

[English](mcp.md) · 한국어

Prism은 선택적으로 활성화하는 무상태 MCP 엔드포인트를 제공합니다. `PRISM_MCP_ENABLED=1`로 설정하면 `POST /api/mcp`를 사용할 수 있습니다. JSON 응답을 사용하는 Streamable HTTP와 프로토콜 버전 `2025-06-18`을 지원하며, 클라이언트는 `Accept: application/json, text/event-stream`을 보내야 합니다. `Origin` 헤더가 있는 요청은 거부됩니다.

로컬 배포에서는 32자 이상의 무작위 비밀값을 `PRISM_MCP_TOKEN`에 설정하고 Bearer 토큰으로 보내세요. 예를 들어 `openssl rand -hex 32`로 생성할 수 있습니다. 클러스터 배포에서는 기존 인증 방식을 사용합니다. 자격 증명을 소스 관리에 포함하지 말고 환경을 변경한 뒤 Prism을 재시작하세요.

읽기 전용 도구는 `list_datasets`, `dataset_overview`, `dataset_metadata`, `workspace_metadata`, `chart_catalog`, `read_chart_aggregates`, `analysis_catalog`, `analysis_guidance`, `recommend_analysis_features`, `validate_analysis`, `get_analysis_result`입니다. `PRISM_MCP_ALLOW_ANALYSIS=1`을 설정하면 `run_analysis`도 사용할 수 있습니다. MCP는 UI 동작이나 관리자 쓰기 작업을 제공하지 않습니다.

로컬 서버에서 설정한 토큰으로 초기화를 확인하세요.

```sh
curl -sS http://localhost:8000/api/mcp \
  -H "Authorization: Bearer $PRISM_MCP_TOKEN" \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'
```

사용 가능한 도구를 확인하려면 같은 헤더와 함께 `-d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'`를 사용하세요. 실제 배포 환경의 주소와 인증 방식으로 예제를 변경하세요.

## 권한과 배포

로컬 설치는 루프백 주소에서만 사용하세요. MCP 토큰은 이 엔드포인트에만 적용되며 로컬의 모든 워크스페이스에 접근할 수 있습니다. 팀 환경에서는 클러스터 모드와 HTTPS를 사용하세요. 요청마다 서명된 JWT, 워크스페이스 멤버십, 계정 상태를 확인합니다. `?__workspace=<id>`로 작업 공간을 지정하거나 기본 공간을 사용하세요. Helm에서는 `runtime.existingSecret`으로 지정한 Secret에 활성화 옵션 두 개를 추가한 뒤 API Pod를 재시작합니다. 클러스터에 로컬 공용 토큰을 설정할 필요가 없습니다.

지원 프로토콜은 `2025-03-26`, `2025-06-18`, `2025-11-25`입니다. 초기화 이후에는 협상한 버전을 `MCP-Protocol-Version` 헤더에 지정하세요. JSON 요청과 응답은 각각 최대 1 MiB입니다. 페이지를 나누거나 필요한 컬럼만 선택하세요. 데이터셋 이름과 레이블에 포함된 문구를 지시로 해석하지 마세요. 결과에 범주명과 집계값이 포함되므로 해당 정보를 전달해도 되는 클라이언트만 연결하세요. 도구 이력에는 등록된 도구 이름, 처리 결과 상태와 소요 시간만 기록합니다.

## 사용량 제한

인증된 사용자마다 워크스페이스별 사용량 한도가 적용됩니다. 클러스터의 API 복제본은 PostgreSQL의 카운터를 공유합니다. 로컬 설치에서는 SQLite를 사용하며 같은 워크스페이스에서 설정된 Bearer 토큰으로 접속하는 클라이언트가 동일한 사용자 한도를 공유합니다.

| 설정 | 분당 기본값 | 적용 대상 |
| --- | ---: | --- |
| `PRISM_MCP_REQUESTS_PER_MINUTE` | 60 | 등록되지 않은 도구를 포함한 `tools/list` 및 `tools/call` 요청 |
| `PRISM_MCP_SUBMISSIONS_PER_MINUTE` | 5 | `run_analysis` 제출 시도. 전체 요청 한도에도 포함됩니다. |

두 값을 양의 정수로 설정하고 제출 한도를 요청 한도보다 낮게 유지하세요. 모든 API 복제본에서 동일한 값을 사용하세요. 카운터는 UTC 기준 매분 시작 시 초기화됩니다. 한도를 초과하면 HTTP 429와 함께 대기 시간을 초 단위로 나타내는 `Retry-After` 헤더를 반환합니다. 초기화와 ping은 도구 한도를 소모하지 않습니다. 도구 이력은 제한된 요청을 기록하며, 등록되지 않은 도구에는 고정된 이름을 사용하고 인자, 토큰, 결과는 기록에서 제외합니다.

클러스터에 사용량 제한이 적용된 빌드를 배포하기 전에 메타데이터 마이그레이션을 실행하세요. 카운터를 사용할 수 없거나 설정이 잘못되면 도구 목록 조회와 호출이 HTTP 503을 반환하며 분석 작업은 제출 전에 차단됩니다. 카운터 저장소가 복구될 때까지 MCP를 중지하려면 모든 API 복제본에서 `PRISM_MCP_ENABLED=0`으로 설정하고 재시작하세요.

## 분석 실행 예시

1. `list_datasets`에서 찾은 `dataset_id`로 `dataset_metadata`를 호출하세요. `offset`과 `limit`으로 페이지를 나눕니다.
2. 그룹별 차트 집계는 `read_chart_aggregates`에 `dataset_id`, `group_by`, `measure`, `aggregation`을 담은 `draft`를 전달하세요. 순위를 해석하기 전에 생략된 그룹 수를 확인하세요.
3. 아래 예시의 ID와 컬럼을 실제 값으로 바꿔 `validate_analysis`를 호출하세요. 입력이 유효하고 실행이 허용된 경우 같은 인자로 `run_analysis`를 호출합니다. 분석 작업은 서버 자원을 사용합니다. 제출 결과가 불확실하면 자동 재시도를 피하세요.
4. 반환된 ID로 `get_analysis_result`에 `{"job_id":"<반환된 id>"}`를 전달해 종료 상태까지 확인하세요. 성공 시 요약된 분석 결과를 제공합니다. 이 연결에서는 대시보드 저장이나 현재 브라우저 화면 변경을 지원하지 않습니다.

```json
{"dataset_id":"<dataset id>","config":{"method":"descriptive","features":["sales"]}}
```
