# 설치 요구사항

[English](00-requirements.md) · 한국어

[설치 목차](README.ko.md) · [개인용 설치](01-local.ko.md) · [팀 서비스 설치](02-cluster.ko.md)

## 실행 방식별 준비물

| 항목 | 소스 개발 / 로컬 | 단일 Docker 실행 | Kubernetes 운영 |
| --- | --- | --- | --- |
| 설치 스크립트 실행 호스트 | Bash, GNU Make, 아래 Python·Node·npm | Bash, Docker CLI와 실행 중인 Docker 엔진 | Bash, Python 3, Helm 3, kubectl, 대상 클러스터 접속 권한 |
| 운영체제 | Linux 권장, Windows는 WSL2 | Linux 컨테이너 실행 가능한 Docker | Linux 노드, 대상 아키텍처와 이미지 일치 |
| Python | 설치 스크립트는 정확히 3.12 필요 | 호스트에 불필요 | 노드에 불필요, 이미지에 포함 |
| Node.js / npm | Node.js 26 LTS 권장(CI 검증 버전), 설치 스크립트는 22 이상 허용, `npm ci` | 빌드 단계에 포함 | 런타임에 불필요 |
| 소스 또는 이미지 | 저장소를 clone하거나 GitHub ZIP 압축 해제 | Dockerfile이 있는 소스 또는 ZIP | 빌드 머신에서 이미지를 준비하거나 배포 레지스트리 사용 |
| Docker / BuildKit | 자유 Python 코드 실행 시 필요 | 필수, Dockerfile frontend 1.7의 secret mount 지원 | CI/빌드 머신에 필요; 노드 런타임은 containerd 등 가능 |
| Kubernetes / kubectl / Helm | 불필요 | 불필요 | 지원 중인 Kubernetes, 서버와 호환되는 kubectl, Helm 3; CI는 Helm 3.17.3 사용 |
| 메타데이터 | SQLite 자동 생성 | 영속 볼륨에 SQLite | PostgreSQL과 스키마 생성/업그레이드 권한 |
| 작업 큐 | 프로세스 내부 실행기 | 동일 | RabbitMQ + dispatcher + 두 종류 Celery worker |
| 원본·결과 | 로컬 디스크 | 영속 볼륨 | S3 호환 버킷과 읽기/쓰기 권한 |
| 인증 | 단일 로컬 사용자 | 단일 로컬 사용자 | OIDC/JWT 발급자, 인증 프록시, workspace claim |
| 배포 도메인 | localhost | localhost | DNS, HTTPS 인증서, Ingress controller |

### 다중 사용자 설치 여부

| 설치 형태 | 다중 사용자 지원 | 사용자 식별·격리 | 계정 준비 |
| --- | --- | --- | --- |
| 소스·빌드된 웹 또는 단일 Docker의 `local` | 1인 전용 | 모든 요청이 같은 로컬 관리자(`local`)로 기록된다. 공간마다 SQLite와 파일이 분리된다. | 개인 PC의 루프백 주소로 접속. 로그인 계정 추가 기능 없음 |
| Helm 기본·전체 구성의 `cluster` | 여러 사용자 | 검증된 JWT의 `sub`로 사람을, 워크스페이스로 데이터 범위를 구분한다. 같은 공간의 데이터셋은 기본적으로 공유하고 대시보드에는 별도 권한을 적용한다. | 브라우저 로그인용 IdP·인증 프록시, 팀 소속 정보, 공간별 초기 관리자 ID. PostgreSQL·RabbitMQ·S3는 기본 구성부터 필요 |

두 사람이 같은 로컬 설치를 다른 브라우저에서 열면 같은 워크스페이스의 서버 저장 프로필, 데이터, 관리 기능을 공유한다. 접속 이력도 같은 사용자로 기록된다. 개인별 권한이나 감사 이력이 필요하면 처음부터 cluster로 설치한다. 외부 DB 연결, AI, SMTP, 자유 Python은 두 방식 모두 필요한 기능부터 추가할 수 있다.

Kubernetes chart는 `apps/v1`, `batch/v1`, `autoscaling/v2`, `policy/v1`, `networking.k8s.io/v1`을 사용한다. 오래된 EOL 클러스터를 설치 기준으로 삼지 않는다. HPA에는 metrics-server, KEDA 옵션에는 KEDA CRD/controller가 먼저 필요하다. Helm chart가 PostgreSQL·RabbitMQ·S3·IdP·Ingress controller·CSI를 자동 설치하지는 않는다.

