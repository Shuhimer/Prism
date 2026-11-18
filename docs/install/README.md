# Prism 설치 가이드

최소 설치에서 다중 사용자 운영까지 단계별로 구성한다. **모든 외부 DB·AI·메일 서버를 설치할 필요는 없다.** 먼저 실행 모드를 선택하고 필요한 연동만 추가한다. 명령은 별도 표기가 없으면 저장소 루트에서 실행한다. 예시 도메인·이미지 태그·스토리지 클래스·Secret 값은 실제 환경에 맞게 바꾼다.

## 설치 경로

| 목적 | 읽을 문서 | 필요한 구성 |
| --- | --- | --- |
| 설치 전 요구사항 확인 | [0. 요구사항](00-requirements.md) | 버전·CPU/RAM·디스크·네트워크·권한 |
| 개인 PC에서 기능 확인·개발 | [1. 최소 설치](01-local.md) | Python 3.12 + Node.js 22 또는 Docker |
| 여러 사용자가 함께 사용 | [2. Kubernetes 서비스 설치](02-cluster.md) | Kubernetes, PostgreSQL, RabbitMQ, S3, 인증 프록시/IdP |
| 인프라를 직접 구성 | [3. 기반 서비스 설치](03-platform.md) | DB·큐·스토리지·Ingress·OIDC 구성 |
| 외부 데이터를 가져오기 | [4. 데이터 연결](04-connectors.md) | 선택한 원본의 읽기 권한·네트워크·자격증명 |
| AI·Python·메일·자동 확장 추가 | [5. 선택 기능](05-options.md) | 선택한 기능에 필요한 서비스만 추가 |
| 운영 인수·업그레이드·복구 | [6. 운영 절차](06-operations.md) | 백업, 모니터링, 보존 정책, 검증 |
| 이미지 빌드·레지스트리 배포 | [7. 이미지 빌드](07-images.md) | 앱·Python 이미지, BuildKit, pull 권한 |
| 전체 기능을 순서대로 활성화 | [8. 전체 기능 설치](08-full-service.md) | 기반 인프라 + UI 연결 설정 + 선택 실행기 |

## 설치 형태와 사용자 범위

| 형태 | 지원하는 사용 방식 | 인증·격리 | 적합한 경우 |
| --- | --- | --- | --- |
| 소스 실행 / 단일 Docker (`DATA_VIZ_MODE=local`) | 한 사람이 여러 워크스페이스 사용 | 로그인 없이 같은 로컬 관리자 계정 사용 | 개인 분석, 개발·시험 |
| Kubernetes 기본·전체 기능 (`DATA_VIZ_MODE=cluster`) | 여러 사람이 각자 로그인해 팀 공간 사용 | 외부 인증 서비스의 사용자 ID와 워크스페이스 소속을 검증 | 팀 데이터 분석, 사용자별 권한·대시보드 공유 |
| 개발 PC의 `make cluster-up` | 클러스터용 DB·큐·스토리지를 띄워 통합 시험 | 시험 도구가 테스트용 토큰을 사용하며 브라우저 로그인은 별도 구성 | 개발자 검증 |

