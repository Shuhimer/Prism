# 3. 기반 서비스 설치

[설치 목차](README.md)

관리형 PostgreSQL·RabbitMQ·S3·OIDC를 사용할 수 있으면 해당 서비스의 엔드포인트를 [2장](02-cluster.md)에 연결한다. 아래는 직접 설치할 때의 시작 구성이다. **예제 배포만으로 백업·장애 도메인 분산·TLS·스토리지 HA가 완성되지는 않는다.** 사용 중인 Kubernetes 버전과 각 차트의 지원 범위를 확인한다.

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

## PostgreSQL

관리형이면 전용 DB와 사용자, TLS, 자동 백업/PITR, 연결 수 한도를 준비한다. 직접 설치 예:

```bash
helm upgrade --install cnpg cnpg/cloudnative-pg \
  --version 0.29.1 -n cnpg-system --create-namespace --wait
kubectl apply -f https://github.com/rabbitmq/cluster-operator/releases/download/v2.23.2/cluster-operator.yml
kubectl -n rabbitmq-system rollout status deployment/rabbitmq-cluster-operator
kubectl apply -f docs/install/examples/platform.yaml
kubectl -n prism get clusters.postgresql.cnpg.io,rabbitmqclusters,pvc
```

[platform.yaml](examples/platform.yaml)은 PostgreSQL과 다음 절의 RabbitMQ 리소스를 함께 만든다. namespace `prism`과 기본 영속 StorageClass가 먼저 있어야 한다. PostgreSQL primary 연결은 `prism-db-rw.prism.svc:5432`, 생성된 계정 Secret은 `prism-db-app`이다. Secret의 `uri` 또는 `username`/`password`를 Secret 관리 경로로 `prism-runtime`에 옮긴다. 터미널 로그에 자격증명을 출력하지 않는다. CNPG 인증서에 맞는 CA와 hostname 검증을 적용한다. 운영 preflight는 `sslmode=verify-full`을 요구한다. `sslmode=require`는 동일한 검증이 아니다. 기본 이미지에 없는 CA 파일을 추가하려면 검토한 이미지 또는 chart 마운트 확장이 필요하다.

Prism migration은 전용 DB/schema에서 테이블·인덱스 생성 및 변경을 수행한다. `prism` 사용자는 해당 schema의 `USAGE/CREATE`와 기존 Prism 객체에 대한 소유권/변경 권한이 필요하며, 단순 SELECT/INSERT 권한만으로 설치되지 않는다. 일반 설치에 DB superuser는 필요하지 않다. 현재 chart는 migration과 앱 모두 같은 `runtime.existingSecret`의 `PRISM_DATABASE_URL`을 사용한다. 별도 migration 계정을 사용하려면 hook Secret 참조를 명시적으로 확장한다. Secret 안 DB 비밀번호는 URL 인코딩한다.

