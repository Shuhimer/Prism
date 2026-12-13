# 팀 서비스 설치하기

[English](02-cluster.md) · 한국어

[설치 목차](README.ko.md) · [설치 요구사항](00-requirements.ko.md)

여러 사용자가 조직 계정으로 로그인할 서비스를 Kubernetes에 배포합니다. 아래 절차는 설치 스크립트를 사용합니다. Helm이나 GitOps로 배포할 운영자는 [수동 배포](reference/helm-manual.ko.md)를 사용하세요.

## 준비물

| 구성 | 설치 전에 확인할 항목 |
| --- | --- |
| Kubernetes | Linux 노드, kubectl, Helm 3, Python 3, 레지스트리 이미지와 pull 권한, scratch 공간 |
| 저장·작업 처리 | PostgreSQL 데이터베이스와 migration 권한, RabbitMQ vhost와 계정, 비공개 S3 버킷과 객체 권한 |
| 조직 로그인 | DNS·TLS, IdP, 인증 프록시, 공간별 초기 관리자 계정 ID |

표의 기반 서비스는 관리형 서비스를 연결하거나 먼저 직접 설치합니다. 아래 예제는 네임스페이스 `prism`, 릴리스 이름 `analytics`를 사용합니다. [기반 서비스 준비](03-platform.ko.md) · [이미지 빌드](07-images.ko.md)

## 사용자와 워크스페이스 설정

