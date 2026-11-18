# 2. Kubernetes 서비스 설치

[설치 목차](README.md) · 기반 서비스가 없으면 [3장](03-platform.md)부터 준비한다.

## 준비물

- Linux 노드의 지원 중인 Kubernetes 클러스터, 해당 서버와 호환되는 kubectl, Helm 3, 이미지 레지스트리. CI Helm 검사는 3.17.3을 사용한다.
- PostgreSQL 데이터베이스/계정, RabbitMQ AMQP URL, S3 버킷/접속 권한.
- 서비스·인증 도메인과 TLS 인증서, OIDC IdP와 인증 프록시.
- 노드 scratch 공간, 이미지 pull 권한, 외부 서비스로의 네트워크 경로.
- namespace `prism`, Helm release `analytics`를 아래 예제에서 사용한다.

개인용 Docker/local 모드에 API replica만 추가해서 cluster가 되는 것은 아니다. 모든 앱 구성요소가 `DATA_VIZ_MODE=cluster`로 실행하며 PostgreSQL·RabbitMQ·S3를 공유하고, 실제 JWT 검증과 workspace claim으로 요청을 격리해야 한다. chart가 실행 모드를 설정한다.

**Prism Helm chart는 DB·RabbitMQ·S3·IdP·Ingress Controller를 설치하지 않는다.** 이미 사용하는 관리형 서비스를 연결해도 된다. PostgreSQL은 메타데이터, RabbitMQ는 작업 전달, S3는 영속 데이터 파일 역할이다.

### 필수 구성과 전체 기능의 추가 조건

| 범위 | 설치 전에 준비할 것 |
| --- | --- |
| 기본 다중 사용자 | PostgreSQL DB/schema 생성·migration 권한, RabbitMQ 전용 vhost와 계정, private S3 버킷과 읽기/쓰기/목록/삭제 권한, JWT issuer/audience/JWKS와 workspace claim, 인증 프록시·TLS |
| 외부 데이터 연결 | API/worker에서 원본 접근, 관리자 등록 권한, 공통 `PRISM_CONNECTOR_ENCRYPTION_KEY`, 공급자별 드라이버·CA·자격증명; [4장](04-connectors.md) |
| AI | OpenAI 호환 endpoint/model과 API 키, `PRISM_AI_ENCRYPTION_KEY`, 필요 시 내부 호스트 허용; [5장](05-options.md) |
| 예약 보고서 | SMTP endpoint/발신 허용 정책, `PRISM_SMTP_ENCRYPTION_KEY`; 웹 빌드·Chromium·글꼴은 앱 이미지에 포함 |
| 자유 Python | 별도 executor 이미지, UID/GID 10001에 쓰기 가능한 전용 RWX PVC/CSI, NetworkPolicy를 집행하는 CNI, 필요한 sandbox RuntimeClass; [5장](05-options.md) |
| 자동 확장/직접 업로드 | API HPA용 Metrics Server, worker용 KEDA/CRD; 직접 업로드는 브라우저 도달 가능한 S3 endpoint와 origin별 CORS |

각 기능의 키는 API와 worker에 동일하게 공급하고 재배포/복구 후에도 유지한다. 암호화 키는 일반 문자열이나 model signing key와 같은 형식이 아니라 **Fernet 키**여야 한다. 모든 기능을 켜더라도 사용하지 않는 외부 DB 제품이나 자체 AI GPU 서버를 함께 설치할 필요는 없다.

## 변수로 클러스터 설치

1. 사용할 앱 이미지를 빌드해 레지스트리에 올린다. PostgreSQL 데이터베이스, RabbitMQ vhost, 비공개 S3 버킷, 조직 인증·HTTPS 진입점을 준비한다. 아래 스크립트는 이 기반 서비스에 연결해 Prism 앱을 배포한다. [이미지 빌드](07-images.md) · [기반 서비스 준비](03-platform.md)
2. [클러스터 환경변수 예제](examples/cluster-install.env.example)를 저장소 밖의 전용 파일에 복사한다. 아래 명령의 경로는 운영자가 쓸 수 있는 실제 디렉터리로 바꾼다.

```bash
install -m 600 docs/install/examples/cluster-install.env.example /secure/prism/cluster.env
```

