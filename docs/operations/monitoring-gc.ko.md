# 운영 지표와 저장소 정리

[English](monitoring-gc.md) · 한국어

운영 중인 클러스터의 작업량, 실패율, 저장소 사용량을 확인할 때 사용합니다. [운영 가이드](README.ko.md)

## 관측과 알림

화면 조작·조회·분석 완료는 [응답 시간 목표와 측정](response-time.md)에 따라 따로 측정합니다. 일상적인 탐색은 3초 안에 유용한 결과를 보여주는 것을 목표로 하고, 장기 분석은 대기·실행 상태와 완료 시간을 구분합니다.

클러스터의 활성 워크스페이스 구성원이 호출하는 `GET /api/operations`는 현재 서명된 workspace의 작업 상태 수, 가장 오래 기다리는 작업·outbox 시간, 만료 lease, 최근 한 시간 실패 건수와 임계 알림을 반환한다. 다른 workspace의 수치·ID와 서버 디스크는 반환하지 않는다. 상세 실행 용량과 관리자 운영 정보는 워크스페이스 관리자에게만 제공한다.

운영자만 실행하는 CLI는 전체 서비스 수치와 로컬 디스크 사용률을 제공한다.

```bash
python -m app.cluster.metrics
python -m app.cluster.metrics --prometheus > /monitored-textfile/prism.prom
```

textfile 출력은 node exporter의 textfile collector 등 운영 환경의 수집기로 연결한다. 실제 설치 시 임시 파일에 쓴 뒤 rename하여 원자적으로 게시하고, 스케줄러 실행 실패와 지표 파일의 갱신 지연도 경보로 삼는다. 위 명령은 알림을 Slack/email로 전송하지 않는다.

기본 경보는 queued age 300초, pending outbox age 60초, expired lease 1건, 최근 한 시간 실패 5건, 로컬 disk 사용률 85%다. `PRISM_ALERT_QUEUE_SECONDS`, `PRISM_ALERT_OUTBOX_SECONDS`, `PRISM_ALERT_EXPIRED_LEASES`, `PRISM_ALERT_FAILED_JOBS`, `PRISM_ALERT_DISK_RATIO`로 조절한다. 이 값은 초기 운영 임계값이며 합의된 사용자 응답시간 SLA를 의미하지 않는다. queued/outbox age 증가 시 worker 용량과 broker 접근을, expired lease 증가 시 worker·DB 연결을, disk 경보 시 cache/spill/오래된 작업 디렉터리를 확인한다.

## 객체 GC와 보존

기본 실행은 삭제하지 않는다.

```bash
python -m app.cluster.maintenance --workspace team-id
python -m app.cluster.maintenance --workspace team-id --apply --grace-hours 24 --limit 100
```

`--workspace`는 객체 수집 범위에만 적용한다. outbox 보존은 전역이며 `--outbox-days` 기본값은 7일이다. `--apply`가 없으면 객체와 outbox 모두 후보 수만 보고한다.

객체 삭제 기준은 다음을 모두 만족해야 한다.

- `workspaces/<hash>/data|uploads|exports|models/`의 현재 객체이며 기본 24시간 이상 경과. grace는 최소 한 시간이다.
- 모든 `prism_*` 테이블 JSON에서 객체 key 참조가 발견되지 않는다. 데이터셋, 분석 결과, 모델, 공유 보드 의존 참조, 캐시와 업로드 세션 등 신규 테이블도 재귀 수집한다.
- workspace에 queued/running job 또는 open upload 세션이 없다. open 세션은 만료 시각이 지났어도 명시 abort/expire 처리 전까지 보호한다.
- apply 시 metadata write lock 하에서 참조를 다시 확인하고 S3 ETag·나이를 재확인한다. writer/migration이 잠금을 획득하지 못하면 명령은 실패하며 삭제를 시작하지 않는다.

`inbox/`는 운영자 소유 원본이므로 이 명령은 삭제하지 않는다. 현재 객체만 수집하며 S3의 과거 version·delete marker와 미완료 multipart는 이 명령에서 삭제하지 않는다. version 보존과 abort-incomplete-multipart lifecycle은 S3 정책으로 별도 구성한다. direct upload 만료 처리는 `uploads.expire_sessions`의 dry-run을 먼저 검토한다.

