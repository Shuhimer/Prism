# 6. 운영 인수·업그레이드·복구

[설치 목차](README.md) · [이미지 빌드](07-images.md) · 상세 CLI 계약: [운영 문서](../operations/README.md)

## 배포 전 자원 예산

[cluster-values.yaml](examples/cluster-values.yaml)은 autoscaler를 끈 8개 앱 Pod의 **기능 검증용 시작 구성**이다. replica 수만으로 HA를 보장하지 않는다. API PDB(`maxUnavailable: 1`)는 기본 유지한다. worker/dispatcher PDB와 역할별 topology spread는 선택 설정이며 운영 예제에서는 켜져 있다. 기본 chart에서는 꺼져 있다. anti-affinity와 일반 앱 NetworkPolicy는 별도 운영 정책이다. replica 수와 soft spread만으로 노드/AZ 장애 복구를 보장하지 않는다.

| 구성요소 | 개수 | Pod당 CPU request / limit | Pod당 RAM request / limit | Pod당 ephemeral request / limit | scratch emptyDir cap |
| --- | ---: | --- | --- | --- | --- |
| API | 2 | 250m / 2 | 512Mi / 2Gi | 1Gi / 8Gi | 8Gi |
| interactive worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| batch worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| dispatcher | 2 | 100m / 1 | 128Mi / 512Mi | 미지정 / 미지정 | 1Gi |
| 합계: 상주 8개 | 8 | **4.7 / 14 CPU** | **9.25 / 21Gi** | **명시된 값만 42 / 112Gi** | **114Gi** |

scratch cap은 미리 확보되는 디스크 용량이 아니다. 컨테이너 로그·이미지 레이어·JDBC JAR·노드 시스템 예약도 별도로 필요하다. dispatcher에는 ephemeral request/limit가 없으므로 표의 112Gi가 전체 Pod의 강제 디스크 상한은 아니다. rollout은 각 Deployment에 `maxSurge: 1`, `maxUnavailable: 0`이므로 최대 4개 추가 Pod 자리도 필요하다. autoscaler를 켜면 최대 replica 기준으로 다시 계산한다.

임시/선택 자원은 위 합계에 포함되지 않는다.

- migration Job: CPU 100m/1, RAM 128Mi/256Mi(request/limit). maintenance Job: CPU 100m/1, RAM 256Mi/1Gi, scratch cap 1Gi.
- 자유 Python Job 1개: 두 컨테이너 합산 CPU request 300m / limit 3, RAM request 288Mi / 기본 limit 2176Mi(`2Gi + 128Mi`). executor `pythonPreparation.memory` 변경 시 다시 계산한다. `/tmp` 256Mi와 출력 최대값+1Mi의 메모리 emptyDir 사용량도 Pod 메모리 계획에 포함한다. 동시에 실행하는 Job 수만큼 증가하며 기존 batch worker 자원도 계속 사용한다.
- [platform.yaml](examples/platform.yaml)의 PostgreSQL 3개 + RabbitMQ 3개는 추가 CPU request 6 / limit 18, RAM request 12 / limit 36Gi, PVC 합계 360Gi(3×100Gi + 3×20Gi)이다. operator·S3·Ingress·OIDC·모니터링 자원은 미포함이다. [SeaweedFS 평가 예제](examples/seaweed-values.yaml)의 명시된 data PVC는 112Gi이며 외부 차트가 추가하는 자원/기본값은 렌더링해서 확인한다.

기능별 한도는 노드의 물리적 여유와 함께 설정한다. 예제는 업로드 한도를 1GiB(`runtime.maxUploadBytes: 1073741824`)로 낮춰 시작한다. 앱 기본 5GiB 한도로 올리려면 처리 중 동시 파일·spill 여유를 먼저 확보한다. 예제의 `runtime.cacheBytes: 2147483648`은 **전체 객체 staging cache**의 2GiB 예산이다. Parquet 조회의 range cache와 쿼리 메모리·spill·업로드/내보내기 파일까지 포함한 총 RAM/디스크 제한이 아니다. 범위 읽기를 사용해도 CSV/Excel/연결 파일 staging은 전체 객체를 저장할 수 있다. `PRISM_RANGE_BLOCK_BYTES`(기본 1MiB), `PRISM_RANGE_CACHE_BYTES`(기본 64MiB), `PRISM_SOURCE_SCHEDULE_SECONDS`(기본 5초)는 현재 별도 chart values 키가 없으며 필요한 경우 `runtime.existingSecret` 환경변수로 지정한다. 실제 range cache 최소 예산은 block 크기다. Pod별 worker concurrency는 1이므로 메모리 부족을 replica 증가만으로 해결하지 않는다.

