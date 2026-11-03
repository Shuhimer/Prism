# 2. Kubernetes 서비스 설치

[설치 목차](README.md) · 기반 서비스가 없으면 [3장](03-platform.md)부터 준비한다.

## 준비물

- 지원 중인 Kubernetes 클러스터, kubectl, Helm 3 이상, 이미지 레지스트리.
- PostgreSQL 데이터베이스/계정, RabbitMQ AMQP URL, S3 버킷/접속 권한.
- 서비스·인증 도메인과 TLS 인증서, OIDC IdP와 인증 프록시.
- 노드 scratch 공간, 이미지 pull 권한, 외부 서비스로의 네트워크 경로.
- namespace `prism`, Helm release `analytics`를 아래 예제에서 사용한다.

**Prism Helm chart는 DB·RabbitMQ·S3·IdP·Ingress Controller를 설치하지 않는다.** 이미 사용하는 관리형 서비스를 연결해도 된다. PostgreSQL은 메타데이터, RabbitMQ는 작업 전달, S3는 영속 데이터 파일 역할이다.

## 이미지 준비

저장소의 Dockerfile은 웹 빌드, DB 드라이버, Java/JDBC 런타임, Chromium·글꼴을 포함한다. 운영에서는 재현 가능한 commit 태그 또는 digest를 사용한다. 예시 기본 이미지 태그가 레지스트리에 있다고 가정하지 않는다.

```bash
export PRISM_REGISTRY=registry.example.com/analytics
export PRISM_RELEASE_TAG=$(git rev-parse HEAD)
docker build -t "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG" .
docker push "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG"
kubectl create namespace prism
```

private 레지스트리는 `kubernetes.io/dockerconfigjson` Secret을 사전에 만들고 `imagePullSecrets: [{name: registry-pull}]`을 values에 추가한다. CI/Secret 관리 도구로 주입하며 토큰을 Git·values에 넣지 않는다. migration hook도 같은 pull 권한이 필요하다.

## 런타임 Secret

Kubernetes Secret은 그 자체로 암호화 보관소가 아니다. 클러스터의 encryption-at-rest/RBAC 또는 외부 Secret 관리자를 사용한다. 로컬 파일로 주입한다면 저장소 밖에 `chmod 600` 파일을 만들고 아래 키를 입력한다. URL 비밀번호의 특수문자는 URL 인코딩한다.

```dotenv
PRISM_DATABASE_URL=postgresql://prism:URL_ENCODED_PASSWORD@postgres.example.com:5432/prism?sslmode=require
PRISM_BROKER_URL=amqps://prism:URL_ENCODED_PASSWORD@rabbit.example.com:5671/prism
PRISM_MODEL_SIGNING_KEY=REPLACE_WITH_RANDOM_STABLE_KEY_AT_LEAST_32_BYTES
AWS_ACCESS_KEY_ID=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
AWS_SECRET_ACCESS_KEY=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
```

`PRISM_MODEL_SIGNING_KEY`는 모든 Pod에서 동일하고 재배포 후에도 유지되어야 한다. `python -c 'import secrets; print(secrets.token_hex(32))'` 등으로 한 번 생성해 Secret 저장소에 보관한다. AI/SMTP 암호화 키는 [5장](05-options.md)에서 추가한다. IAM workload identity를 쓰면 정적 AWS 키 두 줄은 제거한다.

```bash
kubectl -n prism create secret generic prism-runtime \
  --from-env-file=/secure/path/prism-runtime.env
```

설치 전에 Secret과 버킷이 존재해야 한다. migration hook은 앱 ConfigMap 생성 전 실행되므로 DB URL을 Secret에 넣어야 한다. 기존 Secret 변경은 관리 도구로 적용하고 앱 Deployment를 rolling restart한다. Secret 환경변수는 실행 중인 프로세스에 자동 반영되지 않는다.

## values 작성과 설치

[cluster-values.yaml](examples/cluster-values.yaml)을 복사해 placeholder를 수정한다. S3의 AWS 기본 endpoint를 쓰면 `s3Endpoint: ''`, `s3AddressingStyle: auto`를 사용한다. self-hosted S3는 TLS endpoint와 제공자의 addressing 방식을 맞춘다.

