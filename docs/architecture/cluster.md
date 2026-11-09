# 다중 사용자·Kubernetes 실행

`DATA_VIZ_MODE=cluster`는 FastAPI pod에 데이터나 작업 상태를 보관하지 않는다. 기존 단일 프로세스 개발 모드는 `local`이다. 클러스터의 API, worker, dispatcher는 각자 디스크를 쓰며 기본 데이터 처리에는 RWX 공유 볼륨과 sticky session이 필요 없다. 선택적인 자유 Python Kubernetes executor에는 전용 RWX 볼륨이 필요하다. 전체 설치 순서는 [설치 가이드](../install/README.md)를 참고한다.

```mermaid
flowchart LR
  U[브라우저] --> O[OIDC 인증 프록시]
  O --> A[FastAPI · 복수 pod]
  A --> P[(PostgreSQL\n데이터셋·대시보드·작업·outbox)]
  A --> S[(S3\n원본·Parquet·내보내기)]
  P --> D[Outbox dispatcher · 복수 pod]
  D --> R[RabbitMQ quorum queues]
  R --> I[대화형 Celery workers\n차트·필터 조회]
  R --> B[배치 Celery workers\n입력·Join·Pivot·통계·mining·export]
  I --> P
  B --> P
  I --> S
  B --> S
```

## 선택

Celery 5.6을 유지한다. 지금 필요한 것은 여러 사용자의 독립적인 작업을 큐에 넣고 worker pod로 분산하는 기능이다. Celery의 Python 생태계, 운영 도구, RabbitMQ 연동을 그대로 활용한다. Temporal은 장기간의 복잡한 단계별 workflow가 필요할 때, Ray/Dask는 **하나의 계산 자체를 여러 노드로 나눌 때** 검토할 수 있다. 현재는 단일 작업을 worker 한 개에서 실행한다. 기본 경로는 Polars이며 확장 차트·시간 집계와 spill 경로는 DuckDB를 사용한다. pod 증설은 동시 처리량을 늘리며 단일 쿼리의 메모리를 합치거나 지연 시간을 자동으로 줄이지 않는다.

Redis 결과 backend와 pod별 SQLite를 공유 상태로 사용하지 않는다. RabbitMQ는 durable quorum queue와 publisher confirm, Celery는 late ACK, prefetch 1, worker-lost 재전달을 사용한다. 운영 RabbitMQ는 세 노드 이상, PostgreSQL/S3는 운영 환경에 맞는 HA·백업 구성이 필요하다. Helm chart는 이 서비스를 새로 설치하지 않고 기존 관리형 서비스를 연결한다.

## 일관성과 장애 처리