## 노드 분산·drain·dispatcher 진행 감시

`workers.interactive.podDisruptionBudget`, `workers.batch.podDisruptionBudget`, `dispatcher.podDisruptionBudget`는 `{enabled: true, maxUnavailable: 1}`로 켤 수 있다. 단일 replica에서도 자발적 drain을 영구 차단하지 않도록 `minAvailable: 1`을 기본 강제하지 않는다. 반대로 replica 1개일 때 `maxUnavailable: 1`은 일시 중단을 허용하므로 무중단이 필요하면 최소 2개와 노드 여유를 확보한다. PDB는 비자발적 노드 장애나 Deployment rollout의 가용성 보장이 아니다.

`scheduling.topologySpread.enabled: true`는 release/역할별 Pod를 기본 `kubernetes.io/hostname`, `maxSkew: 1`, `ScheduleAnyway`로 분산 권장한다. `topologyKey`를 `topology.kubernetes.io/zone`으로 바꿀 수 있으며 노드 라벨을 먼저 확인한다. `DoNotSchedule`은 가용 노드/zone이 부족할 때 Pod Pending을 만들 수 있다. hard 배치 조건은 대상 클러스터에서 검증한 뒤 적용한다.

worker `terminationGracePeriodSeconds`의 기본은 `runtime.taskTimeLimit + 60`, dispatcher는 60초다. worker별 값을 직접 지정할 수 있지만 실제 최대 작업·idle AI 응답·Python Job 정리 시간보다 짧으면 warm shutdown이 끝나기 전에 강제 종료될 수 있다. 유한 grace 안에서 끝나지 않은 작업은 lease와 멱등 실행 경로로 복구해야 한다. 노드 drain에서는 신규 작업 수신 중단, 실행 중 작업 완료/복구, 중복 결과 없음까지 확인한다.

`dispatcher.probes.enabled` 기본값은 true다. startup/readiness는 `app.cluster.dispatcher_health`가 마지막 반복 완료 시각을 검사한다. 외부 의존성 오류로 정상 재시도하는 동안 liveness 재시작을 일으키지 않는다. 반복 자체가 멈추면 readiness가 실패한다. `livenessEnabled`는 기본 false이며 활성화 전 가장 긴 정상 반복 시간을 측정하고 `livenessMaxAgeSeconds`(기본 300)를 충분히 크게 설정한다. source 갱신 스레드나 outbox 성공률은 이 파일 probe 범위가 아니므로 별도 backlog/갱신 지표로 확인한다. startup은 5초 간격 60회, liveness를 켠 경우 30초 간격 3회 실패 후 재시작한다.

## 자유 Python 활성화 전 CNI 인수

NetworkPolicy 선언만으로 실제 격리가 증명되지는 않는다. `tools/python_isolation_smoke.py`는 동일 namespace/image/runtime의 control Job과 `prism-python-preparation: "true"` 레이블을 가진 executor Job을 비교한다. 운영자가 준비한 내부·외부의 **실제로 연결 가능한 숫자 IP:port** 두 곳을 지정한다. DNS는 검사하지 않으며 인증 정보나 요청 본문은 보내지 않고 TCP 연결만 시도한다. 주소는 조직에서 승인한 시험용 서비스로 선택한다. 아래 IP는 문서 예시이며 실제 인수 주소로 반드시 바꾼다.

```bash
# 기본 동작은 JSON manifest 출력이며 클러스터를 변경하지 않는다.
python tools/python_isolation_smoke.py --namespace prism \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  > /secure-reports/python-isolation-jobs.json
# 설치와 같은 image/runtimeClass/imagePullSecret를 설정하고 명시한 context에서만 실행.
python tools/python_isolation_smoke.py --namespace prism --context APPROVED_CONTEXT \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  --execute > /secure-reports/python-isolation-result.json
```

