# 8. 전체 기능을 사용할 수 있는 설치

[설치 목차](README.md) · [요구사항](00-requirements.md)

이 절차는 다중 사용자 Kubernetes 서비스에 데이터 연결, AI, 자유 Python, 예약 보고서를 추가한다. 모든 종류의 DB 서버를 설치할 필요는 없다. 사용할 원본과 모델/SMTP endpoint만 준비한다. 관리형 인프라가 있으면 자체 설치 단계를 건너뛴다.

## 1. 기반 서비스와 인증 준비

[기반 서비스](03-platform.md)에 따라 PostgreSQL, RabbitMQ, private S3 버킷, HTTPS 진입점, OIDC IdP/인증 프록시를 준비한다. workspace claim과 최초 관리자 subject를 결정한다. 사용자 브라우저도 서명된 S3 다운로드 주소에 접근할 수 있어야 한다.

자유 Python까지 사용하려면 NetworkPolicy를 집행하는 CNI와 UID/GID 10001이 쓸 수 있는 전용 RWX PVC를 준비한다. [Python 설정](05-options.md)의 PVC 예를 적용하되 StorageClass는 실제 설치된 CSI로 교체한다. 민감한 사용자 코드에는 검증한 sandbox RuntimeClass를 사용한다.

## 2. 이미지와 비밀 값 준비

[이미지 빌드](07-images.md)대로 앱과 Python executor를 빌드·push하고 필요한 pull Secret을 생성한다. [Kubernetes 설치](02-cluster.md)의 `prism-runtime` Secret을 앱 설치 전에 생성한다. pre-install 마이그레이션도 이 Secret을 사용한다.

| Secret 키 | 용도 |
| --- | --- |
| `PRISM_DATABASE_URL`, `PRISM_BROKER_URL` | PostgreSQL TLS 연결, RabbitMQ 연결 |
| `PRISM_MODEL_SIGNING_KEY` | 저장한 학습 모델의 서명; 재시작 때 바꾸지 않는 충분히 긴 키 |
| S3 자격증명 또는 검증한 workload identity | 원본·결과 객체 접근 |
| `PRISM_CONNECTOR_ENCRYPTION_KEY` | UI에서 저장하는 데이터 연결 비밀 암호화 |
| `PRISM_AI_ENCRYPTION_KEY` | 개인/공용 모델 API 토큰 암호화 |
| `PRISM_SMTP_ENCRYPTION_KEY` | SMTP 비밀번호 암호화 |
| `PRISM_AI_ADMIN_SUBJECTS` | 공용 AI 모델 관리자 subject의 JSON 배열 |

암호화 키는 각각 Fernet 형식으로 생성하고 별도로 백업한다. 생성법은 [선택 기능](05-options.md)에 있다. 공통 workspace 관리자는 `runtime.workspaceAdmins`에 등록한다. 클라우드 ambient identity로 원본을 연결하려면 [커넥터 identity 정책](04-connectors.md)도 설정한다. UI에서 입력하는 데이터 원본 URI/토큰과 서버 자체의 DB·큐·S3 부트스트랩 설정을 구분한다.

## 3. values 작성과 설치

접근을 제한한 설정 디렉터리에 [기본 values](examples/cluster-values.yaml)와 [전체 기능용 추가 values](examples/full-values.yaml)를 각각 복사한다. 아래 예의 `/secure/prism`은 운영자가 준비한 디렉터리로 바꾼다.

```bash
install -m 600 docs/install/examples/cluster-values.yaml /secure/prism/cluster-values.yaml
install -m 600 docs/install/examples/full-values.yaml /secure/prism/full-values.yaml
```

기본 파일에서 도메인·앱 이미지·워크스페이스·S3 설정을 확인한다. 추가 파일에서 `pythonPreparation.image`를 배포한 실행기 이미지로, `pythonPreparation.existingClaim`을 준비한 RWX PVC 이름으로, `runtime.aiAllowedHosts`를 실제 허용할 호스트로 변경한다. DB·큐·서명 키는 런타임 Secret에 공급한다.

**설치 스크립트**를 사용할 때는 앞서 준비한 `cluster.env`에 아래 두 경로를 지정한다. 두 파일에서 같은 항목을 지정하면 추가 파일 값이 적용되고, 개별 환경변수를 지정한 항목은 그 값이 최종 적용된다.

```dotenv
PRISM_HELM_VALUES=/secure/prism/cluster-values.yaml
PRISM_HELM_OVERLAY=/secure/prism/full-values.yaml
```

```bash
./scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env --dry-run
./scripts/install.sh --mode cluster --env-file /secure/prism/cluster.env
```

