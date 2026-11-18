# 운영 수명주기와 복원 절차

이 문서는 저장소에서 실행할 수 있는 관리 명령과 로컬 검증 범위를 정의한다. 명령은 운영자 환경의 `PRISM_DATABASE_URL`·S3 설정을 사용한다. 자격증명 값이나 백업 파일을 Git에 넣지 않는다. 실제 운영의 IdP/IAM, HA, 알림 전달 채널과 RPO/RTO 승인은 별도 인수 사항이다.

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

## 백업

백업은 모든 writer를 중지한 창에서 실행한다. ingress 쓰기 차단, direct upload 완료/abort, queued/running job의 drain/cancel, API·dispatcher·worker 중지를 먼저 수행한다. 도구는 queued/running job과 open upload가 남으면 거절하고, metadata table write lock을 잡은 상태에서 PG dump와 S3 복사를 수행한다. 외부에서 S3 원본을 덮어쓰는 작업도 중지해야 한다.

```bash
python tools/backup_restore.py backup /secure-backups/prism-20261102 --quiesced
python tools/backup_restore.py verify /secure-backups/prism-20261102
```

PostgreSQL client `pg_dump`가 필요하다. 로컬 Docker 통합 시험에서는 `--pg-container prism-test-postgres`로 해당 컨테이너의 client를 사용할 수 있다. DB 비밀번호는 환경변수로 전달하고 명령 인자·manifest에 기록하지 않는다.

백업은 custom PG dump, `workspaces/` 현재 객체 사본, SHA-256·크기·원래 key/version, 서비스 메타데이터 테이블의 행 수·정규화 내용 해시를 포함한 manifest로 구성한다. 디렉터리 0700, 파일 0600으로 생성한다. 별도 저장소 암호화·접근권한·offsite 복제는 운영 시스템에서 설정한다. model signing key와 `PRISM_CONNECTOR_ENCRYPTION_KEY`(미설정 시 사용한 `PRISM_AI_ENCRYPTION_KEY`) 등 **환경 Secret은 백업 파일에 포함하지 않는다**. 관리자 연결 인증정보를 복구하려면 저장 당시의 암호화 키도 복원해야 한다. 로컬 모드의 자동 생성 키는 데이터 볼륨의 `.connector-key`이며 SQLite 메타데이터와 함께 백업한다. 안전한 별도 escrow와 key 복원 절차가 반드시 필요하다. 운영에서 secret 없이 모델 signature 검증을 통과했다고 주장하면 안 된다.

## 격리 복원

운영 주소를 새 빈 PostgreSQL database와 빈 S3 bucket으로 바꾼 전용 프로세스에서 실행한다. 원본 database 또는 원본 bucket으로의 복원과 비어 있지 않은 대상은 거절한다.

```bash
python tools/backup_restore.py restore /secure-backups/prism-20261102 --confirm-empty-target
```

도구는 먼저 모든 SHA/크기를 검증하고 S3 객체를 복원한 뒤 PostgreSQL을 복원한다. 새 bucket의 ETag/VersionId가 달라질 수 있으므로 JSON/JSONB와 저장 설정·run request/reply·자산 이력 등 JSON을 담는 지정된 TEXT 컬럼의 정확한 object descriptor를 새 값으로 갱신한다. 모델 artifact의 서명 대상 JSON은 임의 변경하지 않으며 모델이 dataset ID를 참조한다는 저장 계약을 유지한다. 백업은 운영자가 생성한 신뢰된 파일이어야 한다. 임의 외부 PG dump 실행은 지원하지 않는다.

복원 중 실패하면 대상은 부분 복원 상태일 수 있다. 서비스 트래픽을 열지 말고 새 빈 대상으로 다시 시작한다. 성공 후 다음을 검증하고 복원 창·객체 수·실측 복구 시간을 기록한다.

1. schema migration과 readiness, 데이터셋 row count·객체 checksum 확인.
2. 기존 보드·분석 실행·모델 artifact signature 및 새 데이터 추론 확인.
3. 공유 권한이 복원됐는지, 미인가 사용자는 여전히 거절되는지 확인.
4. export 다운로드와 cache cold read 확인.
5. writer 재개 뒤 queue/outbox age와 실패율 확인.