필요하면 `--runtime-class NAME`, `--image-pull-secret NAME`을 설치와 일치시킨다. `--execute`만 고유 이름의 Job 2개를 생성·조회·삭제하며 서비스, NetworkPolicy, Secret은 수정하지 않는다. 중단/정리 실패 시 `prism-isolation-smoke` 레이블의 해당 Job만 확인한다. Job TTL은 600초이며 TTL 컨트롤러 가동은 운영 전제다.

exit 0은 control이 두 곳 모두 연결되고 executor는 둘 다 차단된 경우다. exit 1은 executor 연결 성공, exit 2는 control 연결 실패·스케줄링/이미지/권한 문제 등 **격리를 판단할 수 없는 상태**다. 실패/미검증 상태에서는 비신뢰 사용자 자유 Python을 활성화하지 않는다. namespace 전체 deny 정책 때문에 control도 차단되면 격리 성공으로 처리하지 말고 운영 시험 계획에 맞는 연결 가능한 control을 준비한다. 테스트를 위해 운영 deny 정책을 해제하지 않는다.

이 결과는 두 TCP 경로만 검증한다. ingress, DNS, 다른 목적지, 다른 Pod label의 조합, 실제 작업의 입력 PVC subPath 범위·출력 전달, 정책 변경 이후 상태를 보장하지 않는다. 실제 executor 작업의 파일 경계/SA token 미탑재와 함께 검증하고 CNI·NetworkPolicy·runtime·이미지가 바뀌면 다시 실행한다. 현재 개발 환경에서는 manifest/판정 계약 테스트만 수행했으며 실제 운영 CNI 통과를 주장하지 않는다.

## 배포 및 상태 확인

이미지 빌드·push, namespace/Secret·DB·버킷·OIDC 준비 후 아래를 실행한다. 명령의 release `analytics`, namespace `prism`은 예제 values와 일치한다. chart가 Secret/DB/버킷을 자동 생성하지 않는다.

```bash
helm lint deploy/helm/prism -f /secure/path/prism-values.yaml
helm template analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml > /tmp/prism-rendered.yaml
helm upgrade --install analytics deploy/helm/prism -n prism \
  -f /secure/path/prism-values.yaml --wait --timeout 10m
helm status analytics -n prism
kubectl -n prism get deployment,pod,service,job,cronjob
kubectl -n prism rollout status deployment/analytics-prism-api --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-worker-interactive --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-worker-batch --timeout=5m
kubectl -n prism rollout status deployment/analytics-prism-dispatcher --timeout=5m
```

DB readiness는 `app.cluster.db.migration_registry()`에 등록한 모든 migration을 확인한다. 누락 목록은 같은 실행 환경에서 `python -c "from app.cluster.db import migration_status; print(migration_status())"`로 조회할 수 있다. 새 migration은 registry에 한 번만 등록하며, 이전 버전의 marker 일부만 있는 상태를 정상으로 처리하지 않는다.

migration hook는 `pre-install,pre-upgrade`, weight -5이며 ConfigMap/앱 Deployment보다 먼저 실행된다. hook가 읽는 환경은 runtime Secret뿐이다. 실행 한도 300초, 재시도 `backoffLimit: 3`이며 성공 Job은 삭제된다. 성공한 설치 뒤 migration Job이 없는 것은 정상이다. 실패하면 다음 명령으로 남아 있는 Job과 로그를 확인한다. 로그에 비밀 값이 포함되었는지 확인한 뒤 공유한다.

```bash
kubectl -n prism describe job analytics-prism-migrate
kubectl -n prism logs job/analytics-prism-migrate --all-containers=true
```

| 상태 신호 | 실제 검사 범위와 한계 |
| --- | --- |
| API startup/liveness `/api/health` | 프로세스 응답. DB/S3/Rabbit/worker를 검사하지 않음 |
| API readiness `/api/ready` | 등록된 전체 필수 DB migration과 base schema, S3 bucket 접근. 부분 migration은 실패. broker 연결이나 작업 완료는 별도 확인 |
| worker startup/readiness | Celery가 consumer를 시작한 뒤 쓰는 `.worker-ready` 파일 존재. 현재 broker 연결 상태를 계속 검사하는 probe는 아님 |
| dispatcher startup/readiness | 마지막 주 반복 완료의 로컬 heartbeat를 검사(기본 최대 120초). broker/DB 오류도 재시도 반복이 진행하면 healthy이며 실제 outbox 소비 성공을 보장하지 않음. liveness는 기본 꺼짐 |
| maintenance | CronJob을 켜면 `--apply`로 실제 삭제 실행. 최초 인수 전에는 꺼 둠 |