사용자 구분은 **실행 모드와 인증 구성**으로 결정된다. 같은 앱 이미지에 AI·SQL·SMTP를 추가하거나 API 복제본을 늘려도 `local`의 사용자 ID는 하나다. 팀 서비스는 기본 cluster 구성부터 사용할 수 있으며, 이 저장소에서 제공하는 운영 설치 경로는 Kubernetes와 Helm이다. [요구사항](00-requirements.md#다중-사용자-설치-여부) · [사용자·워크스페이스 설정](02-cluster.md#사용자와-워크스페이스-설정)

설치 순서는 **용량/도메인 결정 → 기반 서비스 → Secret/인증 → 앱 → 선택 기능 → 인수 검사**다. 이미 관리형 서비스가 있으면 해당 기반 서비스 설치를 건너뛰고 연결 정보만 준비한다.

## 설치 스크립트 사용법

저장소 루트의 Bash 터미널에서 실행한다. Windows는 WSL2에서 실행할 수 있다. ZIP을 풀었을 때 실행 권한이 없다면 `bash scripts/install.sh`와 `bash scripts/run-local.sh`로 같은 옵션을 전달한다. 로컬에서는 설치 후 실행 명령으로 서버를 시작한다. 클러스터 설치는 Helm으로 앱 릴리스를 배포한다.

| 목적 | 설치 | 실행·확인 |
| --- | --- | --- |
| 개인 PC의 Python 환경 | `./scripts/install.sh --mode local` | `./scripts/run-local.sh` |
| 단일 Docker 이미지 | `./scripts/install.sh --mode docker` | `./scripts/run-local.sh --mode docker` |
| 팀 서비스 배포 | `./scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env` | 인증 프록시를 거쳐 서비스 주소로 접속 |

옵션은 `--help`에서 확인한다. `--dry-run`으로 로컬 설치·실행 계획을 미리 보거나, 클러스터 설정을 오프라인으로 렌더링할 수 있다. 클러스터 설정 파일에는 이미지·인증·스토리지의 실제 값을 입력한 뒤 검증한다.

**설정 우선순위**는 명령 옵션 → 셸에서 export한 환경변수 → `--env-file`로 지정한 파일 → 기본값이다. 모드를 생략하면 `local`을 사용한다. 설정 파일은 `KEY=VALUE`를 한 줄에 하나씩 작성한다. 빈 줄과 `#`로 시작하는 주석 줄은 건너뛴다. 값 전체를 감싼 한 쌍의 작은따옴표나 큰따옴표는 제거한다. 값 안의 `$`, `#`, `=`, 역슬래시는 문자 그대로 전달되므로 경로는 절대 경로로 쓰고 설명은 별도 줄에 둔다. 자격증명이 담긴 사본은 저장소 밖에 소유자만 읽을 수 있도록 보관한다.

저장소에서는 `.env`와 `*.env` 사본을 Git과 Docker 빌드에서 제외한다. 배포용 비밀번호와 키는 외부 Secret 저장소나 접근이 제한된 파일에서 공급한다. [로컬 설정 예제](examples/local-install.env.example) · [클러스터 설정 예제](examples/cluster-install.env.example) · [클러스터 설치 순서](02-cluster.md#변수로-클러스터-설치)

## 구성요소 지도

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

| 항목 | 최소 로컬 | 다중 사용자 | 추가 조건 |
| --- | --- | --- | --- |
| React 웹 / FastAPI | 필수 | 필수 | 런타임 이미지가 웹 빌드를 함께 제공 |
| 메타데이터 | SQLite | PostgreSQL | 원본 1억 행을 메타데이터 DB에 넣는 구조가 아님 |
| 데이터 파일 | 로컬 디스크 | S3 호환 객체 스토리지 | Parquet·분석 결과·자산 저장 |
| 작업 실행 | 로컬 실행기 | RabbitMQ + Celery + dispatcher | Redis는 기본 필수 구성요소가 아님 |
| 로그인 | 로컬 단일 사용자 | OIDC IdP + 인증 프록시 | JWT의 workspace claim으로 격리 |
| Python 자유 코드 | 선택 Docker executor | 선택 Kubernetes Job | 전용 이미지·RWX·네트워크 격리 |
| 보고서 | 선택 Chromium + SMTP | 동일 | 표준 앱 이미지에 Chromium 포함 |
| AI | 선택 외부 모델 API | 동일 | 자체 모델 호스팅 시에만 GPU 별도 필요 |
| Airflow / Spark | 불필요 | 불필요 | 전처리 DAG는 서비스의 실행기를 사용 |

## 용량 계획

아래는 **부하 시험을 시작하기 위한 예산 예시**이며 성능 보장이 아니다. 행 수뿐 아니라 컬럼 수·문자열 크기·Join 카디널리티·동시 작업 수를 측정해야 한다.

| 구간 | 시작 예시 |
| --- | --- |
| 로컬 기능 확인 | 4 CPU, RAM 8–16 GiB, SSD 여유 20 GiB 이상; 대용량 분석 제외 |
| 초기 운영 앱 노드 | 3 × 8 vCPU / RAM 32 GiB, 외부 관리형 DB·MQ·S3 사용 가정 |
| PostgreSQL | 4 vCPU / RAM 16 GiB / SSD 100–200 GiB부터 관측 |
| RabbitMQ | 운영 HA 구성 시 3 노드, 각 2 vCPU / RAM 4 GiB부터 관측 |
| S3 | 데이터·이전 버전·결과·백업을 합산; 초기 예산 1 TiB부터 산정 |
| 큰 배치 전용 노드 | 예: 32 vCPU / RAM 128 GiB; worker당 8–16 CPU / 32–64 GiB |
| worker scratch | 일반 기본 24 GiB; 큰 배치는 200–500 GiB 등 실측에 맞춰 증설 |

Pod를 늘리면 **동시 처리량**이 늘어난다. 단일 Polars 작업이 여러 Pod의 메모리를 합쳐 사용하는 것은 아니다. Parquet 조회는 필요한 객체 범위를 읽으며 프로세스별 RAM 캐시를 사용한다. 전체 파일을 요구하는 가져오기·변환과 spill은 여전히 로컬 디스크를 사용하므로 범위 캐시·staging 캐시·scratch·메모리·노드 디스크를 함께 조정한다. 기본 Helm 값은 1억 행 처리용 용량 설정이 아니다.

## 문서의 검증 범위

이 가이드는 저장소의 Helm 값·환경변수·실행 경로를 기준으로 작성했다. 예제의 구문과 Helm 렌더링을 검사하며, **운영 클러스터 설치나 각 외부 제공업체 계정의 접속을 완료했다는 뜻은 아니다.** 외부 서비스 설치는 각 조직의 Kubernetes/스토리지/TLS 환경에서 인수 검사해야 한다. 공급자별 보장 범위는 [커넥터 계약](../product/connector-guarantees.md), 대용량 검증 범위는 [규모 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/scale.md)을 참고한다.

## GitHub ZIP과 개발용 checkout

GitHub의 **Code → Download ZIP**은 설치용 소스입니다. 실행 소스·의존성 잠금 파일·Dockerfile·Kubernetes/Helm 구성·설치/운영 문서와 사용자 가이드에서 사용하는 이미지를 포함합니다. 테스트 코드, 벤치마크, 검증 기록과 안내서에서 참조하지 않는 캡처는 `.gitattributes`의 `export-ignore`로 제외합니다. 이 자료들은 Git 저장소에 보존하며 문서의 검증 링크는 GitHub에서 열립니다.

개발·테스트와 원시 검증 이력이 필요하면 ZIP 대신 `git clone`을 사용하세요. `.dockerignore`는 Docker 빌드에만 적용되며 GitHub ZIP에는 적용되지 않습니다. ZIP 크기는 운영 컨테이너 이미지 크기와도 다릅니다.