3 replica는 백업을 대신하지 않는다. 노드/AZ 분산, PVC 장애 대응, CNPG의 지원되는 백업 플러그인과 별도 객체 버킷, WAL 보존/PITR을 구성하고 복구 시험한다. [공식 CNPG 문서](https://cloudnative-pg.io/documentation/)를 기준으로 대상 버전의 백업 절차를 적용한다.

## RabbitMQ

위 operator와 `RabbitmqCluster`가 큐 서비스를 만든다. 기본 endpoint는 `prism-mq.prism.svc:5672`, 계정 Secret은 `prism-mq-default-user`이다. 기본 예제의 AMQP는 내부 평문이므로 운영에서는 [operator TLS 구성](https://www.rabbitmq.com/kubernetes/operator/using-operator)을 적용하고 `amqps://...:5671/...`로 연결한다. TLS가 없는 시험 연결을 운영 값으로 그대로 옮기지 않는다.

Prism 전용 vhost `prism`과 전용 사용자를 management UI/API 또는 조직의 RabbitMQ 관리 도구로 만들고 해당 vhost의 configure/write/read 권한을 준다. `/` vhost를 선택하면 URL에서는 `%2F`로 인코딩한다. 앱은 `prism.interactive`, `prism.batch` durable direct exchange/queue를 선언하며 queue에는 `x-queue-type=quorum`을 지정한다. 이 이름의 기존 classic queue가 있으면 선언 충돌이 나므로 큐 유형 이전을 별도로 계획한다. consumer/publisher 모두 해당 vhost의 configure/write/read 권한이 필요하다. 운영 큐의 복제 방식/정책과 Celery 호환성을 검증한다. **RabbitMQ 노드가 3개라는 사실만으로 모든 큐가 복제되는 것은 아니다.** management 포트는 내부 운영 접근만 허용한다. 큐가 중단되었을 때 outbox 적체 및 복구 후 소비를 확인한다.

## S3 객체 스토리지

관리형 S3 권장 준비:

1. Prism 전용 private 버킷과 리전을 지정한다.
2. 서비스에 해당 버킷의 List/Get/Put/Delete 및 필요한 multipart 권한만 부여한다.
3. 버전 관리·서버 측 암호화·백업 정책을 정하고 복구 시험한다.
4. 전체 현재 객체를 날짜만 보고 삭제하는 lifecycle을 설정하지 않는다. 앱 GC가 참조를 확인한다.
5. 브라우저에서 접근할 endpoint를 정한다. 직접 업로드를 켤 때는 정확한 origin의 PUT CORS가 추가로 필요하다. 직접 업로드를 꺼도 export는 presigned URL redirect이므로 브라우저에서 객체 다운로드 endpoint에 접근할 수 있어야 한다. `runtime.s3PublicEndpoint`를 비워 두면 내부 `s3Endpoint`가 서명 URL에도 사용된다.

Parquet 조회는 HTTP Range와 `If-Match`, 객체에 version ID가 있으면 `VersionId`를 사용하는 조건부 읽기를 수행한다. S3 호환 스토리지는 올바른 `Content-Range`, `Content-Length`, ETag 및 version 응답을 반환해야 한다. 앱의 ranged-read 경로와 업로드·내보내기를 함께 시험한다. `GetObjectVersion`은 버전 고정 조회에, `DeleteObjectVersion`은 버전 지정 GC에 필요하다. 관리 preflight에는 `GetBucketVersioning`, `GetEncryptionConfiguration` 및 직접 업로드 시 `GetBucketCORS` 읽기 권한도 필요하다. 이 점검 권한과 버킷 생성/정책 변경 같은 관리 권한은 앱 계정과 구분할 수 있다.

IAM workload identity를 쓰려면 `serviceAccount.annotations`만 넣고 완료로 간주하지 않는다. chart는 API/interactive worker/dispatcher의 일반 ServiceAccount token 자동 마운트를 끄며, Pod identity webhook의 projected token과 trust binding이 실제로 주입되는지 확인한다. migration hook에는 앱 ServiceAccount가 지정되지 않으며 ConfigMap도 주입되지 않는다. hook은 DB migration만 수행한다. maintenance도 앱 ServiceAccount를 지정하지 않으므로 S3 정리에 workload identity가 필요하면 별도 chart 확장/검토한 패치가 필요하다.

직접 평가용 S3가 필요하면 SeaweedFS를 설치할 수 있다. 저장소의 통합 시험도 S3 호환 서버를 사용한다. 다음 예제는 **영속 PVC를 쓰는 단일 구성요소 평가 설치**로, 스토리지 HA를 제공하는 예제가 아니다.

저장소 밖 `/secure/path/seaweed-s3.json`을 권한 600으로 만들고 난수 키를 입력한다:

```json
{"identities":[{"name":"prism","credentials":[{"accessKey":"REPLACE_RANDOM_ACCESS_KEY","secretKey":"REPLACE_RANDOM_SECRET_KEY"}],"actions":["Admin","Read","Write","List","Tagging"]}]}
```

```bash
kubectl -n prism create secret generic prism-s3-auth \
  --from-file=seaweedfs_s3_config=/secure/path/seaweed-s3.json
helm upgrade --install lake seaweedfs/seaweedfs --version 4.52.0 \
  -n prism -f docs/install/examples/seaweed-values.yaml --wait --timeout 10m
kubectl -n prism get svc,pvc
```

조회된 S3 Service의 endpoint/port를 사용한다. 관리용 AWS CLI에 위 키를 비밀 경로로 로드한 뒤 버킷을 생성한다. `PRISM_S3_ADMIN_ENDPOINT`는 운영자가 접근할 수 있는 S3 주소다.

```bash
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api create-bucket --bucket prism
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api head-bucket --bucket prism
```

예제의 Admin 자격증명은 초기 구성용이다. 운영 앱에는 버킷 범위 최소 권한 자격증명을 별도 발급한다. 운영 자체 호스팅은 filer 메타데이터 HA·master quorum·volume 복제/용량·TLS·장애 도메인·백업을 [SeaweedFS 공식 문서](https://github.com/seaweedfs/seaweedfs/wiki)에 따라 설계한다. S3 호환 제품마다 versioning·CORS·암호화 지원이 다르므로 [preflight](06-operations.md)로 확인한다.

## 인증과 외부 진입점

Prism은 외부 OIDC/JWT 인증을 사용한다. Entra ID·Keycloak 등 기존 IdP를 사용할 수 있다. 직접 Keycloak을 설치한다면 [공식 컨테이너 설치](https://www.keycloak.org/server/containers)를 기준으로 다음을 준비한다.

- 고정 이미지 예: `quay.io/keycloak/keycloak:26.8.1`.
- Prism DB와 구분된 Keycloak DB/사용자와 영속 PostgreSQL.
- `KC_DB=postgres`, `KC_DB_URL`, `KC_DB_USERNAME`, `KC_DB_PASSWORD`를 Secret으로 주입.
- `KC_HOSTNAME=https://identity.example.com`, TLS 종료 프록시 뒤에서는 `KC_HTTP_ENABLED=true`, `KC_PROXY_HEADERS=xforwarded`를 설정하고 신뢰하는 프록시만 접근 허용.
- 최초 `KC_BOOTSTRAP_ADMIN_USERNAME`/`KC_BOOTSTRAP_ADMIN_PASSWORD`로 관리자 초기화 후 bootstrap 자격증명 제거.
- 운영 `start` 명령 사용; `start-dev`로 외부 서비스하지 않는다. 다중 replica는 Keycloak 자체 캐시/클러스터 구성까지 별도 설정한다.

컨테이너 실행 예(비밀 파일은 저장소 밖, 권한 600):

```bash
docker run -d --name prism-keycloak \
  --env-file /secure/path/keycloak.env \
  --publish 127.0.0.1:8080:8080 \
  quay.io/keycloak/keycloak:26.8.1 start
```

이 예제는 동일 호스트의 HTTPS reverse proxy가 `identity.example.com`을 8080으로 전달하는 구성이다. Kubernetes에서는 동일 환경을 Deployment/Secret/Service/Ingress로 옮기거나 공식 Keycloak operator를 사용한다. 외부 PostgreSQL에 상태를 저장하며 DB 백업을 별도 수행한다.

IdP에서 realm `analytics`, confidential OIDC client `prism`, 정확한 redirect URI `https://analytics.example.com/oauth2/callback`을 등록한다. 사용자의 `sub`와 **관리자가 통제하는** `workspace=analytics-team` claim을 토큰에 포함한다. workspace를 사용자가 프로필에서 임의 변경하게 하면 안 된다. 토큰 서명은 앱이 지원하는 RS256/ES256과 issuer의 JWKS를 사용한다. 초기 관리자의 실제 subject를 `runtime.workspaceAdmins`에 등록한다. 이메일 주소와 subject는 같다고 가정하지 않는다.

### Ingress와 OIDC 프록시

새 설치에는 사용 중인 유지보수되는 Controller를 선택한다. 다음은 Traefik 예다. 기존 환경의 Controller가 있으면 설치를 생략한다.

```bash
helm upgrade --install traefik traefik/traefik --version 42.3.0 \
  -n traefik --create-namespace --wait
```

LoadBalancer 주소로 DNS를 연결하고 조직 인증서 또는 cert-manager로 `prism` namespace에 `analytics-tls` TLS Secret을 만든다. 기존 nginx 전용 annotation을 Traefik에 복사하지 않는다.

oauth2-proxy용 Secret `prism-oidc`에 `client-id`, `client-secret`, `cookie-secret` 키를 넣는다. client-id는 `prism`, client-secret은 IdP가 발급한 값, cookie-secret은 oauth2-proxy 문서에 맞는 32바이트 난수의 base64 값이다. 예시 파일 `/secure/path/oidc.env`를 사용한다면:

```bash
kubectl -n prism create secret generic prism-oidc --from-env-file=/secure/path/oidc.env
helm upgrade --install prism-login oauth2-proxy/oauth2-proxy --version 10.7.1 \
  -n prism -f docs/install/examples/oauth-values.yaml --wait
```

[oauth-values.yaml](examples/oauth-values.yaml)의 도메인·issuer·허용 이메일 도메인을 수정한다. 사용자 그룹 허용 정책도 IdP에 적용한다. **Prism 자체 ingress는 비활성 상태로 유지**하고 공개 경로가 인증 프록시를 거치게 한다. Service/NetworkPolicy로 API 우회 접근도 제한한다.

이 예제의 `pass_authorization_header`는 **OIDC ID token을 Authorization Bearer로 전달**한다. 따라서 ID token에 workspace claim이 있어야 하고 Prism의 issuer/audience가 그 토큰의 `iss`/`aud`(client `prism`)와 일치해야 한다. 조직이 access token만 허용한다면 검증된 access token을 Authorization에 전달하는 gateway로 구성한다. `pass_access_token`의 `X-Forwarded-Access-Token`만 켜는 것으로는 Prism 인증이 되지 않는다.

브라우저 로그인·로그아웃, 세션 만료, 잘못된 audience/만료 JWT 거부, 서로 다른 workspace 격리를 확인한다. 외부에서 입력한 Authorization을 프록시가 적절히 제거/대체하는지도 검사한다. 대시보드 공유 URL 역시 이 topology에서는 프록시 로그인 정책의 적용을 받는다. 로그인 없는 외부 공유가 필요하면 공유 경로만 좁게 허용하는 별도 gateway 정책을 설계하며 `/api` 전체를 인증 예외로 만들지 않는다.

## 여러 워크스페이스 선택

인증 토큰에 기본 `workspace` 외에 문자열 배열 `workspaces`를 넣습니다. 예:

```json
{"sub":"alice","workspace":"sales","workspaces":["sales","research"]}
```

`PRISM_JWT_WORKSPACE_CLAIM`(기본 `workspace`)은 기본 공간, `PRISM_JWT_WORKSPACES_CLAIM`(기본 `workspaces`)은 추가 소속 목록입니다. Helm은 각각 `runtime.workspaceClaim`, `runtime.workspacesClaim`으로 설정합니다. 목록은 최대 100개이며 ID는 1~200자 문자열입니다. 목록이 없으면 기존 단일 공간 동작을 유지합니다. 기본 claim이 없으면 기존과 같이 subject 공간을 포함합니다.

홈에서 선택한 공간을 API의 `__workspace` 쿼리로 전달하며, 서버는 매 요청마다 검증된 토큰의 소속 목록에 포함되는지 확인합니다. 임의 `X-Workspace` 헤더는 사용하지 않습니다. 이 두 claim은 관리자가 통제해야 하며 사용자가 프로필에서 수정하게 해서는 안 됩니다. 소속 변경은 새 토큰이 발급된 뒤 반영되므로 IdP의 세션 갱신·토큰 만료 정책을 함께 구성하세요. 앱의 계정 사용 중지는 요청마다 별도로 검사합니다.

홈에서 접근 가능한 공간을 확인하고 두 탭에서 서로 다른 공간을 여세요. 데이터셋·작업·대시보드가 섞이지 않는지, 목록에 없는 공간 선택이 403인지, 공간별 관리자와 대시보드 공유 권한이 적용되는지 확인합니다. [홈 사용자 안내](../product/workspaces.md)

## 선택 기능용 기반 자원

기본 조회·차트·정형 전처리에는 RWX PVC나 Kubernetes Job 생성 권한이 필요하지 않다. 자유 Python 전처리를 켤 경우 [선택 기능](05-options.md)과 [이미지 빌드](07-images.md)를 완료하고 다음을 추가한다.

- 별도 executor 이미지와 namespace 안의 기존 RWX PVC. PVC는 UID/GID 10001이 쓸 수 있어야 하며 용량/쿼터를 운영자가 정한다. chart는 PVC를 생성하지 않는다.
- `pythonPreparation.enabled: true`일 때 batch worker만 ServiceAccount token을 자동 마운트한다. chart가 부여하는 namespace Role은 `batch/jobs`의 `create/get/delete`이며 Pod나 Secret 조회 권한을 주지 않는다.
- 동적 Job에는 비신뢰 코드를 실행하는 `python`과 신뢰된 결과 복사를 수행하는 `export` 두 컨테이너가 있다. 앱 Deployment에 상주하는 sidecar가 아니다. 입력은 read-only PVC subPath, 코드 출력은 메모리 emptyDir, exporter만 승인된 결과 경로를 PVC에 쓴다. Job에는 ServiceAccount token을 마운트하지 않는다.
- Job label `prism-python-preparation=true`에 ingress/egress deny-all NetworkPolicy를 생성한다. CNI가 NetworkPolicy를 실제 집행해야 하며, 필요 패키지는 이미지 빌드 시 포함한다. 파일시스템 CSI·RuntimeClass 지원도 별도 확인한다.

데이터 연결·AI·SMTP는 선택 연동이다. 사용할 기능에 맞춰 API/worker egress와 안정적으로 보관한 `PRISM_CONNECTOR_ENCRYPTION_KEY`, `PRISM_AI_ENCRYPTION_KEY`, `PRISM_SMTP_ENCRYPTION_KEY`를 준비한다. connector는 별도 키가 없으면 AI encryption key를 사용하므로 처음 선택한 키 구성을 재배포/복구 때 유지한다. 앱 이미지의 Chromium·글꼴은 보고서 캡처에 필요하다. 상세 기능 활성화는 [5장](05-options.md), 인수 및 자원 예산은 [6장](06-operations.md)을 따른다.
