# 6. 운영 인수·업그레이드·복구

[설치 목차](README.md) · 상세 CLI 계약: [운영 문서](../operations/README.md)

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

offline 검사는 설정을, live 검사는 실제 DB/JWKS/S3 등의 읽기 접근과 필요한 속성을 확인한다. 통과가 전체 보안·성능·외부 드라이버 호환성을 인증하는 것은 아니다. 자격증명이 포함된 환경변수나 Secret YAML을 장애 티켓에 붙이지 않는다.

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

복구한 DB와 일치하는 signing key·AI/SMTP encryption key를 공급한 뒤 별도 검증 환경에서 먼저 실행한다. 대상 DB/버킷 설정을 확인하지 않고 운영 환경변수를 그대로 사용하지 않는다. 앱 재설치·Helm rollback은 데이터 복구를 대신하지 않는다.

## 보존과 정리

관리자 화면에서 수행 이력·감사 이력·휴지통·최근 변경 N건 정책을 결정한다. 기본값과 영향을 [보존 정책](../operations/retention-reporting.md)에서 확인한다. 이 설치 가이드의 values는 초기 검토를 위해 maintenance를 꺼 두었으므로 정책 승인·백업 후 `maintenance.enabled: true`로 켠다. 로그/자산 정책 scheduler와 S3 파일 GC는 각각 역할이 있다.

정리 예외·backlog를 관측하고 S3 noncurrent version, DB WAL, 수집 로그, 백업 자체의 만료도 별도로 설정한다. 현재 참조되는 S3 파일에 일괄 TTL을 적용하지 않는다. 보존 기간 단축으로 영구 삭제된 이력은 UI에서 되살릴 수 없다.

## 업그레이드

1. 변경 사항·migration·의존 드라이버 변경을 검토하고 staging에서 같은 데이터 형태로 검증한다.
2. 복구 가능한 백업과 현재 이미지/values/Secret 버전을 확보한다.
3. 새 commit 태그 이미지를 빌드·push하고 `helm template`/`helm lint`를 실행한다.
4. `helm upgrade --install ... --wait`로 migration hook 성공 후 rollout을 확인한다.
5. 로그인·데이터 조회·대시보드·작업·예약 기능을 확인한다.

DB migration은 이미지 rollback으로 되돌아가지 않는다. 이전 이미지와 새 schema가 호환되는지 확인하고, 비호환이면 백업 복원 또는 검증된 전진 수정 절차를 사용한다. Secret 교체는 앱 restart와 필요 시 저장된 자격증명 재암호화/재등록을 동반한다.

## 증상별 확인

| 증상 | 먼저 확인할 항목 |
| --- | --- |
| 로그인 반복·401 | issuer/audience, ID/access token 전달 방식, workspace claim, proxy cookie domain/Secure, 서버 시간 |
| 설치 migration 실패 | Secret 사전 생성, DB URL·DNS·TLS·권한, image pull, hook Job 로그 |
| 업로드 413·중단 | 앱 한도, Ingress body/timeout, direct upload CORS/public endpoint, 디스크 |
| 작업이 대기만 함 | dispatcher, outbox, Rabbit vhost/권한, worker queue 이름, workspace admission |
| 507·OOMKilled·Evicted | cacheBytes, worker 메모리/scratch limit, 노드 ephemeral 여유, 단일 작업 크기 |
| Python Pod Pending | RWX StorageClass/PVC, UID 권한, image pull, RuntimeClass, 리소스 쿼터 |
| Python 외부 요청 실패 | 기본 네트워크 차단 동작; 필요한 패키지는 executor 이미지에 포함 |
| 외부 연결 목록 없음 | alias JSON, workspaces, API/worker의 동일 Secret, rollout 완료 |
| SFTP 접속 거절 | host fingerprint·known_hosts 파일 마운트·계정·허용 루트 |
| AI/SMTP 암호 해독 실패 | 모든 Pod의 동일 Fernet 키, 복원 당시 키, 키 변경 여부 |
| 보고서 실패 | Chromium 경로·글꼴·worker 자원, SMTP TLS/auth, 자산 권한·저장된 이미지 |
| HPA unknown / KEDA 실패 | Metrics Server, KEDA CRD/operator, broker 접근, scaler 권한 |

## 설치 산출물 보관

운영 인계에는 실제 서비스 버전, values, 비밀이 없는 연결 목록, Secret 저장 위치/담당자, DNS/TLS, 용량과 알림 임계치, 백업·복구 결과, 선택 기능별 인수 결과를 남긴다. 비밀번호·토큰·개인 데이터는 문서에 복사하지 않는다. 전체 해체 시 Helm release 삭제와 DB/PVC/S3 삭제를 분리하고, 보존 데이터의 최종 백업과 삭제 범위를 확인한다.
