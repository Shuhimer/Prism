# 5. 선택 기능 설치

[설치 목차](README.md)

## 기능별 활성화 위치

표준 앱 이미지에 포함된 기능과 배포자가 추가로 준비해야 하는 항목입니다.
아래의 Secret 변수는 `runtime.existingSecret`에 넣어 API·worker·dispatcher가
같은 값을 읽게 합니다. 해당 Secret 값을 바꾼 뒤 Deployment를 재시작하세요.
Helm values로 노출된 항목은 표에 별도로 표시했습니다.

| 기능 | 기본/활성화 설정 | 별도 준비와 확인 |
| --- | --- | --- |
| 파일 업로드, 시각화, 분석, GUI 전처리·Join·DAG | 기본 사용 가능 | 저장소와 앱 worker; Python executor·GPU·Airflow 불필요 |
| DB·객체·Lakehouse 연결 | 관리자 데이터 연결 UI; `PRISM_CONNECTOR_ENCRYPTION_KEY` | [21개 유형과 identity 정책](04-connectors.md); 실제 원본 권한·드라이버별 파일 |
| SQL 온라인 데이터셋 전체 갱신 | 데이터셋 등록·갱신 예약 UI | local scheduler 또는 cluster dispatcher/batch worker; CDC/Direct Query 기능 아님 |
| AI 개인/공용 모델 | 모델 UI; 토큰 저장 시 `PRISM_AI_ENCRYPTION_KEY` | OpenAI 호환 서비스; 공용 모델 관리자 `PRISM_AI_ADMIN_SUBJECTS` |
| 서버 기본 AI 모델 | `runtime.aiBaseUrl`, `runtime.aiModel`, Secret `PRISM_AI_API_KEY` | 세 값 모두 있어야 기본 모델 활성화; 토큰 없는 서버는 모델 UI에서 등록 |
| 내부 HTTP/HTTPS AI | `runtime.aiAllowedHosts` | 정확한 host/IP 허용과 실제 DNS·포트 접근, TLS CA |
| 자유 pandas/Polars | 기본 꺼짐; `pythonPreparation.enabled` | 별도 executor 이미지·RWX PVC·Job RBAC·NetworkPolicy CNI; 아래 참조 |
| 보고서 PNG·메일 예약 | SMTP 관리자 UI + 개인 예약 UI; `PRISM_SMTP_ENCRYPTION_KEY` | Chromium·빌드된 프런트엔드·글꼴·SMTP; scheduler/worker |
| S3 직접 업로드 | 기본 꺼짐; `runtime.directUploadEnabled` | 브라우저용 endpoint와 정확한 origin의 CORS |
| 언어·시간대 | `runtime.defaultLanguage`, `runtime.defaultTimezone` | 개인/관리자 설정 UI; IANA 시간대 데이터 |
| API HPA | chart 기본 `api.hpa.enabled: true` | Metrics Server 필요; 없는 클러스터는 설치하거나 HPA 끄기 |
| worker KEDA | 기본 꺼짐; `keda.enabled` | KEDA 설치·RabbitMQ 접근·노드 용량 |

## AI 에이전트

외부 OpenAI 호환 API를 사용하면 앱 서버에 GPU가 필요 없다. `/chat/completions`와 function tools를 지원하는 endpoint/model을 준비한다. 모든 내부 도구는 텍스트 모델로 사용할 수 있다.

API 토큰을 모델 등록부에 저장하려면 Fernet 키를 생성해 `PRISM_AI_ENCRYPTION_KEY`로 runtime Secret에 저장한다. 다음 명령의 결과는 비밀이며 공개 로그에 남기지 않는다. SMTP 키는 별도로 생성한다.