DB·인증·Secret 입력과 실행 전 점검 방법은 [스크립트로 배포하기](02-cluster.md#변수로-클러스터-설치)를 따른다. Helm을 직접 관리하면 아래 명령으로 같은 순서의 두 파일을 적용한다.

```bash
helm lint deploy/helm/prism \
  -f /secure/prism/cluster-values.yaml -f /secure/prism/full-values.yaml
helm template analytics deploy/helm/prism -n prism \
  -f /secure/prism/cluster-values.yaml -f /secure/prism/full-values.yaml \
  > /tmp/prism-rendered.yaml
helm upgrade --install analytics deploy/helm/prism -n prism \
  -f /secure/prism/cluster-values.yaml -f /secure/prism/full-values.yaml \
  --wait --timeout 10m
kubectl -n prism get pods,jobs,pvc
```

namespace/Secret/PVC는 사전에 준비한다. 인증 프록시·Ingress·TLS는 앱 chart와 별도로 구성한다. 공개 요청이 인증을 우회해 API에 직접 들어오지 않게 한다. 구성별 명령과 readiness 검사는 [Kubernetes 설치](02-cluster.md)를 따른다.

## 4. 관리자 UI에서 연동 열기

| 순서 | 설정/사용 작업 | 성공 기준 |
| --- | --- | --- |
| 계정·공간 | [두 계정으로 설치 확인](02-cluster.md#두-계정으로-설치-확인) | 관리자·구성원의 계정 ID가 구분되고, 같은 팀의 데이터는 함께 보며 각자의 소속 공간과 대시보드 권한이 적용됨 |
| 데이터 연결 | 설정에서 연결 유형과 URI/선택 자격증명 등록 | 연결 시험 후 데이터 관리에서 연결 선택·SQL 시험·등록 가능 |
| 로컬 DB 파일 | SQLite/DuckDB 연결에 DB 파일 업로드 | 테이블 조회, 파일 교체 후 갱신 가능 |
| AI | 개인/공용 모델 URI·선택 토큰, 목록 조회 또는 모델 ID 직접 입력 | 등록 후 채팅 도구로 차트·분석·대시보드 적용 가능 |
| Python | 전처리 DAG에 Python 노드 추가 | 새 Job이 실행되고 결과 데이터셋 생성됨 |
| SMTP | 관리자 SMTP 설정 저장·연결 확인 | 승인된 시험 수신자에게 대시보드 PNG 첨부 도착 |
| 예약 | SQL 데이터셋 갱신 및 보고서 예약 설정 | 실행 이력·빌드 상태·시간대와 갱신 결과 확인 |
| 보존 | 자산 이력·로그 보존 설정 검토 | 삭제·복구 범위와 유지보수 실행 계획 확인 |

내부 HTTP AI도 지원한다. 해당 hostname/IP를 `runtime.aiAllowedHosts`에 허용하고 실제 네트워크 접근을 열어야 한다. 모델 목록 조회 성공 후 토큰 저장이 실패하면 암호화 키와 등록 권한을 확인한다. JDBC JAR 등록과 공급자별 연결 예는 [데이터 연결](04-connectors.md)을 따른다.

## 5. 선택적 운영 확장

기능 사용과 자동 확장은 별개다. Metrics Server 확인 후 API HPA, KEDA 설치 후 worker 자동 확장을 켠다. S3 직접 업로드는 브라우저 endpoint/CORS 검증 후 켠다. 유지보수 CronJob은 실제 삭제를 실행하므로 보존 정책·백업·dry-run 결과 확인 후 활성화한다. 예제는 이 항목들을 자동으로 켜지 않는다.

Secret 값만 바꾸면 기존 Pod 환경은 갱신되지 않는다. API·두 worker·dispatcher를 재시작하고 상태를 확인한다. 키를 재생성해서 기존 비밀을 읽을 수 없게 만들지 않는다. 정확한 Deployment 이름과 업그레이드/롤백·백업 절차는 [운영 절차](06-operations.md)에 있다.

## 6. 인수 검사

파일 업로드 → 전체 컬럼 메타데이터 → GUI/다중 소스 전처리 → 차트/분석 → 대시보드 연결 필터 → 공유 → 예약 갱신/메일까지 실제 사용자 권한으로 수행한다. Python은 출력 크기 초과와 네트워크 차단도 확인한다. AI는 실제 공급자 모델의 도구 호출과 중단/오류 흐름까지 확인한다.

설치 완료와 대용량 성능 보장은 구분한다. 기본 worker 메모리는 1억 행·300컬럼·동시 사용자 부하를 보장하지 않는다. [규모 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/scale.md)의 측정 범위를 참고해 실제 데이터·조인·동시 작업으로 한도를 산정한다. 현재 가이드 예제는 정적/렌더링 검증 대상이며 사용자의 운영 Kubernetes에서 실제 설치를 완료했다는 의미는 아니다.