저장소의 `deploy/local/`에는 실행용 Compose 구성이 없다. 단일 컨테이너는 [개인용 설치 문서](01-local.ko.md)의 Docker 실행 스크립트, 다중 사용자 설치는 [Kubernetes 문서](02-cluster.ko.md)를 사용한다. `make cluster-up`은 개발용 일회성 인프라 도구이며 운영 설치 명령이 아니다.

## 패키지와 시스템 라이브러리

의존성 버전은 `backend/requirements-runtime.lock`, 개발·테스트는 `backend/requirements-dev.lock`, 프런트엔드는 `frontend/package-lock.json`을 기준으로 설치한다. `pip install`로 주요 라이브러리만 개별 설치하면 커넥터·보고서·전처리 기능의 의존성이 빠질 수 있다.

| 기능 | 필요한 구성 | 표준 앱 이미지 포함 여부 |
| --- | --- | --- |
| 파일·통계·ML·GUI 전처리 | Polars, Arrow, DuckDB, pandas, scipy, scikit-learn 등 | 포함 |
| 추가 분석 알고리즘 | statsmodels, `arch`, Prophet/CmdStanPy, XGBoost CPU, LightGBM, CatBoost, UMAP | runtime 잠금 의존성으로 설치; GPU 경로는 사용하지 않음 |
| SQL/클라우드/SSH 커넥터 | 잠금 파일의 DB·클라우드 드라이버 | 포함; 접속 대상·권한은 별도 |
| SQL Server | unixODBC + FreeTDS ODBC (`tdsodbc`) | 포함; Microsoft 드라이버를 요구하는 URI는 별도 이미지 필요 |
| Oracle | python-oracledb thin 모드 | 포함; thick 모드 Instant Client는 포함하지 않음 |
| 커스텀 JDBC | JRE + JPype + 관리자 승인 JAR | JRE/JPype 포함, vendor JAR은 별도 등록/배포 |
| 예약 보고서 | Chromium + 한글/다국어 폰트 + SMTP 서버 | Chromium/Noto 폰트 포함, SMTP 별도 |
| 자유 Python | 별도 pandas/Polars 실행 이미지 | **별도 빌드 필요** |
| AI 에이전트 | OpenAI 호환 모델 endpoint | 서버를 포함하지 않음; 외부 endpoint 사용 시 앱 GPU 불필요 |

소스에서 실행할 때는 Linux 패키지 관리자에서 해당 시스템 라이브러리를 설치해야 한다. 정확한 이미지 패키지는 저장소 루트 [Dockerfile](../../Dockerfile)을 기준으로 한다. 추가 분석 라이브러리는 잠금 파일의 `statsmodels`, `arch==8.0.0`, `prophet==1.2.2`, `cmdstanpy==1.3.2`, `holidays==0.108`, `importlib-resources==7.1.0`, `stanio==0.5.1` 등을 포함합니다. NumPy는 `arch` 호환성에 맞춰 `2.3.5`로 고정됩니다. 이미지에는 Prophet 의존성의 `libgomp1`도 포함됩니다. CatBoost·UMAP의 numba/JIT 계열과 CmdStan 계열 의존성은 이미지·설치 용량과 초기 컴파일/적합 시간을 늘릴 수 있습니다. 분석은 CPU에서 실행하고 별도 GPU나 라이브 외부 예측 서비스를 요구하지 않습니다. 소스 ZIP은 Python 바이너리 라이브러리를 포함하지 않으므로 설치 절차에서 의존성을 내려받아야 합니다. 실행 이미지는 앱 코드·웹 빌드·locale을 포함하고 Git 저장소, 테스트, 운영 도구를 포함하지 않습니다. 운영 도구는 관리용 소스 checkout에서 실행한다.

## 리소스 요구량

아래는 설치·검증의 시작 예시다. 행 수만으로 메모리와 디스크를 결정하지 않는다.

| 목적 | 시작 예시 / 산정 기준 |
| --- | --- |
| 로컬 기능 확인 | 4 CPU, RAM 8–16 GiB, SSD 여유 20 GiB 이상 |
| 이미지 빌드 | 4 CPU, RAM 8 GiB 이상을 시작점으로 측정; 다운로드·다단계 레이어·빌드 캐시를 포함한 디스크 확보 |
| Helm 기본 앱 Pod | API 2 + 대화형 worker 2 + 배치 worker 2 + dispatcher 2; 기본 requests 합계 약 4.7 CPU / 9.25 GiB RAM |
| 외부 기반 서비스 | 위 Pod 예산에 PostgreSQL/RabbitMQ/S3/IdP/Ingress 자원은 포함되지 않음 |
| Python 실행 Job 1개 | 실행기 + 결과 전달기: 기본 requests 300m CPU / 288 MiB, limits 3 CPU / 2 GiB + 128 MiB |
| 데이터 저장 | 원천·파생·이전 버전·모델·보고서·백업 및 미완료 업로드를 합산 |
| 임시 저장 | 업로드 변환, DuckDB spill, 내보내기, Python 입력 복사본과 결과 전달 공간 |

