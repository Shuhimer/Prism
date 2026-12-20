# 이미지 빌드와 배포 레지스트리

[English](07-images.md) · 한국어

[설치 목차](README.ko.md) · [요구사항](00-requirements.ko.md)

명령은 저장소 루트에서 실행한다. Docker Engine과 BuildKit/buildx, 레지스트리 push 권한이 필요하다. 앱은 Node.js 22로 웹을 빌드하고 Python 3.12 런타임에 합친다. 호스트에서 Node/Python을 따로 설치하지 않아도 이미지 빌드는 가능하다.

## 빌드할 이미지

| 이미지 | Dockerfile/컨텍스트 | 사용처 |
| --- | --- | --- |
| Prism 앱 | 루트 `Dockerfile`, 컨텍스트 `.` | 웹·API·interactive/batch worker·dispatcher·마이그레이션·유지보수 |
| 예약 백업·복원 연습 | `deploy/backup/Dockerfile`, 컨텍스트 `.` | PostgreSQL 17 클라이언트와 [복구 절차](../operations/backup-restore.ko.md) |
| Python executor | `deploy/python-preparation/Dockerfile`, 컨텍스트 해당 디렉터리 | 자유 pandas/Polars 코드 실행과 결과 exporter |

앱 이미지에는 Chromium, Noto 글꼴, Java, unixODBC/FreeTDS와 잠긴 Python 런타임 의존성이 포함된다. 공급자별 JDBC JAR, Oracle thick-client 라이브러리, 외부 DB·AI·SMTP 서버까지 포함하는 것은 아니다. executor에는 별도로 고정한 pandas/Polars/PyArrow와 runner가 들어간다. 추가 Python 패키지는 executor 이미지를 확장해 설치하고 검증한다.

Trino 사용 환경은 이미지 교체 전에 [선택 드라이버 설치 및 감사](04-connectors.ko.md)를 확인합니다. 예약 백업 이미지는 복구 기능을 사용할 때만 빌드하고 게시합니다.

## 로컬 빌드

```bash
docker build -t prism:local .
docker build -f deploy/backup/Dockerfile -t prism-backup:local .
docker build -t prism-python-preparation:local deploy/python-preparation
```