명령은 최대 100개(설정 최대 1,000개) 삭제 동안 metadata 쓰기를 잠시 막는다. maintenance window에서 작은 batch로 실행하고 JSON 보고서를 보관한다. DB job·dataset·analysis/model row는 자동 삭제하지 않는다. 따라서 현재 보존 정책은 **미참조 객체와 오래된 delivered outbox 정리**이며, 사용자 데이터의 TTL 삭제 정책은 별도 제품 정책으로 승인해야 한다. 장애로 남은 scratch 디렉터리도 이 객체 명령의 범위 밖이다.

## 자산·작업 이력 정리의 배치 진행

휴지통과 완료된 작업 이력의 자동 정리는 workspace별 DB 커서로 검사 위치를 보존합니다. 참조 때문에 삭제할 수 없는 자산이나 저장된 인사이트가 한 배치를 채워도 다음 실행은 이후 후보를 검사합니다. 끝에 도달하면 처음부터 다시 검사하므로 참조가 해제된 항목도 이후 정리됩니다. 각 트랜잭션은 설정된 후보 수만 검사하며, dry-run은 커서를 변경하지 않습니다. 작업 이력의 검사 배치가 가득 차면 삭제 건수가 0이어도 후속 정리를 예약합니다.

## AI 작업 원장의 운영 집계

cluster의 `GET /api/operations`와 운영자 metrics CLI에 영속 AI 작업의 다음 집계가 포함된다. API는 현재 workspace만 조회하며 CLI와 Helm 내부 수집기가 전체를 집계한다.

- `agent_runs`: 상태별 보관 작업 수. Prometheus에서는 `prism_agent_runs{status="running"}`처럼 정해진 상태만 label로 사용한다. 사용자·workspace·모델·run ID와 질문 원문은 label에 넣지 않는다.
- `agent_retained_calls`, `agent_retained_reserved_tokens`: 현재 보관 중인 작업의 모델 호출 수와 **예약/추정 토큰 예산** 합계. 제공자의 실청구 토큰·금액이나 누적 counter가 아니며 보존 정리 후 감소할 수 있다.
- `agent_max_phase`: 보관된 작업의 최대 진행 단계.
- `agent_oldest_active_update_seconds`: queued/submitting/running/waiting_jobs 작업의 가장 오래된 갱신 경과 시간. 사용자 답변 대기·검토 대기·paused는 실행 정체로 계산하지 않는다.

이 집계는 상태 관측의 기본값이다. run/job 연결과 기존 worker queue/execute 측정치를 함께 봐야 원인을 구분할 수 있으며, 하나의 경과 시간만으로 작업을 실패 처리하지 않는다. CLI textfile과 Helm 내부 수집기로 운영 지표를 수집할 수 있다. [넓은 데이터 HTTP 기준선](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/http-wide-baseline.md)은 실제 요청·worker 대기·연산·응답 바이트와 메모리 측정의 재현 방법을 제공한다.

### 작업 종류별 접수 예산과 사용자 한도

작업 수 제한에 더해 작업 종류별 크레딧을 사용한다. 미리보기/Agent/차트·표 조회는 1, 일반 분석·예측 등은 2, join·pivot·전처리·수집·갱신은 4다. 데이터 스캔 없이 결정하는 운영 기준이며 **예상 RSS나 메모리 상한이 아니다**. Pod·executor 메모리 제한과 실제 부하 측정이 별도로 필요하다. 기존 버전별 컬럼 통계 캐시를 재사용하며 이 변경은 프로파일을 표본으로 대체하지 않는다.

- local: 일반 작업 2스레드·대기 포함 8슬롯을 유지하고 미리보기 1스레드·4슬롯을 분리한다. `PRISM_LOCAL_BATCH_UNITS=16`, `PRISM_LOCAL_PREVIEW_UNITS=4`는 대기와 실행 중 예약 합계이며 `PRISM_LOCAL_OWNER_MAX_JOBS=6`은 사용자·lane별 접수 상한이다. local은 API 1프로세스용이다. 차트·표의 기존 동기 조회 경로 전체를 비동기로 바꾸지는 않는다.
- cluster: 기존 interactive/batch 큐와 워크스페이스 순환 배분을 유지한다. `PRISM_WORKSPACE_INTERACTIVE_UNITS=8`, `PRISM_WORKSPACE_BATCH_UNITS=8`이 활성 lease 및 dispatch 예약의 작업 크레딧을 제한한다. `PRISM_ACTOR_RUNNING_PER_LANE=2`, `PRISM_ACTOR_MAX_JOBS=10`으로 한 사용자의 실행·접수 독점을 제한한다. 기존 `PRISM_WORKSPACE_RUNNING_*`·전체/공간 작업 수 제한도 동시에 적용된다. 워크스페이스 한도이며 전체 Pod 메모리 예산으로 해석하지 않는다.
- 실제 접수 전 포화는 429 또는 명시된 `queue_capacity` 503으로 제한 재시도한다. 단일 작업 크레딧이 설정된 한도를 넘으면 422로 설정 수정을 안내한다. 이미 생성된 작업의 실행 시작 실패는 재접수 가능 오류로 표시하지 않는다. Agent의 멱등 재조회는 기존 결과를 먼저 반환한다.
- 설정 → 운영 상태 → **Execution capacity**에서 적용 범위·사용 중 크레딧·한도를 조회한다. local은 프로세스 전체 예약, cluster는 현재 공간의 실행 중 lease와 전달 예약 집계다. 배포 운영자는 배포 설정으로 한도를 조정하고 동일 workload의 대기·실패율·RSS를 다시 확인한다.

