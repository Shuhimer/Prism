# 사내 환경과 Prism 연결

[English](enterprise-directory.md) · 한국어

공개 Prism 릴리스를 원본으로 사용하고, 사내 저장소에는 Helm 오버레이, SSO 설정, 필요한 경우 조직도 구현만 둡니다. 세 가지 조직도 방식 모두 같은 프런트엔드를 사용합니다.

| 연동 | 사내 배포에서 준비할 설정 |
| --- | --- |
| Prism 운영 DB | 기존 런타임 Secret의 `PRISM_DATABASE_URL`로 PostgreSQL을 지정합니다. 분석할 원천 DB는 데이터 연결 설정에서 별도로 등록합니다. [런타임 Secret](helm-manual.ko.md) |
| 사내 SSO | 신뢰할 발급자·대상·JWKS와 워크스페이스 클레임 이름을 지정합니다. 다른 로그인 프로토콜을 사용하면 사내 게이트웨이가 Prism이 검증할 수 있는 서명된 JWT를 전달합니다. 업그레이드할 때는 기존 자산에 저장된 식별자와 동일한 `sub`를 유지합니다. [SSO 설정](oidc-gateway.ko.md) |
| 사용자·부서 검색 | 기본 계정 목록, 사내 HTTP 서비스, 사내 SDK를 사용하는 Python 패키지 중 하나를 선택합니다. |

## 연결 방식 선택

**기본 계정 검색.** 별도 설정 없이 워크스페이스에 등록된 계정을 검색합니다. 대시보드 내부 공유에서는 첫 로그인 전 사용자도 알고 있는 계정 ID로 초대할 수 있습니다. 검색 결과를 선택해도 워크스페이스 가입이나 권한 변경이 발생하지 않습니다.

**HTTP.** 기존 배포 이미지에 다음 Helm 오버레이를 적용합니다.

```yaml
runtime:
  existingSecret: prism-runtime
  directoryProvider: http
  directoryUrl: https://directory.internal.example/prism
  directoryTimeoutSeconds: 60
```

서비스용 Bearer 토큰이 필요하면 기존 Secret에 `PRISM_DIRECTORY_TOKEN`을 설정합니다. 위 설정에 대응하는 환경변수는 `PRISM_DIRECTORY_PROVIDER`, `PRISM_DIRECTORY_URL`, `PRISM_DIRECTORY_TIMEOUT_SECONDS`입니다. HTTP 소켓 타임아웃 기본값은 60초입니다. API Pod가 조직도 주소에 접근할 수 있도록 하고 사내 CA가 필요하면 신뢰 저장소에 추가하세요. 환경변수로 주입된 인증정보를 갱신했다면 API 프로세스를 재시작합니다. 조직도 토큰과 인사 DB 접속 정보는 서버에서 관리합니다.

**Python.** 사내 어댑터를 wheel로 빌드하고 해당 패키지의 `pyproject.toml`에 동기 함수를 등록합니다.

```toml
[project.entry-points."prism.directory.v1"]
corporate = "company_directory.provider:query"
```

`query(operation: str, request: dict) -> dict`가 받는 값과 반환값은 아래 HTTP 서비스와 같습니다. 사내 패키지는 SDK나 읽기 전용 인사 DB 연결, 타임아웃, 조회 범위를 관리합니다. 검색 결과는 한 페이지씩 반환하며 사용자 ID에는 이름·이메일 대신 로그인 시 전달되는 고정 subject를 씁니다.

사내 wheel과 의존성을 wheelhouse에 넣은 경우 아래 Dockerfile을 사내 저장소에 둘 수 있습니다.

```dockerfile
ARG PRISM_IMAGE
FROM ${PRISM_IMAGE}
USER root
COPY wheelhouse/ /tmp/wheelhouse/
RUN python -m pip install --no-index --find-links=/tmp/wheelhouse company-directory==1.0.0 && rm -rf /tmp/wheelhouse
USER 10001:10001
```

`--build-arg PRISM_IMAGE=<버전을 고정한 Prism 이미지>`로 빌드하고 배포 이미지와 `runtime.directoryProvider: corporate`를 지정합니다. wheel은 앱의 Python 버전과 의존성 잠금 파일에 맞춰 준비합니다. 사내 연동을 위해 공개 소스나 프런트엔드를 수정할 필요가 없습니다.

## 제공자 계약 v1

HTTP 서비스는 `<기본 주소>/v1/people`, `/v1/units`, `/v1/resolve`에 JSON POST를 받습니다. Python 함수의 operation 인자는 `people`, `units`, `resolve` 중 하나입니다. Prism 서버가 인증된 workspace와 actor를 전달합니다. 사내 제공자는 ID로 이름을 조회하는 경우까지 포함해 **세 동작 모두** workspace·actor·purpose별 인사정보 열람 범위를 적용해야 합니다. 신뢰하는 Prism 서비스의 호출만 허용하세요.

`purpose` 값은 대시보드 초대 시 `share`, 보고서 일정 소유권 이전 시 `transfer`입니다.

```json
{"workspace":"finance","actor":"subject-17","purpose":"share","board_id":"weekly","params":{"q":"Lee","unit_id":"sales","limit":30}}
```

| 동작 | 매개변수 | 페이지 항목 예시 |
| --- | --- | --- |
| `people` | 검색어 `q`, 선택한 `unit_id`, 조회 수와 다음 페이지 커서 | `{"subject":"subject-21","display_name":"이하나","unit_name":"영업팀"}` |
| `units` | 하위 부서를 조회할 `parent_id`, 조회 수와 커서. 부모가 비어 있으면 최상위 부서입니다. | `{"id":"sales","name":"영업팀"}` |
| `resolve` | 고정 ID 목록 `subjects` 최대 100개 | 요청한 ID 중 조회 권한이 있는 사용자만 반환합니다. |

HTTP 200 응답 본문 또는 Python 사전의 형식은 `{"items":[...],"next_cursor":null}`입니다. 목록은 요청 수 이하(최대 30건)로 반환하고, 다음 페이지가 있으면 문자열 커서를 제공합니다. ID 조회에는 페이지가 없습니다. 빈 목록도 유효합니다. 한 페이지 안에서 ID는 고유해야 하며 사용자의 부서명은 생략할 수 있습니다. 조직도 장애가 발생해도 이미 저장한 ID는 유지됩니다.

## 공개 소스 재반입 시 확인

1. 기본 설정에서 보드 소유자로 워크스페이스 사용자를 검색하고, 계정 ID로 직접 초대해 봅니다.
2. 사내 제공자로 부서를 펼치고 동명이인을 검색합니다. 선택한 ID가 SSO의 subject와 같은지, 다른 워크스페이스에서는 허용한 대상만 보이는지 확인합니다.
3. 워크스페이스 관리자로 수신자를 확인한 뒤 보고서 예약을 이전합니다. 새 담당자는 활성 계정이며 해당 대시보드 편집 권한이 있어야 합니다. 단순 조회 사용자가 소유자용 공유 검색을 실행할 수 없는지도 확인합니다.
4. 조직도 서비스를 잠시 중지하고, 기존 보드와 저장된 공유 권한을 확인한 뒤 서비스를 복구합니다. 다음 공개 릴리스에도 동일한 오버레이로 이 절차를 반복합니다.

사용자 선택기는 후보를 제공하고 최종 권한은 대시보드·예약 API에서 검증합니다. 다른 워크스페이스 게스트 초대에는 대상 공간과 정확한 계정 ID를, 예약 메일 수신자에는 이메일 주소를 사용합니다.