3. 파일을 편집한다. `PRISM_KUBE_CONTEXT`, `PRISM_NAMESPACE`, `PRISM_RELEASE`로 대상과 릴리스를 정하고 이미지·공개 주소·JWT·S3·공간별 관리자 ID를 실제 값으로 교체한다. `PRISM_HELM_VALUES`에는 기본 values 파일, `PRISM_HELM_OVERLAY`에는 추가로 적용할 values 파일을 지정한다. 추가 파일은 선택 사항이다. 차트 기본값 → 기본 파일 → 추가 파일 → 개별 환경변수 순서로 적용되며 뒤의 값이 우선한다. 예제 기본 파일은 HPA와 보존 정리 작업을 끈다. [전체 기능용 두 파일 설정](08-full-service.md#3-values-작성과-설치)
4. 런타임 Secret의 공급 방법을 정한다.

| `PRISM_SECRET_MODE` | 필요한 준비 | 재실행 |
| --- | --- | --- |
| `existing` (기본) | 대상 namespace에 운영자가 관리하는 Secret을 준비한다. 스크립트에는 Secret 이름만 지정한다. `PRISM_RUNTIME_SECRET`을 생략하면 values의 `runtime.existingSecret`을 사용한다. | 같은 Secret을 참조해 앱을 설치·업그레이드한다. |
| `create` | 비공개 파일 또는 프로세스 환경에 `PRISM_DATABASE_URL`, `PRISM_BROKER_URL`, `PRISM_MODEL_SIGNING_KEY`를 지정한다. 선택 연동의 암호화 키도 함께 추가할 수 있다. 설치 계정에는 Secret과 필요한 경우 namespace 생성 권한이 필요하다. | Secret이 이미 있으면 전달한 키가 일치할 때 재사용한다. 값이 다르면 중단하므로 자격증명 교체는 운영 절차로 진행한다. |

예제에서 `PRISM_DATABASE_URL`은 **Prism 메타데이터용 PostgreSQL** 주소다. 분석 대상 DB의 URI는 설치 후 **설정 → 데이터 연결**에서 등록한다. S3는 workload identity를 사용하거나 앱 전용 `PRISM_S3_ACCESS_KEY_ID`·`PRISM_S3_SECRET_ACCESS_KEY`를 지정한다. 임시 S3 자격증명에는 `PRISM_S3_SESSION_TOKEN`도 지정한다. Secret의 키 이름과 TLS 요구사항은 [런타임 Secret](#런타임-secret)에서 확인한다.

5. 먼저 설정을 렌더링해 확인한다. 이 단계는 Helm과 Python 3로 차트를 오프라인 검사한다. 두 번째 명령은 선택한 Kubernetes context에 실제로 설치·업그레이드한다.

```bash
./scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
./scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
```

설치 후 앱의 readiness를 확인하고 두 계정으로 로그인해 DB·스토리지 접근과 사용자 권한을 점검한다. 업그레이드할 때도 같은 namespace·릴리스 이름과 운영용 values·환경 파일을 지정해 기존 선택 기능과 리소스 설정을 적용한다. 추가 values가 두 개 이상 필요하거나 GitOps로 관리하는 환경에서는 아래 수동 Helm 절차를 사용할 수 있다. [두 계정으로 설치 확인](#두-계정으로-설치-확인)

## 이미지 준비

[7. 이미지 빌드·배포](07-images.md)에서 앱 이미지를 빌드하고 레지스트리에 push한다. 해당 장에 BuildKit, 잠금 의존성, CA/프록시, CPU 아키텍처, 별도 Python executor 이미지와 업데이트 절차가 있다. 운영에서는 재현 가능한 commit 태그 또는 digest를 사용하며 예시 이미지 태그가 레지스트리에 있다고 가정하지 않는다.

```bash
kubectl create namespace prism --dry-run=client -o yaml | kubectl apply -f -
```

private 레지스트리는 `kubernetes.io/dockerconfigjson` Secret을 사전에 만들고 `imagePullSecrets: [{name: registry-pull}]`을 values에 추가한다. CI/Secret 관리 도구로 주입하며 토큰을 Git·values에 넣지 않는다. migration hook도 같은 pull 권한이 필요하다.

Helm `image.repository`와 `image.tag`를 실제 push한 경로/commit으로 맞춘다. Helm 자체가 이미지를 빌드하거나 push하지 않는다.

## 런타임 Secret

Kubernetes Secret은 그 자체로 암호화 보관소가 아니다. 클러스터의 encryption-at-rest/RBAC 또는 외부 Secret 관리자를 사용한다. 로컬 파일로 주입한다면 저장소 밖에 `chmod 600` 파일을 만들고 아래 키를 입력한다. URL 비밀번호의 특수문자는 URL 인코딩한다.

```dotenv
PRISM_DATABASE_URL=postgresql://prism:URL_ENCODED_PASSWORD@postgres.example.com:5432/prism?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt
PRISM_BROKER_URL=amqps://prism:URL_ENCODED_PASSWORD@rabbit.example.com:5671/prism
PRISM_MODEL_SIGNING_KEY=REPLACE_WITH_RANDOM_STABLE_KEY_AT_LEAST_32_BYTES
AWS_ACCESS_KEY_ID=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
AWS_SECRET_ACCESS_KEY=REPLACE_IF_NOT_USING_WORKLOAD_IDENTITY
```

PostgreSQL은 운영 preflight 요구사항인 `sslmode=verify-full`로 서버 인증서와 호스트명을 검증한다. 위 `sslrootcert`는 이미지의 OS CA bundle 경로다. 자체 CA라면 신뢰할 CA를 포함한 이미지 또는 파일 마운트를 준비하고 **migration Job에도 같은 신뢰 경로**를 제공한다. Secret에 경로를 적는 것만으로 CA 파일이 생성되지는 않는다.

`PRISM_MODEL_SIGNING_KEY`는 모든 Pod에서 동일하고 재배포 후에도 유지되어야 한다. `python -c 'import secrets; print(secrets.token_hex(32))'` 등으로 한 번 생성해 Secret 저장소에 보관한다. 데이터 연결의 `PRISM_CONNECTOR_ENCRYPTION_KEY`는 [4장](04-connectors.md), AI/SMTP 암호화 키는 [5장](05-options.md)에서 별도로 추가한다. 예시의 `REPLACE_*` 문자열은 유효한 키나 자격증명이 아니다. IAM workload identity를 쓰면 정적 AWS 키 두 줄은 제거한다.

```bash
kubectl -n prism create secret generic prism-runtime \
  --from-env-file=/secure/path/prism-runtime.env
```

위 `/secure/path`는 접근 제한된 실제 디렉터리로 바꾼다. `.env` 파일을 만들기만 해서는 Pod에 로드되지 않으며 `--from-env-file`로 Secret을 생성해야 한다. 설치 전에 Secret과 버킷, RabbitMQ vhost/권한이 존재해야 한다. migration hook은 앱 ConfigMap 생성 전 실행되므로 DB URL을 Secret에 넣어야 한다. 기존 Secret 변경은 관리 도구로 적용하고 앱 Deployment를 rolling restart한다. Secret 환경변수는 실행 중인 프로세스에 자동 반영되지 않는다.

## 사용자와 워크스페이스 설정

1. **조직 인증 서비스(IdP)**에서 사람마다 고유한 사용자 ID(`sub`)를 발급한다. 함께 일할 사용자에게는 같은 팀 ID를 기본 `workspace` 또는 추가 소속 목록 `workspaces`에 넣는다. 기본 공간 값이 생략되면 Prism은 각 사용자의 `sub`를 기본 공간으로 사용한다. 소속은 IdP 관리자가 지정한다.
2. 브라우저용 **인증 프록시**가 로그인 세션을 처리하고 사용자별 서명 JWT를 API에 `Authorization: Bearer` 헤더로 전달하도록 설정한다. Helm의 issuer·audience·JWKS는 실제 전달되는 토큰에 맞춘다. API 클라이언트는 유효한 Bearer 토큰을 직접 보낼 수 있다. [인증 프록시 설치 예](03-platform.md#인증과-외부-진입점)
3. Helm 예제의 `runtime.workspaceAdmins`에서 팀 ID 아래에 초기 관리자의 실제 `sub`를 지정한다. 첫 접속자가 자동으로 관리자가 되지는 않는다. 소속이 확인된 일반 사용자는 해당 공간에 처음 접근할 때 구성원으로 등록된다. 관리자는 **설정 → 계정 관리**에서 역할과 이용 상태를 바꾸거나 계정 ID를 미리 등록할 수 있다. 로그인 계정 발급과 공간 소속 변경은 IdP에서 처리한다. [설정 예제](examples/cluster-values.yaml) · [역할별 작업 범위](../product/accounts.md#역할별-작업-범위)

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

다른 터미널에서 health/readiness를 확인한다.

```bash
curl --fail http://127.0.0.1:8000/api/health
curl --fail http://127.0.0.1:8000/api/ready
```

`/api/health`는 프로세스 생존, `/api/ready`는 서비스 준비 상태 확인용이다. hook은 성공 시 삭제되므로 성공한 migration Job이 목록에 없을 수 있다. 실패하면 `kubectl -n prism logs job/analytics-prism-migrate`와 `helm -n prism status analytics`로 확인한다. 보호된 데이터 API는 인증 없이 접근할 수 없어야 한다. 브라우저 서비스 공개는 [OIDC 프록시 구성](03-platform.md#인증과-외부-진입점)을 완료한 뒤 수행한다. API Service만 직접 공개해서 브라우저 로그인이 해결되는 구조는 아니다.

### 두 계정으로 설치 확인

실제 서비스 주소를 서로 독립된 브라우저 프로필에서 연다. 같은 팀 소속 관리자 A와 구성원 B를 사용한다. A에게만 추가 공간을 부여하면 공간 경계도 확인할 수 있다.

| 확인 위치 | 기대 결과 |
| --- | --- |
| 각 계정의 **설정 → 내 프로필** | 로그인 방식은 모두 **외부 인증 서비스**, 계정 ID는 서로 다르며 현재 역할은 각각 **관리자**, **구성원**이다. |
| B의 홈과 설정 | 공통 팀 공간은 홈에 보이고 A 전용 공간은 보이지 않는다. B가 테마를 저장해도 A의 프로필 설정은 그대로다. **계정 관리**는 A에게만 보인다. |
| 팀 공간의 테스트 대시보드 | A가 소유한 보드에 B의 조회 권한을 부여하면 B가 보드를 열고 차트를 조회할 수 있다. B의 화면에서는 보드 편집이 제한된다. |

두 계정 모두 **로컬 단일 사용자**로 표시되면 서비스가 가리키는 API의 실행 모드를 확인한다. **외부 인증 서비스**이지만 ID가 같으면 프록시가 사용자마다 다른 토큰을 전달하는지 확인한다. ID가 다르고 팀 공간만 보이지 않으면 IdP가 발급한 팀 소속을 확인한다.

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

이미지와 chart는 UID/GID **10001:10001**, non-root, 읽기 전용 루트로 실행한다. chart의 scratch init container가 `emptyDir`에 `/scratch/tmp`를 만들고 Pod `fsGroup: 10001`을 설정한다. 추가 PVC/호스트 마운트도 이 ID의 접근 권한을 충족해야 하며 CSI의 fsGroup 동작을 확인한다. 일반 API/worker는 공유 파일시스템 없이 S3와 임시 캐시를 사용한다. **자유 Python Kubernetes executor만 전용 RWX PVC가 필요하다.** 일반 worker의 `emptyDir`은 재시작 시 사라져도 되는 캐시이며 영속 저장소 대신 사용할 수 없다.

## 확장 전 확인

chart 기본값은 API HPA가 켜져 있지만 이 장의 `cluster-values.yaml` 예시는 HPA·Ingress·maintenance를 끈다. 예시대로 설치한 뒤 필요한 의존성을 확인하고 명시적으로 활성화한다. API HPA는 Metrics Server 설치 후 `api.hpa.enabled: true`로 켠다. worker 자동 확장은 KEDA 설치 후 `keda.enabled: true`로 켠다. 수동 replicas 제어와 autoscaler를 동시에 운영하지 않는다. `runtime.workspaceRunningInteractive`, `workspaceRunningBatch`, `maxWorkspaceJobs`, `maxGlobalJobs`와 DB 연결 수를 함께 계획한다.

기본 replica 8개(API 2, worker 4, dispatcher 2)의 앱 리소스 요청 합은 약 **4.7 CPU / 9.25 GiB RAM / 42 GiB ephemeral-storage**이며 기반 서비스·시스템 Pod·migration·rolling update 여유는 별도다. 이 값은 노드 최소 사양이나 큰 데이터 작업의 메모리 보장이 아니다. 기본 `runtime.cacheBytes`는 8 GiB, worker scratch는 24 GiB다. 현재 Parquet 조회는 S3 range read를 사용하므로 8 GiB 전체 객체 캐시보다 큰 Parquet라는 이유만으로 조회가 차단되지는 않는다. 업로드·포맷 변환·가져오기·결과 물질화는 로컬 staging/spill과 해당 실행 경로의 캐시 공간이 여전히 필요하다. 여러 Pod를 늘리기 전에 단일 최대 작업이 들어갈 메모리·캐시·spill 공간부터 확보한다. `PRISM_DB_POOL_SIZE`는 프로세스별 한도이므로 worker 자식 프로세스·migration·모니터링 여유까지 DB 연결 예산에 반영한다.

설치 후 [운영 인수 검사](06-operations.md)를 완료한다. 로컬 SQLite 데이터를 cluster로 자동 이전하는 설치 절차는 없으며 데이터 재등록/별도 이관 계획이 필요하다.

## 검증 범위

Helm lint/template 성공은 실제 Kubernetes 배포 성공과 다르다. 목표 클러스터에서 이미지 pull, migration, readiness, 실제 사용자 로그인과 workspace 격리, 작업 실행과 결과 재조회까지 확인한다. 자유 Python을 켜면 실제 Job의 PVC 권한, 출력 제한, timeout, CNI 네트워크 차단도 추가 검증한다. Docker executor 시험만으로 Kubernetes/CNI 검증을 대체하지 않는다.

작업별 접수 예산은 `runtime.workspaceInteractiveUnits`·`workspaceBatchUnits`(기본 각각 8), 사용자별 한도는 `actorRunningPerLane`(2)·`actorMaxJobs`(10)으로 조절한다. 기존 작업 수 제한과 함께 적용하며 크레딧은 메모리 제한이 아니다. [운영 안내](../operations/README.md)의 작업 종류별 접수 예산을 확인하고 설정 → 운영 상태에서 적용값을 조회한다.
