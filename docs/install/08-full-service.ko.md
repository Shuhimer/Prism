# 전체 기능을 사용하는 팀 서비스 설치

[English](08-full-service.md) · 한국어

[설치 목차](README.ko.md) · [팀 서비스 설치](02-cluster.ko.md)

Kubernetes에서 데이터 연결, AI 모델, 자유 Python 전처리, 예약 메일까지 함께 사용할 때 따르는 절차입니다. 이미 기본 팀 서비스를 운영 중이면 기존 릴리스의 설정을 준비한 뒤 필요한 연동만 추가하세요.

## 1. 기반 서비스와 인증 준비

| 항목 | 설치 전에 준비할 것 |
| --- | --- |
| 팀 서비스 | PostgreSQL, RabbitMQ, S3 호환 비공개 버킷, 조직 로그인, 외부 HTTPS 주소. 브라우저에서 서명된 객체 주소에 접근할 수 있어야 합니다. [기반 서비스](03-platform.ko.md) |
| 데이터 원본 | 사용할 DB·스토리지·API의 접속 권한과 필요한 드라이버. [데이터 연결](04-connectors.ko.md) |
| AI | 모델 API 주소와 사용할 호스트 허용 목록. [AI 모델 서버 연결](reference/ai-provider.ko.md) |
| Python | 별도 실행기 이미지, UID/GID 10001로 기록 가능한 전용 RWX PVC, NetworkPolicy 지원 CNI. [Python 실행기와 CNI 검증](reference/python-executor.ko.md) |
| 메일 | SMTP 계정과 발신 주소, 앱 이미지의 Chromium·글꼴. [예약 메일 설정](reference/smtp.ko.md) |

## 2. 이미지와 비밀 값 준비

앱 이미지와 Python 실행기 이미지를 빌드해 레지스트리에 올립니다. 비공개 레지스트리면 이미지 pull Secret을 준비합니다. [이미지 빌드와 배포](07-images.ko.md)

앱 설치 전에 런타임 Secret을 마련하세요. 마이그레이션도 이 Secret을 사용합니다. [런타임 Secret 구성](reference/helm-manual.ko.md#런타임-secret)

| Secret에 넣을 값 | 용도 |
| --- | --- |
| `PRISM_DATABASE_URL`, `PRISM_BROKER_URL`, `PRISM_MODEL_SIGNING_KEY` | 메타데이터 DB·큐 접속, 학습 모델 서명 |
| S3 자격증명 또는 workload identity | 앱과 워커가 데이터와 결과 객체에 접근 |
| `PRISM_CONNECTOR_ENCRYPTION_KEY`, `PRISM_AI_ENCRYPTION_KEY`, `PRISM_SMTP_ENCRYPTION_KEY` | 각 기능의 저장 자격증명을 암호화. Fernet 키를 생성해 백업하고 재설치 때 같은 키를 공급 |
| `PRISM_AI_ADMIN_SUBJECTS` | 공용 AI 모델 관리자의 계정 ID를 JSON 배열로 지정 |

초기 워크스페이스 관리자는 Helm 설정의 `runtime.workspaceAdmins`에 지정합니다. 분석할 DB·API URI와 토큰은 설치 후 관리자 화면에서 등록합니다.

## 3. values 작성과 설치

[팀 서비스 설치](02-cluster.ko.md#변수로-클러스터-설치)에서 준비한 `cluster.env`와 같은 디렉터리에 두 설정 파일을 복사합니다. 예시 경로 `/secure/prism`은 접근을 제한한 운영 설정 디렉터리로 바꾸세요.

```bash
install -m 600 docs/install/examples/cluster-values.yaml /secure/prism/cluster-values.yaml
install -m 600 docs/install/examples/full-values.yaml /secure/prism/full-values.yaml
```

기본 파일에서 앱 이미지·도메인·인증·S3 설정을 확인합니다. 추가 파일의 `pythonPreparation.image`, `pythonPreparation.existingClaim`, `runtime.aiAllowedHosts`를 각각 실행기 이미지, RWX PVC 이름, 사용할 AI 호스트로 바꾸세요. `cluster.env`에 다음 두 경로를 넣습니다. 같은 설정은 개별 환경변수, 추가 파일, 기본 파일 순으로 우선합니다.

```dotenv
PRISM_HELM_VALUES=/secure/prism/cluster-values.yaml
PRISM_HELM_OVERLAY=/secure/prism/full-values.yaml
```

```bash
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
bash scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
kubectl -n prism get pods,jobs,pvc
```

첫 명령은 구성을 검사하고 두 번째 명령은 대상 클러스터에 적용합니다. Helm을 직접 사용하는 경우 명령에 두 values 파일을 기본 파일, 추가 파일 순으로 전달하세요. [수동 Helm 배포](reference/helm-manual.ko.md#values-작성과-설치)

## 4. 연동별 동작 확인

| 누가 | 확인할 작업 |
| --- | --- |
| 팀 관리자·구성원 | 서로 다른 브라우저 프로필로 로그인해 계정, 공간, 대시보드 권한을 확인합니다. [두 계정으로 설치 확인](02-cluster.ko.md#두-계정으로-설치-확인) |
| 데이터 연결 관리자·사용자 | 관리자가 원본을 등록한 뒤 사용자가 연결 선택 → SQL 시험 → 데이터셋 등록을 완료합니다. 파일형 DB는 업로드와 파일 교체 후 갱신을 확인합니다. |
| AI 모델 사용자 | 모델 목록에서 선택하거나 ID를 입력해 등록한 뒤 채팅으로 차트를 만들어 봅니다. 개인 모델과 공용 모델의 관리 권한도 확인합니다. |
| Python 사용자 | 전처리 워크플로에서 Python 노드를 실행해 결과 데이터셋과 작업 상태를 확인합니다. 실행기 격리도 점검합니다. |
| 메일 관리자·보고서 사용자 | 관리자 SMTP 테스트 후 사용자가 대시보드 발송을 예약합니다. 시험 수신함의 PNG, 발송 시각, 실행 이력을 확인합니다. |

마지막으로 실제 사용자 계정으로 파일 업로드 → 다중 소스 전처리 → 분석·차트 → 대시보드 필터·공유를 진행하세요. 온라인 데이터는 예약 갱신 뒤 차트가 새 값을 표시하는지 확인합니다. [운영 인수와 문제 해결](06-operations.ko.md)

S3 직접 업로드와 자동 확장은 필요한 경우에 켭니다. 보존 정리 작업을 활성화하기 전에 보존 정책·백업과 삭제 대상을 확인하세요. [선택 기능](05-options.ko.md) · [보존과 복구](reference/upgrade-recovery.ko.md) · [부하 산정](reference/cluster-capacity.ko.md)