1. **조직 인증 서비스(IdP)**에서 사람마다 고유한 사용자 ID(`sub`)를 발급한다. 함께 일할 사용자에게는 같은 팀 ID를 기본 `workspace` 또는 추가 소속 목록 `workspaces`에 넣는다. 기본 공간 값이 생략되면 Prism은 각 사용자의 `sub`를 기본 공간으로 사용한다. 소속은 IdP 관리자가 지정한다.
2. 브라우저용 **인증 프록시**가 로그인 세션을 처리하고 사용자별 서명 JWT를 API에 `Authorization: Bearer` 헤더로 전달하도록 설정한다. Helm의 issuer·audience·JWKS는 실제 전달되는 토큰에 맞춘다. API 클라이언트는 유효한 Bearer 토큰을 직접 보낼 수 있다. [인증 프록시 설치 예](03-platform.ko.md#인증과-외부-진입점)
3. Helm 예제의 `runtime.workspaceAdmins`에서 팀 ID 아래에 초기 관리자의 실제 `sub`를 지정한다. 첫 접속자가 자동으로 관리자가 되지는 않는다. 소속이 확인된 일반 사용자는 해당 공간에 처음 접근할 때 구성원으로 등록된다. 관리자는 **설정 → 계정 관리**에서 역할과 이용 상태를 바꾸거나 계정 ID를 미리 등록할 수 있다. 로그인 계정 발급과 공간 소속 변경은 IdP에서 처리한다. [설정 예제](examples/cluster-values.yaml) · [역할별 작업 범위](../product/accounts.ko.md#역할별-작업-범위)

## 변수로 클러스터 설치

**1. 설정 파일 준비**

[클러스터 환경변수 예제](examples/cluster-install.env.example)를 저장소 밖의 전용 파일에 복사한다. 아래 명령의 경로는 운영자가 쓸 수 있는 실제 디렉터리로 바꾼다.

```bash
install -m 600 docs/install/examples/cluster-install.env.example /secure/prism/cluster.env
```

**2. 설치 변수 입력**

환경 파일을 편집한다. `PRISM_KUBE_CONTEXT`, `PRISM_NAMESPACE`, `PRISM_RELEASE`로 대상과 릴리스를 정하고 이미지·공개 주소·JWT·S3·공간별 관리자 ID를 실제 값으로 교체한다. `PRISM_HELM_VALUES`에는 기본 values 파일, `PRISM_HELM_OVERLAY`에는 추가로 적용할 values 파일을 지정한다. 추가 파일은 선택 사항이다. 차트 기본값 → 기본 파일 → 추가 파일 → 개별 환경변수 순서로 적용되며 뒤의 값이 우선한다. 예제 기본 파일은 HPA와 보존 정리 작업을 끈다. [전체 기능용 두 파일 설정](08-full-service.ko.md#3-values-작성과-설치)

**3. 런타임 Secret 준비**

Secret의 공급 방법을 정한다.

| `PRISM_SECRET_MODE` | 필요한 준비 | 재실행 |
| --- | --- | --- |
| `existing` (기본) | 대상 namespace에 운영자가 관리하는 Secret을 준비한다. 스크립트에는 Secret 이름만 지정한다. `PRISM_RUNTIME_SECRET`을 생략하면 values의 `runtime.existingSecret`을 사용한다. | 같은 Secret을 참조해 앱을 설치·업그레이드한다. |
| `create` | 비공개 파일 또는 프로세스 환경에 `PRISM_DATABASE_URL`, `PRISM_BROKER_URL`, `PRISM_MODEL_SIGNING_KEY`를 지정한다. 선택 연동의 암호화 키도 함께 추가할 수 있다. 설치 계정에는 Secret과 필요한 경우 namespace 생성 권한이 필요하다. | Secret이 이미 있으면 전달한 키가 일치할 때 재사용한다. 값이 다르면 중단하므로 자격증명 교체는 운영 절차로 진행한다. |

예제에서 `PRISM_DATABASE_URL`은 **Prism 메타데이터용 PostgreSQL** 주소다. 분석 대상 DB의 URI는 설치 후 **설정 → 데이터 연결**에서 등록한다. S3는 workload identity를 사용하거나 앱 전용 `PRISM_S3_ACCESS_KEY_ID`·`PRISM_S3_SECRET_ACCESS_KEY`를 지정한다. 임시 S3 자격증명에는 `PRISM_S3_SESSION_TOKEN`도 지정한다. Secret의 키 이름과 TLS 요구사항은 [런타임 Secret](reference/helm-manual.ko.md#런타임-secret)에서 확인한다.

**4. 설정 확인과 배포**

먼저 Helm과 Python 3로 차트를 오프라인 검사한다. dry-run은 렌더링된 매니페스트를 출력하거나 클러스터 접근과 런타임 Secret을 확인하지 않는다. 매니페스트를 살펴보려면 [수동 Helm 절차](reference/helm-manual.ko.md)를 이용한다. 두 번째 명령은 선택한 Kubernetes context에 실제로 설치·업그레이드한다.

```bash
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
```

설치 후 앱의 readiness를 확인하고 두 계정으로 로그인해 DB·스토리지 접근과 사용자 권한을 점검한다. 업그레이드할 때도 같은 namespace·릴리스 이름과 운영용 values·환경 파일을 지정해 기존 선택 기능과 리소스 설정을 적용한다. 추가 values가 두 개 이상 필요하거나 GitOps로 관리하는 환경에서는 [수동 Helm 절차](reference/helm-manual.ko.md)를 사용할 수 있다. [두 계정으로 설치 확인](#두-계정으로-설치-확인)

## 두 계정으로 설치 확인

실제 서비스 주소를 서로 독립된 브라우저 프로필에서 연다. 같은 팀 소속 관리자 A와 구성원 B를 사용한다. A에게만 추가 공간을 부여하면 공간 경계도 확인할 수 있다.

| 확인 위치 | 기대 결과 |
| --- | --- |
| 각 계정의 **설정 → 내 프로필** | 로그인 방식은 모두 **외부 인증 서비스**, 계정 ID는 서로 다르며 현재 역할은 각각 **관리자**, **구성원**이다. |
| B의 홈과 설정 | 공통 팀 공간은 홈에 보이고 A 전용 공간은 보이지 않는다. B가 테마를 저장해도 A의 프로필 설정은 그대로다. **계정 관리**는 A에게만 보인다. |
| 팀 공간의 테스트 대시보드 | A가 소유한 보드에 B의 조회 권한을 부여하면 B가 보드를 열고 차트를 조회할 수 있다. B의 화면에서는 보드 편집이 제한된다. |

두 계정 모두 **로컬 단일 사용자**로 표시되면 서비스가 가리키는 API의 실행 모드를 확인한다. **외부 인증 서비스**이지만 ID가 같으면 프록시가 사용자마다 다른 토큰을 전달하는지 확인한다. ID가 다르고 팀 공간만 보이지 않으면 IdP가 발급한 팀 소속을 확인한다.

마지막으로 대상 환경에서 데이터 업로드·차트 저장·작업 처리와 복구를 확인합니다. [운영 인수 검사](06-operations.ko.md#인수-검사)