사용자별 상한은 한 사용자가 사용할 수 있는 양을 제한하는 기능이다. 선점형 CPU 공정 스케줄링이나 모든 작업의 대기시간 보장은 제공하지 않는다. 미리보기에도 원천 조회가 포함될 수 있으므로 별도 lane이라고 항상 가벼운 작업은 아니다.

접수 뒤 배포 크레딧을 낮춰 단일 작업도 실행할 수 없게 되면 해당 작업은 삭제하지 않고 대기 상태로 보존한다. 운영 상태에 차단 작업 수를 표시하고 작업 오류 설명에 한도 복원 또는 취소를 안내한다. 예산을 복원하면 기존 작업을 실행하며 실제 claim에서 이전 대기 사유를 지운다.

## Helm 내부 수집기

`metrics.enabled`를 켜면 전용 ClusterIP Pod가 9464 포트의 HTTPS `/metrics`에서 전체 작업·스케줄러·Agent 지표를 제공한다. 공개 ingress는 API Service로 연결되며 공개 `/metrics` 조회는 404를 반환한다. 이 수집기는 Pod의 임시 디스크를 집계하지 않으므로 API·worker 디스크 사용률은 인프라 수집기 또는 기존 CLI로 측정한다.

1. `metrics.databaseSecret`의 `PRISM_DATABASE_URL`에 `prism_jobs`, `prism_outbox`, `prism_agent_runs`, `prism_component_progress`를 읽을 수 있는 전용 역할을 설정한다.
2. `metrics.tokenSecret`의 `token`에 공백 없는 32자 이상의 ASCII 토큰을 설정한다. `metrics.tlsSecret`은 `tls.crt`와 `tls.key`를 제공한다. 수집기의 `ca.crt`는 `metrics.serviceMonitor.caSecret`으로 지정한 별도 Secret에 둔다. 인증서 이름은 `<release>-prism-metrics.<namespace>.svc`를 포함해야 한다. 토큰이나 인증서를 교체한 뒤 수집기 Pod를 다시 시작한다.
3. `metrics.prometheusNamespace`와 `metrics.prometheusPodLabels`로 수집 Pod를 지정하고 CNI가 NetworkPolicy를 적용하는지 확인한다.
4. Prometheus Operator CRD를 설치한 다음 `metrics.serviceMonitor.enabled`와 `metrics.rules.enabled`를 켠다. Prometheus가 Prism 네임스페이스의 리소스와 지정한 label을 선택하도록 구성한다. 별도 수집기를 사용하면 규칙과 대시보드가 찾을 수 있도록 `prism_cluster`에 `<namespace>/<release>`를 지정한다.
5. `metrics.dashboard.enabled`를 켜서 Grafana 구성용 ConfigMap을 만들거나 JSON을 가져온 뒤 Prometheus 데이터 소스를 선택한다. 정상 응답, 토큰 없는 요청의 401, 공개 경로의 404를 각각 확인한다.

수집기 replica는 하나이며 집계는 release와 상태별 최대값을 사용한다. 동일 데이터를 여러 번 스크랩해도 작업 건수를 합산하지 않는다. 90초보다 오래된 스크랩은 만료로 보고 유효한 스크랩이 2분간 없으면 알린다. 경보는 소스 스케줄러 갱신도 확인한다. `metrics.rules`에서 대기, outbox, lease와 작업 실패 임계값을 조절한다. ServiceMonitor와 규칙을 각각 끄거나 `metrics.enabled=false`로 내부 수집기 전체를 제거할 수 있다.