로컬 통합 시험은 임시 database 두 개와 임시 bucket 두 개를 만들고 실제 pg_dump/pg_restore·S3 roundtrip을 수행한다. 원본 target 거절, 비어 있지 않은 target 거절, tampered backup 거절도 검사하며 시험 대상은 종료 시 제거한다.

```bash
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 \
  .venv/bin/python -m pytest backend/tests/cluster/test_lifecycle.py backend/tests/cluster/test_backup_restore.py -v
```

이는 단일 PostgreSQL·단일 S3 호환 서비스에서의 복원 검증이다. 다중 AZ 장애 전환, broker quorum 상실, 실제 운영 object version 보존, 운영 RPO/RTO 및 알림 전달은 운영 인수 환경에서 별도로 확인해야 한다.


## 복원 리허설·검증 기록

기존 `restore`는 복사·복원까지만 수행한다. 새 `rehearse`는 같은 빈 대상 복원 후 read-only 검증까지 한 번에 실행한다. 이미 복원한 **격리 대상**은 `validate`로 재검증한다. 두 동작 모두 원본 DB 또는 원본 bucket을 대상으로 사용하는 것을 거절한다. 운영 환경의 주소·별칭이 같은 실제 저장소를 가리키지 않는지는 운영자가 확인해야 한다.

```bash
# 새로운 빈 DB/bucket과 복구한 원래 서명·암호화 키를 전용 프로세스에 설정한 뒤 실행
python tools/backup_restore.py rehearse /secure-backups/prism-20261102 \
  --confirm-empty-target --record-directory /secure-reports/prism-recovery --record-limit 100
# 복원 이후 검사만 다시 실행: metadata/S3 읽기, 모델 실행·외부 연결 호출 없음
python tools/backup_restore.py validate /secure-backups/prism-20261102 \
  --record-directory /secure-reports/prism-recovery
```

검증은 백업 파일 무결성, 복원 객체 전체 바이트의 SHA/크기, DB의 객체 참조와 새 ETag/VersionId/크기 바인딩, 메타데이터 행 수·내용 해시, 필수 migration, 보드/모델의 데이터셋 참조, 모델 artifact HMAC/형식, 저장된 AI·연결자·SMTP 자격증명의 복호화를 확인한다. 복호화한 값·키·DSN·원시 예외·객체 key는 상태 보고서에 출력하지 않는다. ACL도 메타데이터 내용 해시 비교에 포함되지만 실제 사용자별 허용/거부 요청과 모델 예측·대표 Parquet 조회는 여전히 별도 인수 항목이다. 서명/암호 키가 필요한 행이 없으면 `not_applicable`, 키가 없거나 형식이 틀리면 `blocked`, 잘못된 키로 검증/복호화가 실패하면 `failed`로 구분한다.

새 백업의 metadata inventory가 없는 기존 v1 manifest는 `verify`/`restore`에 계속 사용할 수 있지만 `validate`의 전체 메타데이터 비교는 `blocked`다. 이를 성공으로 소급 표시하지 않는다. 통과하려면 새 형식의 일관 백업과 검증을 수행한다. descriptor의 transport 필드(ETag/version/size/복사 SHA)는 내용 해시에서 제외하고 실제 복원 객체와 별도로 대조한다.

모든 CLI 동작은 기본적으로 백업 디렉터리의 형제 `.prism-recovery-records`에 0700/0600 기록을 남긴다. `--record-directory`는 백업 밖의 전용 보호 경로로 지정한다. 상태에는 시작/종료·전체/단계별 시간, 통과/실패/판정 불가, 비밀을 제외한 수량·check 결과와 snapshot 식별자가 들어간다. raw 오류는 기록하지 않는다. 각 action의 `latest-*.json`, `last-success-*.json`, `last-failure-*.json`을 별도로 유지하므로 실패가 마지막 성공 기록을 덮지 않는다. 최근 개별 기록은 기본 100개(`--record-limit`, 1~10,000)를 보관하고 같은 도구가 만든 오래된 개별 기록만 정리한다. 마지막 상태 요약과 실제 백업 파일은 이 보존 정리로 삭제하지 않는다. 실제 백업·offsite 복제의 보존 기간은 별도 운영 정책이다.