```bash
.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

공용 모델 관리자 subject는 `PRISM_AI_ADMIN_SUBJECTS='["actual-subject"]'`로 설정한다. 개인 모델과 공용 모델은 UI에서 등록하며 API 키는 서버에서 암호화한다. 등록된 endpoint는 HTTP 또는 HTTPS를 사용할 수 있다. URI와 선택적인 토큰을 입력한 뒤 모델 목록을 조회하거나 모델 ID를 직접 입력한다. 모델별 최대 컨텍스트 윈도우(기본 1048576)을 실제 제공자 한도로 설정한다. 대화·도구 입력이 80%에 도달하면 작업 요약을 생성한다. 호환 API의 토큰 수는 보수적으로 추정될 수 있다. 사내 private endpoint는 관리자가 `PRISM_AI_ALLOWED_HOSTS='["model.internal.example.com"]'`로 정확한 호스트를 허용하고 CA를 신뢰하도록 구성한다.

서버 기본 모델을 사용할 경우 values와 Secret으로 설정할 수도 있다:

```yaml
runtime:
  aiBaseUrl: https://provider.example.com/v1
  aiModel: provider-model-id
  aiTimeoutSeconds: 60
```

`PRISM_AI_API_KEY`는 Secret에만 둔다. 최대 출력 토큰과 `max_tokens`/`max_completion_tokens` 선택 설정은 제공하지 않으며 호출에 임의 출력 상한을 추가하지 않는다. 모델의 실제 컨텍스트 윈도우와 제공자 측 출력 한도는 별개다. API root 뒤에 앱이 `/chat/completions`를 붙인다. Responses API 전용 endpoint는 그대로 사용할 수 없다. `PRISM_AI_HOURLY_CALL_LIMIT`(기본 workspace당 시간당 100회)은 호출 제한이며 금액 기준 예산이 아니다.

검증: 텍스트 질의 → 메타데이터 기반 차트 제안 → 사용자 적용 → 실제 분석 실행을 확인한다. 멀티모달 검사에는 실제 공급자 호출이 발생하며 등록 모델의 검사 결과가 이미지 입력 가능 여부에 영향을 준다. 키는 모든 API/worker에 동일하게 제공하고 DB와 함께 복구 가능한 별도 비밀 저장소에 보관한다. 자세한 내용은 [AI 운영](../operations/ai-agent.md)을 참고한다.

## 자유 Python 전처리

GUI 계산·치환·Join·Concat·DAG는 별도 Airflow 없이 동작한다. 자유 pandas/Polars 코드 실행만 격리 executor가 필요하다.

### 로컬 Docker executor

호스트에서 실행하는 API와 Docker daemon이 같은 파일 경로를 볼 수 있는 구성을 사용한다.

```bash
docker build -t prism-python-preparation:local deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:local
# 기본 소켓이 다를 때만 실제 daemon 경로 지정:
# export PRISM_PYTHON_DOCKER_HOST=unix:///actual/path/docker.sock
make api
```

API 서비스 계정에 Docker 실행 권한이 필요하다. 이는 강한 호스트 권한이므로 신뢰하는 로컬 백엔드에만 부여한다. 앱 컨테이너에 docker.sock만 마운트해서 같은 구성이 된다고 가정하지 않는다. 사용자 실행 컨테이너에는 소켓·서비스 자격증명을 전달하지 않는다.

### Kubernetes executor

1. executor 이미지를 빌드하고 worker가 pull할 수 있는 레지스트리에 push한다.
2. 전용 **ReadWriteMany** PVC를 생성한다. 관리형 NFS/EFS/Filestore/CephFS 등 CSI와 StorageClass가 먼저 있어야 한다.
3. PVC가 UID/GID 10001에 쓰기 가능하게 구성하고 용량/쿼터를 지정한다. RWO 디스크로 다중 노드 batch worker를 연결하지 않는다.
4. NetworkPolicy를 실제로 집행하는 CNI를 확인한다. 신뢰할 수 없는 사용자 코드에는 별도 sandbox RuntimeClass(gVisor 등)를 설치·검증한다.

```bash
docker build -t "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG" deploy/python-preparation
docker push "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG"
```

PVC 예:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prism-python-work
  namespace: prism
spec:
  accessModes: [ReadWriteMany]
  storageClassName: REPLACE_WITH_RWX_STORAGE_CLASS
  resources:
    requests:
      storage: 100Gi
```