```bash
cp docs/install/examples/cluster-values.yaml /secure/path/prism-values.yaml
helm lint deploy/helm/prism -f /secure/path/prism-values.yaml
helm template analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml > /tmp/prism-rendered.yaml
helm upgrade --install analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml --wait --timeout 10m
kubectl -n prism get pods,svc,jobs
```

기본적으로 API 2개, interactive worker 2개, batch worker 2개, dispatcher 2개를 실행한다. migration Job은 적용되지 않은 순서형 DB migration을 수행한다. API가 뜨기 전에 migration 성공 여부를 확인한다. API의 Kubernetes Service는 **`analytics-prism:80`**이다.

```bash
kubectl -n prism port-forward service/analytics-prism 8000:80
```

다른 터미널에서 `/api/health`를 확인한다. 보호된 데이터 API는 인증 없이 접근할 수 없어야 한다. 브라우저 서비스 공개는 [OIDC 프록시 구성](03-platform.md#인증과-외부-진입점)을 완료한 뒤 수행한다. API Service만 직접 공개해서 브라우저 로그인이 해결되는 구조는 아니다.

## 네트워크와 스토리지

| 출발지 | 목적지 | 용도 |
| --- | --- | --- |
| 사용자 | HTTPS Ingress/프록시 443 | 웹·API·로그인 |
| 인증 프록시 | API Service 80, IdP 443 | 인증된 요청 전달 |
| API/worker/dispatcher | PostgreSQL 5432, RabbitMQ 5671/5672, S3 HTTPS | 메타데이터·작업·파일; 구성요소별 최소 권한 적용 |
| API/worker | IdP JWKS, 선택 모델 API·데이터 원본 | 토큰 검증 및 선택 연동 |
| 보고서 worker | SMTP 587/465 | 선택 예약 발송 |
| batch worker | Kubernetes API | Python Job 사용 시에만 |

DNS·인증서 갱신·레지스트리 pull 경로도 허용한다. RabbitMQ management 15672, DB, S3 관리 콘솔은 일반 사용자에게 공개하지 않는다. 자체 CA는 OS/드라이버 trust store에 배포하며 TLS 검증을 끄지 않는다. 현재 chart에 임의 `extraVolumes`/`extraEnv`를 추가하면 자동으로 사용되는 것은 아니다. CA·ADC 파일·SFTP known_hosts 등의 파일 마운트는 명시적인 chart 확장 또는 검토한 post-render/Kustomize 패치가 필요하다.

일반 API/worker는 공유 파일시스템 없이 S3와 임시 캐시를 사용한다. **자유 Python Kubernetes executor만 전용 RWX PVC가 필요하다.** 일반 worker의 `emptyDir`은 재시작 시 사라져도 되는 캐시이며 영속 저장소 대신 사용할 수 없다.

## 확장 전 확인

API HPA는 Metrics Server 설치 후 `api.hpa.enabled: true`로 켠다. worker 자동 확장은 KEDA 설치 후 `keda.enabled: true`로 켠다. 수동 replicas 제어와 autoscaler를 동시에 운영하지 않는다. `runtime.workspaceRunningInteractive`, `workspaceRunningBatch`, `maxWorkspaceJobs`, `maxGlobalJobs`와 DB 연결 수를 함께 계획한다.

기본 `runtime.cacheBytes`는 8 GiB, worker scratch는 24 GiB다. 큰 스냅샷은 캐시 한도를 넘으면 실패할 수 있다. 여러 Pod를 늘리기 전에 단일 최대 작업이 들어갈 메모리·캐시·spill 공간부터 확보한다. `PRISM_DB_POOL_SIZE`는 프로세스별 한도이므로 worker 자식 프로세스·migration·모니터링 여유까지 DB 연결 예산에 반영한다.

설치 후 [운영 인수 검사](06-operations.md)를 완료한다. 로컬 SQLite 데이터를 cluster로 자동 이전하는 설치 절차는 없으며 데이터 재등록/별도 이관 계획이 필요하다.