API Service는 `analytics-prism:80`이다. `kubectl -n prism port-forward service/analytics-prism 8000:80` 후 다른 터미널에서 `curl --fail http://127.0.0.1:8000/api/health`, `curl --fail http://127.0.0.1:8000/api/ready`로 내부 응답을 확인한다. 최종 인수는 외부 HTTPS/OIDC 경로에서 로그인하고 실제 업로드 → query/chart → export 작업을 끝까지 완료해야 한다.

## 인수 검사

실제 도메인·계정·원본 데이터·제공업체별로 실행 결과를 기록한다. 소량 시험 후 대표 부하로 확장한다.

| 검사 | 통과 기준 |
| --- | --- |
| 기본 상태 | `/api/health`, `/api/ready` 정상; API·worker·dispatcher·migration 정상 |
| 로그인/권한 | 잘못된 JWT 거부; 서로 다른 workspace 데이터 격리; 초기 관리자와 일반 계정 역할 확인 |
| 영속성 | 업로드 → 차트 → 대시보드 저장 후 API/worker 재시작에도 유지 |
| 데이터 연결 | 선택 원본마다 인증·허용 목록·소량 import·타입·timeout·거부 동작 확인 |
| 작업 복구 | 시험 worker 종료 후 lease 복구, 결과 중복 공개 방지, outbox 적체 회복 |
| SQL 예약 | 빌드 상태·실패 시 이전 버전 유지·성공 시 차트 갱신 확인 |
| Python 선택 시 | Job 실행·RWX 접근·timeout·네트워크 격리·출력 크기 제한 확인 |
| AI 선택 시 | 실제 제공업체 텍스트 도구 호출, 권한 재검사, 비용/호출 제한 확인 |
| 메일 선택 시 | 승인한 시험 수신자에게 캡처·발송·이력·시간대 확인 |
| 복구 | 별도 DB/버킷에 백업 복원 후 대표 데이터·보드·암호화 자격증명 확인 |
| 부하 | 대표 컬럼 수/Join/그룹 수/동시 사용자에서 p95·메모리·scratch·큐 대기 측정 |

운영 Secret뿐 아니라 chart ConfigMap에 대응하는 `PRISM_PUBLIC_ORIGIN`, `PRISM_JWT_ISSUER`, `PRISM_JWT_AUDIENCE`, `PRISM_JWKS_URL`, `PRISM_S3_BUCKET`, `PRISM_S3_ENDPOINT`, `AWS_DEFAULT_REGION` 등의 환경변수도 안전하게 로드한 관리 호스트에서:

```bash
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py --live
```

offline 검사는 설정을 검사하며 네트워크 항목은 `blocked`로 남긴다. live 검사는 실제 DB/JWKS/S3 등의 읽기 접근과 필요한 속성을 확인한다. PostgreSQL은 `sslmode=verify-full`, broker는 `amqps`, HTTP endpoint는 HTTPS를 요구한다. 현재 preflight의 broker 검사는 URL scheme 확인이며 AMQP 인증·queue publish/consume 성공을 검증하지 않는다. 통과가 전체 보안·성능·외부 드라이버 호환성을 인증하는 것은 아니다. 자격증명이 포함된 환경변수나 Secret YAML을 장애 티켓에 붙이지 않는다.

## 모니터링 설치

이미 사용하는 관측 플랫폼이 있으면 재사용한다. 자체 Prometheus/Grafana 예:

```bash
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --version 92.17.1 -n monitoring --create-namespace \
  -f /secure/path/monitoring-values.yaml --wait --timeout 10m
```

`monitoring-values.yaml`에는 해당 차트 버전의 공식 values를 기준으로 Prometheus/Grafana 영속 PVC, 저장 용량·보존 기간, 관리자 Secret, 인증 프록시, Alertmanager 수신 경로를 설정한다. 기본 임시 디스크 구성만으로 장기 관측을 운영하지 않는다. 앱 설치 자체가 Grafana 외부 공개나 알림 수신자를 자동 구성하지 않는다.

