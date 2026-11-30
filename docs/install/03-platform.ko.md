# 기반 서비스와 조직 로그인 준비

[English](03-platform.md) · 한국어

[설치 목차](README.ko.md) · [팀 서비스 설치](02-cluster.ko.md)

기존 관리형 데이터베이스·큐·스토리지를 사용한다면 해당 접속 정보와 권한부터 준비합니다. 브라우저 로그인에는 조직의 IdP와 인증 프록시가 필요합니다.

## 클러스터 구성

```mermaid
flowchart LR
  U[브라우저] --> G[HTTPS Ingress / OIDC 프록시]
  G --> A[FastAPI + 정적 웹]
  I[OIDC IdP] --> G
  A --> P[(PostgreSQL 메타데이터)]
  A --> S[(S3 원본·결과)]
  D[Dispatcher / 스케줄러] --> P
  D --> Q[RabbitMQ]
  Q --> W[대화형·배치 Celery Worker]
  W --> P
  W --> S
  W --> E[선택: 외부 DB·파일·Lakehouse]
  W --> J[선택: 격리 Python Job + RWX PVC]
  W --> M[선택: SMTP]
  A --> L[선택: OpenAI 호환 모델 API]
  W --> L
```

## 설치 순서와 외부 차트

아래 외부 차트 버전은 설치 예제의 고정값이며 Prism이 보장하는 최소 버전이나 현재 최신 버전 목록이 아니다. 설치 시 해당 저장소의 존재 여부·Kubernetes 지원 범위·보안 공지를 확인하고 조직에서 검증한 버전을 사용한다. 업그레이드는 별도로 검증하며 `latest`로 자동 추적하지 않는다.

```bash
kubectl create namespace prism
helm repo add cnpg https://cloudnative-pg.github.io/charts
helm repo add traefik https://traefik.github.io/charts
helm repo add oauth2-proxy https://oauth2-proxy.github.io/manifests
helm repo add seaweedfs https://seaweedfs.github.io/seaweedfs/helm
helm repo update
```

기존 Ingress Controller·DB operator가 있으면 중복 설치하지 않는다. 운영 기반 서비스는 전용 namespace/노드 풀을 사용할 수 있다. 이 문서의 데이터 서비스 예제는 연결을 쉽게 보기 위해 `prism` namespace를 사용한다.

PostgreSQL·RabbitMQ·S3를 직접 설치하는 경우 구성 명령과 준비해야 할 권한을 확인하세요. [저장소와 작업 큐 설치](reference/platform-services.ko.md)

## 인증과 외부 진입점

기존 조직 IdP에 OIDC 클라이언트를 등록하고 브라우저 로그인과 HTTPS를 인증 프록시에서 처리합니다. 사용자의 서명된 JWT가 API에 `Authorization: Bearer` 헤더로 전달되는지 확인하세요. 토큰의 issuer·audience·JWKS와 Helm 설정이 일치해야 합니다. 게이트웨이를 우회하는 외부 API 접근은 제한합니다. [Keycloak·Ingress·OIDC 프록시 설정 예](reference/oidc-gateway.ko.md)

## 여러 워크스페이스 선택

인증 토큰에 기본 `workspace` 외에 문자열 배열 `workspaces`를 넣습니다. 예:

```json
{"sub":"alice","workspace":"sales","workspaces":["sales","research"]}
```

`PRISM_JWT_WORKSPACE_CLAIM`(기본 `workspace`)은 기본 공간, `PRISM_JWT_WORKSPACES_CLAIM`(기본 `workspaces`)은 추가 소속 목록입니다. Helm은 각각 `runtime.workspaceClaim`, `runtime.workspacesClaim`으로 설정합니다. 목록은 최대 100개이며 ID는 1~200자 문자열입니다. 목록이 없으면 기존 단일 공간 동작을 유지합니다. 기본 claim이 없으면 기존과 같이 subject 공간을 포함합니다.

홈에서 선택한 공간을 API의 `__workspace` 쿼리로 전달하며, 서버는 매 요청마다 검증된 토큰의 소속 목록에 포함되는지 확인합니다. 임의 `X-Workspace` 헤더는 사용하지 않습니다. 이 두 claim은 관리자가 통제해야 하며 사용자가 프로필에서 수정하게 해서는 안 됩니다. 소속 변경은 새 토큰이 발급된 뒤 반영되므로 IdP의 세션 갱신·토큰 만료 정책을 함께 구성하세요. 앱의 계정 사용 중지는 요청마다 별도로 검사합니다.

홈에서 접근 가능한 공간을 확인하고 두 탭에서 서로 다른 공간을 여세요. 데이터셋·작업·대시보드가 섞이지 않는지, 목록에 없는 공간 선택이 403인지, 공간별 관리자와 대시보드 공유 권한이 적용되는지 확인합니다. [홈 사용자 안내](../product/workspaces.ko.md)

## 선택 기능용 기반 자원

기본 조회·차트·정형 전처리에는 RWX PVC나 Kubernetes Job 생성 권한이 필요하지 않다. 자유 Python 전처리를 켤 경우 [선택 기능](05-options.ko.md)과 [이미지 빌드](07-images.ko.md)를 완료하고 다음을 추가한다.

- 별도 executor 이미지와 namespace 안의 기존 RWX PVC. PVC는 UID/GID 10001이 쓸 수 있어야 하며 용량/쿼터를 운영자가 정한다. chart는 PVC를 생성하지 않는다.
- `pythonPreparation.enabled: true`일 때 batch worker만 ServiceAccount token을 자동 마운트한다. chart가 부여하는 namespace Role은 `batch/jobs`의 `create/get/delete`이며 Pod나 Secret 조회 권한을 주지 않는다.
- 동적 Job에는 비신뢰 코드를 실행하는 `python`과 신뢰된 결과 복사를 수행하는 `export` 두 컨테이너가 있다. 앱 Deployment에 상주하는 sidecar가 아니다. 입력은 read-only PVC subPath, 코드 출력은 메모리 emptyDir, exporter만 승인된 결과 경로를 PVC에 쓴다. Job에는 ServiceAccount token을 마운트하지 않는다.
- Job label `prism-python-preparation=true`에 ingress/egress deny-all NetworkPolicy를 생성한다. CNI가 NetworkPolicy를 실제 집행해야 하며, 필요 패키지는 이미지 빌드 시 포함한다. 파일시스템 CSI·RuntimeClass 지원도 별도 확인한다.

데이터 연결·AI·SMTP는 선택 연동이다. 사용할 기능에 맞춰 API/worker egress와 안정적으로 보관한 `PRISM_CONNECTOR_ENCRYPTION_KEY`, `PRISM_AI_ENCRYPTION_KEY`, `PRISM_SMTP_ENCRYPTION_KEY`를 준비한다. connector는 별도 키가 없으면 AI encryption key를 사용하므로 처음 선택한 키 구성을 재배포/복구 때 유지한다. 앱 이미지의 Chromium·글꼴은 보고서 캡처에 필요하다. [선택 기능 설정](05-options.ko.md) · [인수 검사](06-operations.ko.md) · [자원 예산](reference/cluster-capacity.ko.md)