- 작업 접수와 outbox 행을 **같은 PostgreSQL 트랜잭션**에 쓴 후 `202`를 반환한다. broker가 중단돼도 접수 내역이 사라지지 않는다. 업로드는 먼저 S3에 완료한 후 접수한다.
- 여러 dispatcher는 짧은 DB transaction에서 outbox 전송 예약을 하나씩 확정하고, transaction 밖에서 broker에 publish한다. publisher confirm 이후 별도 transaction으로 전달 완료를 기록한다. 전달 직후 DB commit 전에 종료되면 중복 전송될 수 있으며 worker claim이 중복 실행을 막는다.
- 관리형 source scheduler는 dispatcher의 별도 daemon thread에서 실행한다. `PRISM_SOURCE_SCHEDULE_SECONDS`(기본 5초, 최소 1초) 간격은 한 tick 완료 후부터 계산되며, 느린 source 조회가 일반 outbox loop를 막지 않는다. tick마다 기한이 지난 source 또는 파일 connection revision이 변경된 source를 최대 100개 선택한다. 실행 중이거나 휴지통에 있는 source는 제외한다. workspace별 순위와 source JSON의 `scheduler_checked_at`을 사용해 대기 중인 workspace와 반복 거절된 source를 순환한다. 선택 후 실제 실행 접수는 기존 source admission 및 due-time 재검사를 거친다. 이 checkpoint는 실행 lease가 아니며, 재시작이나 여러 dispatcher의 중복 선택은 허용된다.
- worker는 원자적 claim과 증가하는 attempt 번호로 작업을 소유한다. 기본 lease 90초, 30초마다 heartbeat를 갱신한다. worker 종료·OOM·강제 timeout 후 만료된 작업을 최대 3회 재시도한다.
- 데이터셋 쓰기와 완료 commit은 현재 lease·attempt를 다시 검사한다. 오래된 worker가 새 결과를 덮거나 삭제하지 못한다. 데이터셋 공개와 작업 성공은 같은 트랜잭션이다. 재시도는 동일한 논리 데이터셋 ID를 사용한다.
- 오래된 queued 작업도 재전달하여 claim 전 DB 장애 등으로 메시지가 사라진 경우를 복구한다. 정상 처리 중 중복 전달은 claim에서 종료한다.
- 이 보장은 **결과의 중복 공개 방지**다. 계산이나 S3 업로드가 물리적으로 한 번만 실행된다는 보장은 아니다. 장애·거절된 중복 업로드의 미참조 객체는 남을 수 있다. 데이터 파일 전체에 만료 규칙을 걸지 말고 메타데이터와 대조하는 별도 GC/보존 정책을 운영해야 한다. 현재 Helm maintenance CronJob은 참조 검사 기반 GC와 보존 정리를 제공한다. [보존 정책](../operations/retention-reporting.md)을 설정한 뒤 활성화한다.
- `Idempotency-Key`를 주면 워크스페이스 안에서 같은 요청은 같은 job을 반환한다. 다른 payload로 같은 키를 재사용하면 409다. 기본 활성 작업 한도는 workspace당 20개다. API pod당 multipart 업로드는 한 개로 제한하여 요청 본문이 임시 디스크를 동시에 채우는 것을 막는다(`PRISM_API_MAX_UPLOADS`, 기본 1). DB 트랜잭션으로 동시 접수에도 적용한다.

## 데이터·인증·대시보드

JWT 서명은 RS256/ES256만 허용하고 issuer, audience, subject, expiry를 검증한다. 신뢰하는 IdP의 **서명된** `workspace` claim으로 접근을 제한하며, claim이 없으면 subject를 개인 workspace로 쓴다. claim 이름은 설정 가능하다. 서명된 `workspaces` 문자열 배열로 추가 소속을 받을 수 있다. 클라이언트의 `__workspace` 선택은 이 서명된 목록과 기본 공간 중 하나인지 매 요청 검사한다. 클라이언트 `X-Workspace` 같은 헤더는 사용하지 않는다. IdP가 사용자의 임의 workspace claim 발급을 허용해서는 안 된다.