Prism의 다음 명령은 **Prometheus 텍스트를 출력하는 CLI**이며 웹 `/metrics` endpoint가 아니다:

```bash
PYTHONPATH=backend .venv/bin/python -m app.cluster.metrics --prometheus
```

이를 관리 호스트의 node_exporter textfile collector 또는 별도 인증된 exporter로 수집한다. textfile collector를 쓰는 경우 collector의 실제 디렉터리에 임시 파일로 출력 후 원자적으로 교체하고 실패를 감시한다. 예:

```bash
set -e
PYTHONPATH=backend .venv/bin/python -m app.cluster.metrics --prometheus \
  > /var/lib/node_exporter/textfile_collector/prism.prom.tmp
mv /var/lib/node_exporter/textfile_collector/prism.prom.tmp \
  /var/lib/node_exporter/textfile_collector/prism.prom
```

명령 실행 계정에 DB 접근과 해당 디렉터리 쓰기 권한을 부여한다. 1분 주기 timer/cron으로 실행하고 파일의 마지막 갱신 시각도 알림으로 감시한다. 이 adapter는 chart가 자동 배포하지 않는다. `/api/cluster/metrics`는 인증된 workspace 범위 조회이므로 전역 scrape endpoint와 혼동하지 않는다.

핵심 알림은 queue oldest age·outbox age·lease 만료·작업 실패율·DB 연결/지연·RabbitMQ 메모리/디스크·S3 오류·worker OOM·scratch 사용률·예약 실패·백업 누락이다. stdout은 기존 Fluent Bit/OTel/Loki 등의 수집기로 모으고 토큰/DSN/요청 본문을 수집 대상에 추가하지 않는다. 앱 이력 보존과 로그 플랫폼 보존은 별도로 설정한다.

## 백업과 복구

백업 대상은 **PostgreSQL + S3 객체 + 서명/암호화 키 + 연결/인증/values 설정**이다. DB만 복원하면 파일이나 암호화된 API 키를 복구하지 못할 수 있다. 원본 DB/S3와 IdP의 백업도 해당 운영자가 별도로 책임진다.

1. 신규 접수/스케줄을 중단하고 실행 작업을 종료 또는 drain한다.
2. API·worker·dispatcher와 maintenance, 외부 direct upload 쓰기를 모두 정지한다. HPA/KEDA가 자동 복구하지 않도록 먼저 일시 중지한다.
3. 충분한 디스크와 PostgreSQL 서버 버전에 맞는 `pg_dump`/`pg_restore`가 있는 관리 호스트에서 실행한다.

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py backup \
  /secure/backups/prism-YYYYMMDD --quiesced
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py verify \
  /secure/backups/prism-YYYYMMDD
```

`--quiesced`는 운영자가 쓰기 정지를 완료했다는 확인이며 도구가 자동으로 Pod를 정지시키는 옵션이 아니다. 버킷 전체를 복사하므로 크기·복구 시간·egress 비용을 산정한다. 완료 후 원래 replicas/autoscaler/schedule 설정으로 복구하고 readiness·작업 접수를 확인한다.

복구는 **새로운 빈 DB와 빈 대상 버킷**의 환경변수를 로드해 실행한다:

```bash
PYTHONPATH=backend .venv/bin/python tools/backup_restore.py restore \
  /secure/backups/prism-YYYYMMDD --confirm-empty-target