앱 실행과 `/api/health` 확인, UID 10001의 볼륨 권한은 [Docker 실행과 볼륨 권한](reference/local-manual.ko.md#하나의-docker-컨테이너로-실행)을 따른다. executor는 독립 웹 서버가 아니므로 포트를 열지 않는다. [Python 설정](reference/python-executor.ko.md)의 실제 전처리 DAG로 확인한다.

## 릴리스 이미지 빌드·push

배포할 소스 변경을 확정한 뒤 재사용하지 않는 릴리스 태그를 정한다. Git SHA를 쓰는 경우 작업 트리의 미커밋 변경까지 같은 SHA의 이미지로 배포하지 않는다. 아래 값은 실제 레지스트리와 릴리스로 교체한다. 기본 chart의 GHCR 태그가 공개 배포되어 있다고 가정하지 않는다.

```bash
export PRISM_REGISTRY=registry.example.com/analytics
export PRISM_RELEASE_TAG=REPLACE_WITH_RELEASE_TAG
# 레지스트리 정책에 따라 credential helper 또는 password-stdin으로 로그인한다.
docker login registry.example.com

docker buildx build --platform linux/amd64 \
  --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
  -t "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG" --push .
docker buildx build --platform linux/amd64 \
  -t "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG" --push deploy/python-preparation

docker buildx imagetools inspect "$PRISM_REGISTRY/prism:$PRISM_RELEASE_TAG"
docker buildx imagetools inspect "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG"
```

`linux/amd64` 기준이다. ARM64/혼합 노드는 DB 드라이버·Python wheel·Chromium·JDBC 네이티브 의존성을 해당 아키텍처에서 검증하고 멀티아키텍처 이미지를 배포한다. 태그와 digest를 릴리스 기록에 남기고 레지스트리의 태그 덮어쓰기 방지를 사용한다. 앱·마이그레이션·워커를 고정하려면 `image.digest`에 레지스트리 매니페스트 다이제스트(`sha256:` 뒤에 소문자 16진수 64자리)를 지정한다. 비워 두면 `image.tag`를 사용한다. 로컬 Docker 이미지 ID와 구분한다. Python의 `image`는 전체 참조 문자열이어서 digest 참조도 가능하다.

## 사내 CA·프록시·오프라인 빌드

Dockerfile은 npm/pip 다운로드에 사용할 CA를 BuildKit secret으로 받을 수 있다.

```bash
docker build --secret id=build_ca,src=/absolute/path/company-ca-bundle.pem \
  -t prism:local .
docker build --secret id=build_ca,src=/absolute/path/company-ca-bundle.pem \
  -t prism-python-preparation:local deploy/python-preparation
```

이 secret은 npm/pip의 빌드 중 신뢰 설정이다. apt/base-image pull, 실행 중 DB·S3·AI·SMTP 연결의 CA까지 설치하지 않는다. 프록시 환경에서는 Docker daemon/빌더, apt 미러, 런타임 CA를 각각 구성한다. 인증서 검증을 끄지 않는다. 토큰·DB 비밀번호를 Dockerfile, build arg 또는 이미지 레이어에 넣지 않는다.

완전 폐쇄망은 base image와 npm/Python/apt 저장소를 내부로 미러링하거나 승인된 외부 빌드에서 완성 이미지를 반입한다. 의존성 lock 파일과 Helm chart, 외부 플랫폼 이미지, JDBC JAR도 함께 준비한다. 런타임에 인터넷 패키지 설치를 요구하지 않도록 한다.

## Kubernetes pull 권한과 values

private registry는 앱과 Python Job이 사용하는 namespace에 pull Secret을 먼저 만든다. 아래는 이미 안전하게 보관한 Docker 인증 파일을 사용하는 예다. 해당 파일에는 자격증명이 있으므로 Git에 넣지 않는다.

```bash
kubectl create namespace prism --dry-run=client -o yaml | kubectl apply -f -
kubectl -n prism create secret generic registry-pull \
  --type=kubernetes.io/dockerconfigjson \
  --from-file=.dockerconfigjson=/secure/path/docker-config.json \
  --dry-run=client -o yaml | kubectl apply -f -
```

```yaml
image:
  repository: registry.example.com/analytics/prism
  tag: REPLACE_WITH_RELEASE_TAG
imagePullSecrets:
  - name: registry-pull
pythonPreparation:
  image: registry.example.com/analytics/prism-python:REPLACE_WITH_RELEASE_TAG
```

Python 기능 활성화에는 이미지 외에 RWX PVC/CNI/RBAC가 필요하다. [전체 기능 설치](08-full-service.ko.md)를 따른다. 앱 API/worker와 executor는 같은 릴리스에서 함께 갱신한다. 이전 executor는 현재 결과 전달 규약(`--hold/--ready/--read/--export`)과 호환되지 않는다.

## 배포 전 확인

- 잠긴 의존성 설치와 웹 빌드 성공, 이미지 취약점/라이선스 정책 검사.
- 이미지 사용자 10001, 쓰기 가능한 scratch, `/api/health`와 `/api/ready` 확인.
- 실제 대상 아키텍처에서 업로드·차트·분석·보고서 캡처, 선택 기능의 작은 Python DAG 확인.
- 레지스트리에서 대상 노드가 pull 가능한지 확인하고 [Kubernetes 설치](02-cluster.ko.md) 및 [업그레이드](reference/upgrade-recovery.ko.md#업그레이드)를 수행.

이미지 빌드 성공은 외부 인프라 연결과 다중 사용자 부하 검증을 대신하지 않는다.

## 빌드 중 디스크 부족

`docker info --format '{{.Driver}}'`로 드라이버를 확인하세요. `vfs`를 쓰면 컨테이너마다 전체 레이어를 복사하므로 이미지 크기보다 많은 디스크 공간이 필요합니다. Docker 데이터 디렉터리의 여유 공간을 확보한 뒤 다시 빌드하세요. [설치 자원 산정](reference/cluster-capacity.ko.md#용량-계획)

앱은 UI 빌드와 node_modules 정리를 같은 레이어에서 수행합니다. 앱과 예약 복구 이미지는 vfs의 전체 레이어 복사를 줄이기 위해 런타임 설치 전에 소스를 복사합니다. 소스가 변경되면 의존성 설치가 다시 실행될 수 있습니다. BuildKit 캐시는 신뢰할 수 있는 빌드 사이에서만 공유하고 여러 컨테이너 실행 전에 디스크 여유 공간을 다시 확인합니다.