exit 0은 수행한 단계 통과, 1은 실패, 2는 필수 검증 근거 부족, 130은 사용자 중단이다. 상태 기록을 쓸 수 없는 경우에도 성공을 출력하지 않는다. restore/rehearse 실패 시 대상이 부분 복원 상태일 수 있다. `traffic_reopen_approved`는 항상 false이며 도구가 서비스 트래픽을 열지 않는다. 단계 시간은 DB dump/객체 복사/DB restore/descriptor 갱신/검증 비용을 구분한다. `snapshot_age_seconds`는 백업 기록 이후 경과 시간이고 전체 `elapsed_seconds`는 이 도구의 실행 시간이다. 서비스 중단부터 복구 완료까지의 운영 RPO/RTO를 대신하지 않는다.

[격리 복원 증거](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/recovery-rehearsal-20261106.md)는 작은 실제 PostgreSQL/S3 fixture의 결과다. 온라인 백업·WAL 보관·PITR은 이번 기능이 아니다. PostgreSQL WAL과 객체 버전/GC의 일관 복구 지점, 허용 RPO/RTO를 운영 요구로 확정한 뒤 별도 설계한다.

## 저장소 검증 기록

2026-11-02 관리 환경에서 GC dry-run/실제 apply의 참조·active workspace·inbox 보호와 tenant별 metrics 두 통합 테스트를 통과했다. 별도 임시 PostgreSQL database/S3 bucket으로 pg_dump→SHA 검증→pg_restore→메타데이터/객체 내용 비교와 원본/비어 있지 않은 대상·변조 archive 거절 시험도 **1 passed, 20.86초**로 통과했다. 임시 database/bucket은 제거했다.

초기 복원 시험에서 테스트용 SeaweedFS의 volume 슬롯이 새 bucket collection 수요보다 작아 쓰기가 실패했다. 로컬 fixture의 `volume.max=100`, `master.volumeSizeLimitMB=64`로 작은 시험 volume의 충분한 슬롯을 제공한 뒤 통과했다. 운영 S3 설정에 이 시험 값을 적용하라는 의미는 아니다. 실제 HA·운영 복구 시간 목표·알림 전달은 여전히 별도 인수 대상이다.


## 모델 서명 Secret 계약

cluster API/모든 worker는 동일한 `PRISM_MODEL_SIGNING_KEY`(최소 32바이트)를 읽고 누락 시 시작을 거절한다. Helm `runtime.existingSecret`의 같은 이름 key로 공급한다. 프로세스별 임의 키나 기본 키를 사용하지 않는다. artifact는 workspace/model ID와 결합되어 다른 tenant로 복사할 수 없다.

백업 시 사용하던 키를 별도 Secret escrow에서 동일하게 복원해야 기존 모델을 조회·추론할 수 있다. 현재 다중 key 검증/자동 재서명 rotation 도구는 없다. 키를 단순 교체하면 기존 artifact 검증이 실패하므로 rolling rotation을 지원한다고 간주하지 않는다. 유출 시 서비스를 격리하고 기존 artifact 사용을 중단한 뒤 신뢰할 수 있는 데이터에서 새 키로 재학습한다. 정상 계획 회전은 별도 검증된 재서명 migration과 동시 배포 절차가 필요하다.

### 자산·작업 이력 정리의 배치 진행

휴지통과 완료된 작업 이력의 자동 정리는 workspace별 DB 커서로 검사 위치를 보존합니다. 참조 때문에 삭제할 수 없는 자산이나 저장된 인사이트가 한 배치를 채워도 다음 실행은 이후 후보를 검사합니다. 끝에 도달하면 처음부터 다시 검사하므로 참조가 해제된 항목도 이후 정리됩니다. 각 트랜잭션은 설정된 후보 수만 검사하며, dry-run은 커서를 변경하지 않습니다. 작업 이력의 검사 배치가 가득 차면 삭제 건수가 0이어도 후속 정리를 예약합니다.

## AI 작업 원장의 운영 집계

cluster의 `GET /api/operations`와 운영자 metrics CLI에 영속 AI 작업의 다음 집계가 포함된다. API는 기존처럼 현재 workspace만 조회하며 CLI만 전체를 집계한다.

- `agent_runs`: 상태별 보관 작업 수. Prometheus에서는 `prism_agent_runs{status="running"}`처럼 정해진 상태만 label로 사용한다. 사용자·workspace·모델·run ID와 질문 원문은 label에 넣지 않는다.
- `agent_retained_calls`, `agent_retained_reserved_tokens`: 현재 보관 중인 작업의 모델 호출 수와 **예약/추정 토큰 예산** 합계. 제공자의 실청구 토큰·금액이나 누적 counter가 아니며 보존 정리 후 감소할 수 있다.
- `agent_max_phase`: 보관된 작업의 최대 진행 단계.
- `agent_oldest_active_update_seconds`: queued/submitting/running/waiting_jobs 작업의 가장 오래된 갱신 경과 시간. 사용자 답변 대기·검토 대기·paused는 실행 정체로 계산하지 않는다.

