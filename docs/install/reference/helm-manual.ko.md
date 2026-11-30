# Helm으로 직접 배포하기

[English](helm-manual.md) · 한국어

[설치 목차](../README.ko.md) · [팀 서비스 설치](../02-cluster.ko.md)

GitOps로 배포하거나 여러 values 파일을 관리할 때 사용할 절차입니다. 예제의 릴리스 이름은 `analytics`, 네임스페이스는 `prism`입니다.

## 이미지 준비

[이미지 빌드·배포](../07-images.ko.md)에서 앱 이미지를 빌드하고 레지스트리에 push한다. 해당 장에 BuildKit, 잠금 의존성, CA/프록시, CPU 아키텍처, 별도 Python executor 이미지와 업데이트 절차가 있다. 운영에서는 재현 가능한 commit 태그 또는 digest를 사용하며 예시 이미지 태그가 레지스트리에 있다고 가정하지 않는다.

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

`PRISM_MODEL_SIGNING_KEY`는 모든 Pod에서 동일하고 재배포 후에도 유지되어야 한다. `python -c 'import secrets; print(secrets.token_hex(32))'` 등으로 한 번 생성해 Secret 저장소에 보관한다. 데이터 연결의 `PRISM_CONNECTOR_ENCRYPTION_KEY`는 [데이터 연결](../04-connectors.ko.md), AI/SMTP 암호화 키는 [선택 기능 설정](../05-options.ko.md)에서 별도로 추가한다. 예시의 `REPLACE_*` 문자열은 유효한 키나 자격증명이 아니다. IAM workload identity를 쓰면 정적 AWS 키 두 줄은 제거한다.

```bash
kubectl -n prism create secret generic prism-runtime \
  --from-env-file=/secure/path/prism-runtime.env
```

위 `/secure/path`는 접근 제한된 실제 디렉터리로 바꾼다. `.env` 파일을 만들기만 해서는 Pod에 로드되지 않으며 `--from-env-file`로 Secret을 생성해야 한다. 설치 전에 Secret과 버킷, RabbitMQ vhost/권한이 존재해야 한다. migration hook은 앱 ConfigMap 생성 전 실행되므로 DB URL을 Secret에 넣어야 한다. 기존 Secret 변경은 관리 도구로 적용하고 앱 Deployment를 rolling restart한다. Secret 환경변수는 실행 중인 프로세스에 자동 반영되지 않는다.

## values 작성과 설치

[cluster-values.yaml](../examples/cluster-values.yaml)을 복사해 placeholder를 수정한다. S3의 AWS 기본 endpoint를 쓰면 `s3Endpoint: ''`, `s3AddressingStyle: auto`를 사용한다. self-hosted S3는 TLS endpoint와 제공자의 addressing 방식을 맞춘다.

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

`/api/health`는 프로세스 생존, `/api/ready`는 서비스 준비 상태 확인용이다. hook은 성공 시 삭제되므로 성공한 migration Job이 목록에 없을 수 있다. 실패하면 `kubectl -n prism logs job/analytics-prism-migrate`와 `helm -n prism status analytics`로 확인한다. 보호된 데이터 API는 인증 없이 접근할 수 없어야 한다. 브라우저 서비스 공개는 [OIDC 프록시 구성](../03-platform.ko.md#인증과-외부-진입점)을 완료한 뒤 수행한다. API Service만 직접 공개해서 브라우저 로그인이 해결되는 구조는 아니다.