웹 로그인은 기존 OIDC 인증 프록시/게이트웨이를 앞에 연결한다. 프록시가 설정된 issuer/audience에 맞는 서명 JWT를 `Authorization: Bearer ...`로 전달해야 한다. access token과 OIDC ID token의 전달 방식은 프록시에 따라 다르므로 [인증 설치 예제](../install/03-platform.md#인증과-외부-진입점)를 따른다. 브라우저는 같은 origin의 프록시 세션 cookie를 사용한다. 프록시는 외부에서 온 Authorization을 적절히 검증·교체하고 로그인/로그아웃 및 CSRF 방어를 담당해야 한다. 이 저장소에는 독립적인 IdP·로그인 화면을 포함하지 않는다. API 직접 사용은 Bearer 토큰으로 가능하다. 변경 요청의 Origin도 `PRISM_PUBLIC_ORIGIN`과 비교하며, 인증된 응답은 `Cache-Control: no-store`다. auth proxy 뒤의 웹에서 계정을 바꾼 뒤에는 페이지를 새로고침한다.

데이터셋, job, dashboard 조회와 변경은 모두 workspace 조건을 적용한다. 같은 workspace 사용자는 데이터를 공유한다. 대시보드는 개인별 공유 ACL을 적용하고 계정 관리자 역할을 제공한다. 데이터셋의 기본 격리 단위는 workspace이며 별도 dataset RLS를 제공한다는 뜻은 아니다. S3 키도 workspace 해시 prefix 아래에 생성한다. S3 bucket은 비공개로 두고 API/worker에만 IAM 접근을 부여한다. 다운로드는 workspace 권한 확인 후 **5분짜리 서명 URL**로 보낸다. 이 URL 자체는 만료 전까지 소지자에게 접근 권한을 준다.

대시보드는 PostgreSQL에 저장하고 revision으로 낙관적 동시성 검사를 한다. 다른 사용자가 먼저 수정하면 409를 보여주고 자동 저장을 중단하며 현재 편집은 화면에 유지한다. **저장 재시도** 또는 **초안 보존 후 서버본 불러오기**를 선택한다. 서버본을 불러올 때 미저장 변경은 별도의 복구 초안으로 남긴다. cluster 모드는 기존 localStorage 대시보드를 자동 업로드하지 않는다.

Parquet 원본은 S3에 저장하고 worker는 ETag/VersionId로 스냅샷을 읽어 pod 로컬 cache에 내려받는다. cache는 용량 제한, 원자적 다운로드, 작업 종료까지 read pin, 비사용 파일 LRU 제거를 사용한다. 한 작업의 필요한 원본이 cache 한도보다 크면 507이다. **S3 원격 range scan이나 여러 노드에 걸친 단일 계산은 아직 없다.** cache 및 임시 디스크를 실제 압축 파일 크기·출력·spill에 맞춰 늘려야 한다.

cluster의 서버 가져오기는 `workspaces/<sha256(workspace)>/inbox/<상대 경로>`의 **단일 파일**을 받는다. 파일 형식은 CSV/JSON/JSONL/Parquet/Excel이다. 운영자가 IAM으로 inbox 파일을 배치한 후 UI에 `facts.parquet` 같은 경로를 입력한다. 업로드 크기 제한은 우회하지만 worker cache/디스크 제한은 적용된다. 분할 디렉터리의 Hive import는 현재 local 모드에서만 지원한다.

## Kubernetes 배포

이미지는 API, worker, dispatcher, migration에서 공통으로 쓴다.

```bash
docker build -t YOUR_REGISTRY/prism:0.4.0 .
docker push YOUR_REGISTRY/prism:0.4.0
```

DB 사용자에게 초기 schema 생성 권한을 주거나 배포 migration 계정으로 사전 실행한다. 운영 Secret `prism-runtime`을 namespace 안에 미리 준비한다. 키는 아래와 같다. 비밀번호가 든 값을 git에 저장하지 않는다.

| Secret 키 | 용도 |
| --- | --- |
| `PRISM_MODEL_SIGNING_KEY` | API/모든 worker 공통 32바이트 이상 키. 누락 시 시작 거절, 별도 escrow/동일 키 복원 필수 |
| `PRISM_DATABASE_URL` | `postgresql://...` (운영은 TLS/verify-full 구성) |
| `PRISM_BROKER_URL` | `amqps://...` (RabbitMQ vhost/권한 사전 생성) |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | S3 호환 서비스 정적 자격증명일 때만. AWS는 IRSA/Pod Identity 권장 |

`deploy/helm/prism/values.yaml`을 복사해 이미지, 실제 OIDC issuer/audience/JWKS, 공개 origin, S3 bucket·region·endpoint와 ingress/auth proxy를 지정한다. S3는 versioning과 암호화, 미완료 multipart 중단 lifecycle을 권장한다. S3 호환 endpoint와 브라우저용 public endpoint가 다르면 둘 다 설정한다.

```bash
helm upgrade --install analytics deploy/helm/prism \
  --namespace prism --create-namespace -f your-values.yaml --wait --timeout 10m
```

pre-install/pre-upgrade Job이 ordered ledger migration으로 현재 릴리스의 PostgreSQL schema까지 갱신한다. 기존 데이터와 보드 ACL을 보존하고 적용을 재실행할 수 있다. Secret과 이미지 pull 권한은 Job 실행 전에 있어야 한다. migration 실행과 readiness는 같은 registry를 사용해 누락된 필수 migration을 차단한다. API는 liveness와 공용 DB/S3 readiness를 제공하며 저장소 장애 때 새 트래픽을 받지 않는다. broker 중단 중에는 outbox에 접수할 수 있으므로 API readiness를 broker에 종속시키지 않는다. worker는 pod당 concurrency 1, native threads 2이며 약 4GiB memory limit을 기본 제공한다. 긴 작업의 scale-down 종료 유예는 task hard timeout+60초다. 노드 강제 종료는 lease 복구로 처리한다.

기본 API HPA는 CPU 기준으로 2~10개다. replica 수를 직접 제어하려면 HPA를 끈다. worker는 다음처럼 pod만 늘릴 수 있다.

```bash
kubectl -n prism scale deployment analytics-prism-worker-batch --replicas=6
kubectl -n prism scale deployment analytics-prism-worker-interactive --replicas=4
```

KEDA를 별도로 설치한 경우 `keda.enabled=true`로 두 worker deployment를 큐 길이 기준 자동 확장한다. KEDA와 수동 replicas 제어를 동시에 사용하지 않는다. 기본 최소 2개, 최대 12개씩이다. 대화형/배치 큐를 분리하고 workspace별 실행 한도와 전역 admission 한도를 적용한다. 사용자별 요금제나 단일 작업의 분산 실행 기능은 별개다.

공유 상태 서비스의 용량, 노드 CPU/메모리/ephemeral disk, S3 대역폭, PostgreSQL 연결 수도 함께 확보해야 한다. 프로세스당 DB pool 기본 최대 4개이므로 replica 수를 고려하고 필요하면 PgBouncer를 연결한다. autoscaling이 공유 인프라의 용량을 무한히 늘리지 않는다.

## 검증과 재현

```bash
.venv/bin/python tools/cluster_infra.py up
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest backend/tests/cluster -v
.venv/bin/python tools/image_smoke.py --image prism-cluster:0.4.0
.venv/bin/python tools/cluster_infra.py down
helm lint deploy/helm/prism
helm template check deploy/helm/prism --set keda.enabled=true --set ingress.enabled=true
```

Docker 기반 PostgreSQL 17, RabbitMQ 4.1, SeaweedFS 3.85 S3 호환 서비스를 실제 실행한다. 테스트용 비밀번호는 매번 생성하고 무시되는 `.cluster-local/`의 0600 파일에만 둔다. 포트는 localhost에만 노출한다. 개발·통합 검증용 단일 인스턴스이며 운영 HA 설정을 의미하지 않는다.

통합 테스트는 두 API 프로세스, 두 Celery worker, 두 dispatcher가 서로 다른 작업 디렉터리에서 동작하는 동안 파일 입력·query·차트·Join·Pivot·통계·내보내기, workspace 격리, dashboard revision 충돌, idempotency, 오래된 lease의 쓰기 차단, worker 프로세스 그룹 SIGKILL 후 재시도, RabbitMQ stop/start 중 접수 보존을 검사한다. Kubernetes 실클러스터 배포, 노드 장애·broker quorum 유실, 동시 사용자 부하의 p95/SLA 검증은 별도 운영 검증이다.

기존 로컬 SQLite·파일 데이터는 cluster 저장소로 자동 이전하지 않는다. 새 workspace로 파일을 재입력하고 대시보드 참조를 다시 구성해야 한다. 기존 로컬 사용은 그대로 가능하다. 1억+ 행 단일 worker 성능 검증은 [별도 보고서](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/scale.md)에 있으며 이번 클러스터 기능 테스트와 측정 범위가 다르다.

## 이번 변경 검증 기록

2026-11-02 관리 환경에서 Polars·DuckDB 각각 기본 API/엔진/인증 테스트 108개를 통과했다. opt-in 클러스터 테스트는 인프라 서비스와 실제 worker를 실행하며 별도 수행한다. Chromium으로 비동기 차트 연동, 서버 저장·복원, 충돌 초안 보존, 다운로드, S3 inbox 입력을 검사한다. Helm lint와 KEDA·ingress를 켠 manifest 렌더링을 확인했고 kubeconform으로 내장 Kubernetes 리소스 11개를 검증했다. KEDA CRD 두 개는 로컬 schema가 없어 kubeconform 검증에서 제외했다. 실 Kubernetes cluster에 설치했다는 의미는 아니다.

최종 인증·클러스터·브라우저 검사 **15개가 60.25초에 통과**했다. 두 worker를 각각 대화형·배치 큐에만 연결하여 큐 분리를 확인했다. 빌드 이미지에서 비루트·읽기 전용 API/worker/dispatcher 컨테이너를 실제 실행하고 공용 저장소와 비동기 차트 생성까지 통과했다. [기계 판독 검증 기록](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/cluster-validation.json)에 이미지 ID와 검증 범위를 남겼다. 테스트 중 vfs Docker 빌드 캐시로 디스크가 부족해 RabbitMQ의 디스크 경보가 발동하는 상황도 발견했으며, 사용하지 않는 빌드 캐시를 정리한 뒤 통과했다. 이미지 smoke test는 Docker 저장 방식별로 여유 디스크를 확인한다(vfs 8 GiB, 공유 레이어 2 GiB). 운영에서도 broker 디스크·메모리 경보와 outbox 적체를 모니터링해야 한다.


## 릴리스 후보 기능 설정

workspace별 lane 동시 실행은 `PRISM_WORKSPACE_RUNNING_INTERACTIVE`·`PRISM_WORKSPACE_RUNNING_BATCH`(각1), interactive hard limit은 `PRISM_INTERACTIVE_TIME_LIMIT`(120초), cache TTL은 `PRISM_QUERY_CACHE_SECONDS`(60초)다. cache는 workspace·snapshot·shared grant/revision 범위를 분리한다. 상세 검증·한계는 [아키텍처 결정](decisions/README.md)을 참고한다.

S3 direct upload는 기본 비활성이며 `PRISM_DIRECT_UPLOAD_ENABLED=true`로 활성화한다. public endpoint는 브라우저에서 접근 가능해야 하고 실제 앱 origin에 PUT을 허용하는 CORS가 필요하다. object key/upload ID는 서버가 만들고 signed part Content-Length 및 완료 시 ListParts/HeadObject로 크기·소유 세션을 검증한다. 미완료 multipart lifecycle과 ingress idle/size 정책은 운영 설정이다.

[운영 절차](../operations/README.md)는 scoped metrics/threshold alerts, dry-run/apply GC, outbox 보존, quiesced backup/격리 restore 및 서명키 escrow/회전 계약을 정의한다. CI의 실제 restore는 disposable DB/bucket만 대상으로 한다.

## Parquet 범위 읽기

조회와 프로파일링은 전체 S3 객체를 pod 디스크에 내려받지 않고 필요한 바이트 범위를 읽는다. Polars는 Arrow Parquet 배치에 필요한 열만 읽고 원래 Polars 조건식을 적용한다. DuckDB는 수명이 제한된 읽기 전용 `prismrange://` 핸들을 사용한다. URL에는 자격증명이나 객체 키를 넣지 않으며, 매 범위 요청에 ETag 조건 및 가능한 경우 버전을 지정한다. 응답의 범위·길이·버전이 다르면 실패한다. 전체 객체 SHA-256을 다시 계산하는 방식과는 구분된다.

`PRISM_RANGE_CACHE_BYTES`는 프로세스별 블록 캐시 예산(기본64 MiB), `PRISM_RANGE_BLOCK_BYTES`는 블록 크기(기본1 MiB,64 KiB~8 MiB)다. 유효 캐시 예산은 최소 한 블록이다. 디코딩 배치와 엔진 작업 메모리는 별도이며 worker 프로세스 수에 맞춰 메모리를 산정한다. 일반 파일 업로드·커넥터 입력 변환 등 전체 파일이 필요한 작업의 기존 staging 제한은 유지된다. 사용한 S3 핸들은 작업 scope가 끝나면 만료된다.


### 배치·disruption 설정과 dispatcher probe

Helm의 worker/dispatcher PDB, 역할별 topology spread, 종료 grace와 dispatcher 반복 heartbeat 설정은 [운영 설치 가이드](../install/06-operations.md#노드-분산draindispatcher-진행-감시)를 따른다. API PDB는 기존 설정을 유지한다. dispatcher heartbeat는 의존성 정상 여부가 아니라 반복 진행을 뜻하며 liveness 재시작은 기본 비활성이다. 실제 drain/Pod 강제 종료/CNI 네트워크 격리는 운영 클러스터 인수 항목이다.