[Helm 기본 자원 상세](reference/cluster-capacity.ko.md)에는 rolling update, HPA/KEDA 확장, 동적 Python Job의 추가 자원을 별도로 설명한다. 전용 RWX PVC는 Python을 활성화할 때만 필요하다. 다중 출력 전처리는 출력별 작업을 생성하므로 공통 입력의 처리·임시 공간이 중복될 수 있다.

현재 Parquet 조회는 S3 **범위 읽기**로 필요한 바이트를 읽는다. 객체 크기만큼 로컬 캐시를 반드시 확보하는 구조가 아니다. 다만 업로드 변환·일부 커넥터·내보내기·spill의 전체 파일 공간은 여전히 필요하다. 범위 캐시는 프로세스별 기본 64 MiB이며 디코딩/계산 메모리와 별도다. Pod 증설은 동시 작업 수를 늘리며 단일 작업을 여러 Pod로 분산하지 않는다.

1억 행 검증은 4컬럼의 압축이 잘 되는 합성 데이터에서 수행했다. 300컬럼 운영 데이터의 자원 보장으로 해석하지 않는다. [측정 조건과 결과](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/scale.md)를 참고한다.

## 네트워크·인증정보 준비

| 출발 → 목적지 | 일반적인 포트 | 준비할 내용 |
| --- | --- | --- |
| 브라우저 → Ingress/인증 프록시 | HTTPS 443 | DNS·인증서·로그인 redirect URI |
| 앱/프록시 → IdP/JWKS | HTTPS 443 | issuer, audience, JWKS, subject/workspace claim |
| API·worker·dispatcher·migration → PostgreSQL | 일반적으로 5432 | DB/스키마 권한, 운영 `sslmode=verify-full`, CA 신뢰 |
| API·worker·dispatcher → RabbitMQ | 운영 AMQPS 5671 | vhost·사용자·큐 권한, CA 검증 |
| 앱 구성요소 → S3 | 보통 HTTPS 443, 사설 서비스는 설정값 | 버킷, object/version 권한, Range/조건부 GET 지원 |
| 브라우저 → S3 | 서명 다운로드/직접 업로드 endpoint | 접근 가능한 public endpoint; 직접 업로드는 CORS |
| worker → 원천 DB/SSH/HTTP 저장소 | 대상별 설정 | 읽기 계정, URI, 방화벽·CA |
| 앱/worker → AI | 모델 endpoint의 포트 | HTTP/HTTPS URI, 선택적 토큰, 사설 호스트 허용 |
| 보고서 worker → SMTP | 보통 587/465 | TLS 방식, 발신자, 계정, 수신 정책 |
| batch worker → Kubernetes API | 클러스터 endpoint | Python Job create/get/delete RBAC |

비밀번호·토큰·암호화 키는 runtime Secret에, 연결 URI·모델·SMTP의 사용자 설정은 관리자 UI에 등록한다. 키 이름과 역할은 [전체 기능 활성화](08-full-service.ko.md)에서 확인한다. 연결 유형을 UI에서 선택해도 원천 서버나 vendor JDBC JAR이 자동 설치되는 것은 아니다.

## 설치 전에 확보할 값

- 대상 도메인, namespace, 이미지 레지스트리/태그와 pull 권한.
- PostgreSQL URL, RabbitMQ URL, S3 bucket/endpoint/region 및 자격증명 또는 workload identity.
- IdP issuer/audience/JWKS, 사용자 subject와 허용 workspace 목록, 최초 관리자 subject.
- 고정 모델 서명 키, AI·커넥터·SMTP 암호화 키와 별도 복구 보관 위치.
- 자유 Python 사용 시 전용 RWX StorageClass/PVC, 실행 이미지, NetworkPolicy를 집행하는 CNI.

최소 로컬 실행에는 외부 인프라와 이 키들을 모두 준비할 필요가 없다. 필요한 단계부터 [최소 실행](01-local.ko.md) 또는 [전체 기능 활성화](08-full-service.ko.md)로 진행한다.