이 집계는 상태 관측의 기본값이다. run/job 연결과 기존 worker queue/execute 측정치를 함께 봐야 원인을 구분할 수 있으며, 하나의 경과 시간만으로 작업을 실패 처리하지 않는다. Prometheus exporter 추가 설치 없이 기존 textfile CLI를 재사용한다. [넓은 데이터 HTTP 기준선](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/http-wide-baseline.md)은 실제 요청·worker 대기·연산·응답 바이트와 메모리 측정의 재현 방법을 제공한다.

### 작업 종류별 접수 예산과 사용자 한도

작업 수 제한에 더해 작업 종류별 크레딧을 사용한다. 미리보기/Agent/차트·표 조회는 1, 일반 분석·예측 등은 2, join·pivot·전처리·수집·갱신은 4다. 데이터 스캔 없이 결정하는 운영 기준이며 **예상 RSS나 메모리 상한이 아니다**. Pod·executor 메모리 제한과 실제 부하 측정이 별도로 필요하다. 기존 버전별 컬럼 통계 캐시를 재사용하며 이 변경은 프로파일을 표본으로 대체하지 않는다.

- local: 일반 작업 2스레드·대기 포함 8슬롯을 유지하고 미리보기 1스레드·4슬롯을 분리한다. `PRISM_LOCAL_BATCH_UNITS=16`, `PRISM_LOCAL_PREVIEW_UNITS=4`는 대기와 실행 중 예약 합계이며 `PRISM_LOCAL_OWNER_MAX_JOBS=6`은 사용자·lane별 접수 상한이다. local은 API 1프로세스용이다. 차트·표의 기존 동기 조회 경로 전체를 비동기로 바꾸지는 않는다.
- cluster: 기존 interactive/batch 큐와 워크스페이스 순환 배분을 유지한다. `PRISM_WORKSPACE_INTERACTIVE_UNITS=8`, `PRISM_WORKSPACE_BATCH_UNITS=8`이 활성 lease 및 dispatch 예약의 작업 크레딧을 제한한다. `PRISM_ACTOR_RUNNING_PER_LANE=2`, `PRISM_ACTOR_MAX_JOBS=10`으로 한 사용자의 실행·접수 독점을 제한한다. 기존 `PRISM_WORKSPACE_RUNNING_*`·전체/공간 작업 수 제한도 동시에 적용된다. 워크스페이스 한도이며 전체 Pod 메모리 예산으로 해석하지 않는다.
- 실제 접수 전 포화는 429 또는 명시된 `queue_capacity` 503으로 제한 재시도한다. 단일 작업 크레딧이 설정된 한도를 넘으면 422로 설정 수정을 안내한다. 이미 생성된 작업의 실행 시작 실패는 재접수 가능 오류로 표시하지 않는다. Agent의 멱등 재조회는 기존 결과를 먼저 반환한다.
- 설정 → 운영 상태 → **Execution capacity**에서 적용 범위·사용 중 크레딧·한도를 조회한다. local은 프로세스 전체 예약, cluster는 현재 공간의 실행 중 lease와 전달 예약 집계다. 배포 운영자는 배포 설정으로 한도를 조정하고 동일 workload의 대기·실패율·RSS를 다시 확인한다.

사용자별 상한은 한 사용자가 사용할 수 있는 양을 제한하는 기능이다. 선점형 CPU 공정 스케줄링이나 모든 작업의 대기시간 보장은 제공하지 않는다. 미리보기에도 원천 조회가 포함될 수 있으므로 별도 lane이라고 항상 가벼운 작업은 아니다.

접수 뒤 배포 크레딧을 낮춰 단일 작업도 실행할 수 없게 되면 해당 작업은 삭제하지 않고 대기 상태로 보존한다. 운영 상태에 차단 작업 수를 표시하고 작업 오류 설명에 한도 복원 또는 취소를 안내한다. 예산을 복원하면 기존 작업을 실행하며 실제 claim에서 이전 대기 사유를 지운다.
