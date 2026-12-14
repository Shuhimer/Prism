# 외부 MCP 서버 연결

[English](external-mcp.md) · 한국어

Prism 관리자는 AI 에이전트가 지정된 외부 MCP 도구에서 데이터를 읽도록 설정할 수 있습니다. 신뢰할 수 있는 엔드포인트를 선택하고 에이전트와 설정된 AI 제공자에게 전달해도 되는 결과를 반환하는 도구만 허용하세요. 에이전트는 설정된 서버 ID로 도구를 검색하고 호출합니다.

Prism 백엔드 환경에 `PRISM_EXTERNAL_MCP_SERVERS`를 설정하고 백엔드를 재시작합니다. 서버 ID를 키로 쓰는 JSON 객체를 설정하세요. 각 항목에 전체 Streamable HTTP 엔드포인트와 허용할 도구의 정확한 이름을 지정합니다. 서버는 선택한 각 도구에 `readOnlyHint: true`를 제공해야 합니다. 인증이 필요한 경우 `token_env`에 대상 서버의 Bearer 토큰을 담은 별도 환경 변수 이름을 지정합니다.

```sh
export PRISM_EXTERNAL_MCP_SERVERS='{
  "reports": {
    "url": "https://reports.example.com/api/mcp",
    "tools": ["list_datasets", "dataset_metadata"],
    "token_env": "REPORTS_MCP_TOKEN",
    "workspaces": ["replace-with-prism-workspace-id"]
  }
}'
```

예시를 사용하려면 배포 환경의 시크릿 관리 방식으로 `REPORTS_MCP_TOKEN`을 설정하세요. 다른 로컬 Prism 인스턴스에 연결하려면 대상의 [MCP 엔드포인트](mcp.ko.md)를 활성화하고 `http://127.0.0.1:8001/api/mcp`와 같은 루프백 URL 및 해당 인스턴스의 토큰을 사용합니다. 루프백 이외의 대상과 모든 클러스터 연결에는 HTTPS를 사용합니다.

클러스터 모드의 `workspaces`에는 서버를 사용할 수 있는 **호출 측** Prism 워크스페이스 ID를 지정합니다. 목록을 생략하면 클러스터의 어느 워크스페이스에도 접근 권한을 부여하지 않습니다. 허용된 워크스페이스의 구성원은 설정된 서비스 토큰을 공유합니다. 토큰과 대상 계정의 권한은 구성원이 열람할 수 있는 데이터로 한정하세요. 다른 Prism 클러스터에 연결할 때 필요한 경우 고정 URL의 `?__workspace=<id>`로 **대상** 워크스페이스를 지정합니다. Helm 설정의 `runtime.existingSecret`이 가리키는 Secret에 JSON과 토큰 환경 변수를 추가하고 API 및 에이전트 워커 파드를 재시작합니다.

대상 서버는 Streamable HTTP에서 JSON 응답을 제공해야 합니다. Prism은 `2025-11-25`, `2025-06-18`, `2025-03-26` 프로토콜 버전을 협상합니다. 각 도구 작업에는 10초의 시간 제한, 최대 4페이지의 검색 제한, 요청 및 결과 크기 제한이 적용됩니다. Prism은 모든 요청에 설정된 URL을 사용하며 리디렉션을 거부합니다.

예시 구성을 확인하려면 에이전트에 `reports`의 데이터셋을 나열해 달라고 요청합니다. 서버를 찾을 수 없으면 호출 측 워크스페이스 ID와 백엔드 환경 변수를 확인하세요. 서버가 표시되지만 도구를 사용할 수 없으면 도구 이름, 읽기 전용 표시, 대상 계정의 접근 권한을 확인하세요.