```

복원과 검증 시간을 함께 측정하려면 같은 빈 대상에서 `restore` 대신 `rehearse ... --confirm-empty-target`를 사용한다. 복원 후에는 `validate ...`로 다시 검사할 수 있다. 모델 서명·저장 자격증명 검증을 위해 원래 키가 필요하다. 모든 CLI 동작은 기본적으로 백업의 형제 `.prism-recovery-records`에 단계 시간과 마지막 성공/실패 기록을 남기며 `--record-directory`로 보호된 기록 위치를 지정한다. 개별 기록은 기본 최근 100개이고 `--record-limit`으로 변경한다. DB/객체/키 검증 통과가 실제 사용자 권한·모델 추론·운영 RPO/RTO 승인을 뜻하지 않는다. 상세 판정과 제한은 [복원 리허설](../operations/README.md#복원-리허설검증-기록)을 따른다. 온라인/PITR 방식이 아니며 writer 중지 계약은 유지한다.

복구한 DB와 일치하는 signing key·connector/AI/SMTP encryption key를 공급한 뒤 별도 검증 환경에서 먼저 실행한다. 대상 DB/버킷 설정을 확인하지 않고 운영 환경변수를 그대로 사용하지 않는다. 앱 재설치·Helm rollback은 데이터 복구를 대신하지 않는다.

## 보존과 정리

관리자 화면에서 수행 이력·감사 이력·휴지통·최근 변경 N건 정책을 결정한다. 기본값과 영향을 [보존 정책](../operations/retention-reporting.md)에서 확인한다. 이 설치 가이드의 values는 초기 검토를 위해 maintenance를 꺼 두었으므로 정책 승인·백업 후 `maintenance.enabled: true`로 켠다. 로그/자산 정책 scheduler와 S3 파일 GC는 각각 역할이 있다.

정리 예외·backlog를 관측하고 S3 noncurrent version, DB WAL, 수집 로그, 백업 자체의 만료도 별도로 설정한다. 현재 참조되는 S3 파일에 일괄 TTL을 적용하지 않는다. 보존 기간 단축으로 영구 삭제된 이력은 UI에서 되살릴 수 없다.

## 업그레이드

API·worker·dispatcher와 프런트엔드는 같은 릴리스의 이미지로 갱신합니다. 새 좌표 전처리가 포함된 저장 모델은 JSON 아티팩트 v2이며 기존 v1은 계속 읽습니다. 새 시나리오도 버전이 있는 종류 봉투를 사용합니다. 구버전 소비자는 새 상태를 지원 불가로 처리하므로, 업데이트가 끝나기 전에 새 분석·모델 생성을 재개하지 않습니다. 이 변경은 추가 DB 마이그레이션·인프라를 요구하지 않습니다. [수치·저장 계약](../development/README.md#차트분석의-수치저장-계약)과 실제 릴리스별 인수 결과를 확인합니다.

1. 변경 사항·migration·의존 드라이버 변경을 검토하고 staging에서 같은 데이터 형태로 검증한다.
2. 복구 가능한 백업과 현재 이미지/values/Secret 버전을 확보한다.
3. 새 commit 태그 이미지를 빌드·push하고 `helm template`/`helm lint`를 실행한다.
4. 위 설치 명령에서 새 `image.tag`를 적용해 `helm upgrade --install ... --wait`를 실행한다. migration hook 성공 후 네 Deployment rollout을 확인한다. `--atomic`은 Kubernetes release 복구를 도울 뿐 이미 반영된 DB migration을 취소하지 않는다.
5. 로그인·데이터 조회·대시보드·작업·예약 기능을 확인한다.

DB migration은 이미지 rollback으로 되돌아가지 않는다. 이전 이미지와 새 schema가 호환되는지 확인하고, 비호환이면 백업 복원 또는 검증된 전진 수정 절차를 사용한다. Secret 교체는 앱 restart와 필요 시 저장된 자격증명 재암호화/재등록을 동반한다. ConfigMap은 checksum annotation으로 rollout되지만 기존 Secret 변경은 자동 rollout을 일으키지 않는다.

```bash
helm history analytics -n prism
# 이전 이미지가 현재 schema를 읽을 수 있다고 검증한 revision만 선택한다.
helm rollback analytics APPROVED_REVISION -n prism --wait --timeout 10m
# Secret만 변경한 경우 네 Deployment의 envFrom을 새로 로드한다.
kubectl -n prism rollout restart deployment -l app.kubernetes.io/instance=analytics
```

chart에는 `pre-rollback`/`post-rollback` migration hook이 없다. rollback 후에도 현재 DB schema와 객체 파일은 그대로다. rollback이 외부 Secret 버전까지 되돌리는 것도 아니다. 서명/암호화 키를 임의 재생성하면 기존 모델 검증·저장 자격증명 복호화가 실패하므로 백업한 동일 키를 복원한다. worker 종료 유예는 `runtime.taskTimeLimit + 60`초(기본 3660초)이므로 장기 작업 drain과 Helm timeout을 함께 계획한다.

## 증상별 확인

| 증상 | 먼저 확인할 항목 |
| --- | --- |
| 로그인 반복·401 | issuer/audience, ID/access token 전달 방식, workspace claim, proxy cookie domain/Secure, 서버 시간 |
| 설치 migration 실패 | Secret 사전 생성, DB URL·DNS·TLS·권한, image pull, hook Job 로그 |
| 업로드 413·중단 | 앱 한도, Ingress body/timeout, direct upload CORS/public endpoint, 디스크 |
| 작업이 대기만 함 | dispatcher, outbox, Rabbit vhost/권한, worker queue 이름, workspace admission |
| 507·OOMKilled·Evicted | 전체 객체 cacheBytes와 별도 range cache, worker 메모리/spill/scratch limit, 노드 ephemeral 여유, 단일 작업 크기 |
| Python Pod Pending | RWX StorageClass/PVC, UID 권한, image pull, RuntimeClass, 리소스 쿼터 |
| Python 외부 요청 실패 | 기본 네트워크 차단 동작; 필요한 패키지는 executor 이미지에 포함 |
| 외부 연결 목록 없음 | 현재 workspace, 설정 → 데이터 연결의 등록/활성화·허용 대상, API/worker의 동일 connector 암호화 키, rollout 완료 |
| SFTP 접속 거절 | host fingerprint·known_hosts 파일 마운트·계정·허용 루트 |
| AI/SMTP 암호 해독 실패 | 모든 Pod의 동일 Fernet 키, 복원 당시 키, 키 변경 여부 |
| 보고서 실패 | Chromium 경로·글꼴·worker 자원, SMTP TLS/auth, 자산 권한·저장된 이미지 |
| HPA unknown / KEDA 실패 | Metrics Server, KEDA CRD/operator, broker 접근, scaler 권한 |

## 설치 산출물 보관

운영 인계에는 실제 서비스 버전, values, 비밀이 없는 연결 목록, Secret 저장 위치/담당자, DNS/TLS, 용량과 알림 임계치, 백업·복구 결과, 선택 기능별 인수 결과를 남긴다. 비밀번호·토큰·개인 데이터는 문서에 복사하지 않는다. 전체 해체 시 Helm release 삭제와 DB/PVC/S3 삭제를 분리하고, 보존 데이터의 최종 백업과 삭제 범위를 확인한다.

## 스케줄러 진행 지표와 짧은 GC 트랜잭션

최신 이미지의 기존 PostgreSQL migration 경로가 `prism_component_progress`를 생성합니다. API·worker·dispatcher는 같은 버전으로 갱신합니다. 추가 외부 서비스는 필요하지 않습니다.

운영자 전용 전역 metrics CLI에서 `source_scheduler_success_age_seconds`, `source_scheduler_stale`, `source_scheduler_stalled_replicas`를 확인합니다. 일반 사용자의 워크스페이스 상태 응답에는 전역 진행 정보를 포함하지 않습니다. 기본 성공 지연 경보 기준은 60초이며 dispatcher 환경의 `PRISM_ALERT_SOURCE_SCHEDULER_SECONDS`로 조정합니다. 전역 metrics를 실행하는 환경에도 같은 값을 지정하세요. 다른 replica가 정상이어도 멈춘 replica 수를 별도로 볼 수 있습니다. dispatcher 프로세스가 살아 있다는 사실만으로 원천 스케줄러 정상 여부를 판단하지 않습니다.

GC의 적용은 객체마다 기존 참조 채택 잠금을 재취득하고 최신 참조·활성 공간·객체 ETag/버전을 확인합니다. 객체 저장소 호출은 connect/read timeout 각 1초와 재시도 0회이며, 객체별 DB 스캔에 짧은 예산을 둡니다. 큰 카탈로그에서는 보류 또는 timeout 종료될 수 있습니다. `deferred`와 `max_lock_seconds`를 확인하세요. 엄밀한 5초 SLA는 아니며 전체 객체 목록 수집 비용도 남습니다. 기존 dry-run·grace·백업 및 운영 점검 절차는 유지합니다. 상세 변경은 [구현 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/service-improvements-d854190.md)을 참고하세요.