values 추가:

```yaml
pythonPreparation:
  enabled: true
  image: registry.example.com/analytics/prism-python:REPLACE_WITH_COMMIT_SHA
  existingClaim: prism-python-work
  memory: 2Gi
  maxOutputBytes: '1073741824'
  runtimeClassName: '' # 설치된 sandbox runtime 이름으로 교체 가능
```

chart는 **batch worker에만** `/python-preparation` PVC와 Kubernetes service-account token을 마운트합니다. Role/RoleBinding은 namespace의 `batch/jobs`에 `create,get,delete` 권한을 부여합니다. 사용자 Job에는 service-account token을 마운트하지 않습니다. 생성 Job은 UID/GID 및 fsGroup 10001, 읽기 전용 루트, capability 제거, 별도 process namespace를 사용합니다. chart는 `prism-python-preparation=true` Job Pod의 ingress/egress를 모두 거부하는 NetworkPolicy를 만듭니다. CNI의 실제 강제와 다른 허용 정책의 영향을 확인하세요.

입력은 PVC의 실행별 디렉터리를 읽기 전용으로 마운트합니다. 사용자 컨테이너에는 쓰기 가능한 host/PVC 출력 마운트가 없습니다. `/output`은 Docker tmpfs 또는 Kubernetes memory emptyDir이며 한 실행당 `maxOutputBytes + 1 MiB`, `/tmp`는 256 MiB로 제한합니다. Docker는 출력 inode도 4,096개로 제한합니다. 메모리 파일시스템 사용량도 container memory 한도에 포함되므로 Python 작업 메모리와 함께 `memory`를 산정합니다.

Docker는 `--hold` runner에서 두 파일만 deadline/바이트 제한을 적용해 읽어옵니다. Kubernetes는 별도 trusted exporter 컨테이너가 scratch를 읽기 전용으로, 실행별 PVC 출력을 쓰기 가능하게 마운트합니다. `result.parquet`(설정된 최대 크기)와 `status.json`(8 KiB)만 regular-file/no-symlink 검사 후 원자적으로 복사합니다. executor 이미지의 exporter 프로세스에는 128 MiB 메모리 한도가 있습니다. 임의 추가 파일은 메모리 scratch에만 남았다가 실행 종료 시 제거됩니다.

**업그레이드 시 앱 API/worker와 executor 이미지를 함께 갱신해야 합니다.** 예전 executor 이미지는 `--hold/--ready/--read/--export` 출력 전달 규약을 지원하지 않습니다. immutable tag/digest를 사용하고 `imagePullSecrets`를 설정하면 생성 Job도 해당 pull secret 목록을 사용합니다. PVC는 여전히 입력 staging과 검증된 결과를 저장하므로 동시 실행 수·입력 크기·보존 용량을 별도로 계획합니다. RuntimeClass 구현 자체나 RWX CSI는 chart가 설치하지 않는다. 추가 Python 패키지는 검토한 executor 이미지에 미리 넣는다. 코드에서 `pip install`이나 외부 DB 접속을 하는 실행 환경이 아니다.

검증: 작은 GUI → Python → 두 출력 데이터셋의 DAG 실행, timeout/메모리 초과 실패 표시, 다른 실행의 파일 접근 차단, 외부 네트워크 차단을 검사한다. [전처리 문서](../product/data-preparation.md)에 입력/출력 코드 규약이 있다.

## 예약 보고서와 SMTP

1. 별도 Fernet 키를 `PRISM_SMTP_ENCRYPTION_KEY`로 모든 API/worker에 주입한다.
2. 관리자 **SMTP·보고서 운영**에서 SMTP host, 587 STARTTLS 또는 465 TLS, 발신 주소·인증 정보를 저장한다.
3. 저장된 연결 확인으로 TLS/인증을 검사한다. 이 검사는 메일을 보내지 않는다.
4. SPF/DKIM/DMARC, 발신자 허용 정책, egress 포트, 공급자 발송 한도를 설정한다.
5. 사용자가 **내 보고서 예약**에서 수신자·대시보드·시간대를 설정하고 승인된 시험 수신 주소로 발송을 확인한다.

