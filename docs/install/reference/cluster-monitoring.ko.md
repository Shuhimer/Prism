# 배포 상태 점검과 모니터링

[English](cluster-monitoring.md) · 한국어

[설치 목차](../README.ko.md) · [운영 인수](../06-operations.ko.md)

설치 직후에는 네 Deployment의 상태부터 확인합니다. 운영 중에는 큐와 스케줄러 지표를 함께 확인하세요.

## 배포 및 상태 확인

설치가 끝나면 대상 네임스페이스에서 아래 명령을 실행합니다. 예제는 릴리스 이름 `analytics`와 네임스페이스 `prism`을 사용합니다.

```bash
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

## 스케줄러 진행 지표와 짧은 GC 트랜잭션

최신 이미지의 기존 PostgreSQL migration 경로가 `prism_component_progress`를 생성합니다. API·worker·dispatcher는 같은 버전으로 갱신합니다. 추가 외부 서비스는 필요하지 않습니다.

운영자 전용 전역 metrics CLI에서 `source_scheduler_success_age_seconds`, `source_scheduler_stale`, `source_scheduler_stalled_replicas`를 확인합니다. 일반 사용자의 워크스페이스 상태 응답에는 전역 진행 정보를 포함하지 않습니다. 기본 성공 지연 경보 기준은 60초이며 dispatcher 환경의 `PRISM_ALERT_SOURCE_SCHEDULER_SECONDS`로 조정합니다. 전역 metrics를 실행하는 환경에도 같은 값을 지정하세요. 다른 replica가 정상이어도 멈춘 replica 수를 별도로 볼 수 있습니다. dispatcher 프로세스가 살아 있다는 사실만으로 원천 스케줄러 정상 여부를 판단하지 않습니다.

GC의 적용은 객체마다 기존 참조 채택 잠금을 재취득하고 최신 참조·활성 공간·객체 ETag/버전을 확인합니다. 객체 저장소 호출은 connect/read timeout 각 1초와 재시도 0회이며, 객체별 DB 스캔에 짧은 예산을 둡니다. 큰 카탈로그에서는 보류 또는 timeout 종료될 수 있습니다. `deferred`와 `max_lock_seconds`를 확인하세요. 엄밀한 5초 SLA는 아니며 전체 객체 목록 수집 비용도 남습니다. 기존 dry-run·grace·백업 및 운영 점검 절차는 유지합니다. 상세 변경은 [구현 검증](https://github.com/Shuhimer/prism/blob/master/docs/validation/service-improvements-d854190.md)을 참고하세요.