표준 이미지에 Chromium·한글 글꼴이 포함된다. 소스 실행은 Chromium/글꼴을 별도 설치하고 필요한 경우 `PRISM_CHROMIUM_PATH`를 설정한다. 클러스터 dispatcher와 batch worker가 예약/발송을 처리하고 로컬 설치는 앱의 local scheduler를 사용하므로 별도 Airflow를 설치하지 않는다. 보고서는 저장된 대시보드를 PNG로 캡처해 첨부하며 소유자의 현재 접근 권한으로 읽는다. HTML·외부 URL을 임의로 브라우저 네트워크에서 불러오는 렌더러가 아니므로 보고서 이미지는 앱에 업로드한다.

소스 실행에서 필요한 준비 예시(Debian/Ubuntu)는 다음과 같다. 앱의 Python 의존성 설치도 완료되어 있어야 한다.

```bash
sudo apt-get update
sudo apt-get install -y chromium fonts-noto-core fonts-noto-cjk tzdata
npm --prefix frontend ci
npm --prefix frontend run build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
export PRISM_CHROMIUM_PATH=/usr/bin/chromium
```

`PRISM_SMTP_ENCRYPTION_KEY`와 SMTP 비밀번호를 로그나 values에 넣지 않는다. SMTP TLS는 시스템 CA를 검증한다. plaintext는 기본 거부되며 `PRISM_SMTP_ALLOW_PLAINTEXT=1`을 명시한 테스트 환경에서만 선택적으로 사용할 수 있다. 이 변수, `PRISM_CHROMIUM_PATH`, 암호화 키에는 전용 Helm values 필드가 없으며 공통 runtime Secret/배포 환경으로 전달한다. SMTP 연결 검사는 인증까지 확인하고 실제 수신·첨부파일·시간대 검증은 별도 시험 발송으로 수행한다. SMTP 전송 중 장애가 나면 중복 발송을 피하기 위해 자동 재발송하지 않는 경우가 있다. [보고서 운영](../operations/retention-reporting.md)에 상태별 대응이 있다.

## 직접 업로드, 언어와 시간대

S3 직접 업로드는 `runtime.directUploadEnabled: true`로 켠다. 브라우저에서 접근 가능한 `runtime.s3PublicEndpoint`, private 버킷, 정확한 서비스 origin의 PUT CORS와 서명 URL 동작을 확인한다. 서버 내부 endpoint만 열어 놓으면 브라우저 업로드는 실패한다. 기본 업로드 한도는 5 GiB이며 API·프록시·스토리지 timeout/제한을 함께 조정한다.

`runtime.defaultLanguage: system`, `runtime.defaultTimezone: system`이 기본이다. 관리자의 전체 설정과 사용자의 개인 설정을 사용할 수 있다. 명시적 서버 기본값 예는 `ko`, `Asia/Seoul`이다. UI의 system 선택은 클라이언트 시스템 설정을 따른다. Kubernetes CronJob의 실행 시간대와 사용자의 보고서 시간대는 별개의 설정이다. 번역 누락은 영어 fallback을 사용한다. [다국어 설정](../product/localization.md)을 참고한다.

## 자동 확장

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 \
  -n kube-system --wait
helm upgrade --install keda kedacore/keda --version 2.21.0 \
  -n keda --create-namespace --wait
```

관리형 클러스터에 Metrics Server가 있으면 중복 설치하지 않는다. 정상적인 kubelet 인증서 신뢰 구성을 사용한다. 설치 후 `kubectl top nodes`로 확인하고 `api.hpa.enabled: true`, `keda.enabled: true`로 앱을 재배포한다. KEDA가 RabbitMQ 주소/자격증명에 접근 가능한지 확인한다. worker 최대 개수, DB 연결 예산, 노드 autoscaler 용량은 별도로 맞춘다. HPA/KEDA는 노드를 직접 생성하지 않는다.

### 내부망 AI 모델 주소가 거부될 때

HTTP도 지원하지만 내부망 목적지는 서버에서 명시적으로 허용해야 한다. 예를 들어 UI 주소가 `http://192.168.10.20:8000/v1`이면 API와 워커 실행 환경에 다음 값을 설정하고 프로세스를 재시작한다.

```bash
export PRISM_AI_ALLOWED_HOSTS=192.168.10.20
```

단일 호스트는 `PRISM_AI_ALLOWED_HOSTS=aaa.com`처럼 사용할 수 있다. 여러 호스트는 `aaa.com,bbb.com` 또는 JSON 배열 `["aaa.com","bbb.com"]`을 사용한다. 셸에서 JSON 배열을 입력할 때 붙이는 바깥 따옴표는 셸 문법이며, 값 자체에 필수인 문자가 아니다. 배포 도구가 JSON 문자열로 감싸거나 바깥 따옴표를 값에 포함해 전달한 경우도 처리한다.

호스트 이름을 사용하는 경우에는 IP 대신 입력한 이름을 등록한다. 예: `http://llm.internal:8000/v1` → `["llm.internal"]`. 허용 목록에는 프로토콜·포트·경로를 넣지 않는다.

Helm 설치는 기존 values의 `runtime`에 다음을 추가하고 기존 설치 절차로 upgrade한다. 공통 ConfigMap을 API·워커가 함께 사용하고 설정 체크섬 변경으로 Pod가 갱신된다.

```yaml
runtime:
  aiAllowedHosts:
    - llm.internal
    - 192.168.10.20
```

허용 목록은 네트워크 연결을 생성하지 않는다. API·워커에서 해당 호스트를 해석하고 포트에 접속할 수 있어야 한다. Pod의 `localhost`는 사용자 PC나 모델 서버를 뜻하지 않는다. 모델 조회는 기본 주소 뒤 `/models`를 호출하므로 제공자의 경로(일반적으로 `/v1`)를 확인한다. 주소 차단, DNS 실패, 연결 실패, 인증 거부, 모델 목록 경로 없음은 UI에서 구분해서 안내한다. 제공자의 응답 본문과 토큰은 오류 안내에 포함하지 않는다.

### 모델 목록 조회 후 등록이 실패할 때

모델 목록 조회는 입력한 토큰을 일시적으로 전송하지만 저장하지 않는다. 최종 등록은 토큰을 암호화하므로 API·워커에 유효한 **동일한** `PRISM_AI_ENCRYPTION_KEY`가 필요하다. 키가 없거나 형식이 잘못되면 토큰 저장은 불가능하다. 설정 UI는 이 상태를 미리 표시하고 토큰을 포함한 등록을 비활성화한다. 토큰이 필요 없는 모델은 이 키 없이 등록할 수 있다.

위 Fernet 생성 명령으로 키를 한 번 생성하고 배포 Secret에 보관한 뒤 API·워커를 재시작한다. 앱을 재시작할 때마다 키를 새로 생성하면 기존 토큰을 읽지 못한다. 기존 키가 바뀐 경우 원래 키를 복원하거나 올바른 키를 배포한 후 각 모델의 토큰을 다시 등록한다. UI 안내가 정상이어도 등록이 실패하면 등록 API의 상태 코드·오류 코드를 확인한다. 모델 목록 조회 성공만으로 저장소·등록 권한이 정상임을 보장하지 않는다.

### 개별 산점도 렌더링 한도

`PRISM_CHART_MAX_FULL_POINTS`는 산점도·버블의 개별 점 전송 상한이며 기본 200000이다. Helm에서는 `runtime.chartMaxFullPoints`로 지정한다. 전체 표시 모드는 한도 초과 시 표본으로 바꾸지 않고 오류를 반환한다. 브라우저·API·작업 결과 저장소 메모리를 고려해 설정한다. 전체 대용량 분포는 2D 밀도 차트로 집계할 수 있다.
