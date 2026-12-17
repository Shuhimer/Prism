# 백업과 격리 복원

[English](backup-restore.md) · 한국어

복원에는 백업 시 사용하던 서명·암호화 키와 비어 있는 별도 복원 대상이 필요합니다. [운영 가이드](README.ko.md)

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

[격리 복원 증거](https://github.com/Shuhimer/prism/blob/HEAD/docs/validation/recovery-rehearsal-20261106.md)는 작은 실제 PostgreSQL/S3 fixture의 결과다. 온라인 백업·WAL 보관·PITR은 이번 기능이 아니다. PostgreSQL WAL과 객체 버전/GC의 일관 복구 지점, 허용 RPO/RTO를 운영 요구로 확정한 뒤 별도 설계한다.

## 저장소 검증 기록

2026-11-02 관리 환경에서 GC dry-run/실제 apply의 참조·active workspace·inbox 보호와 tenant별 metrics 두 통합 테스트를 통과했다. 별도 임시 PostgreSQL database/S3 bucket으로 pg_dump→SHA 검증→pg_restore→메타데이터/객체 내용 비교와 원본/비어 있지 않은 대상·변조 archive 거절 시험도 **1 passed, 20.86초**로 통과했다. 임시 database/bucket은 제거했다.

초기 복원 시험에서 테스트용 SeaweedFS의 volume 슬롯이 새 bucket collection 수요보다 작아 쓰기가 실패했다. 로컬 fixture의 `volume.max=100`, `master.volumeSizeLimitMB=64`로 작은 시험 volume의 충분한 슬롯을 제공한 뒤 통과했다. 운영 S3 설정에 이 시험 값을 적용하라는 의미는 아니다. 실제 HA·운영 복구 시간 목표·알림 전달은 여전히 별도 인수 대상이다.


## 모델 서명 Secret 계약

cluster API/모든 worker는 동일한 `PRISM_MODEL_SIGNING_KEY`(최소 32바이트)를 읽고 누락 시 시작을 거절한다. Helm `runtime.existingSecret`의 같은 이름 key로 공급한다. 프로세스별 임의 키나 기본 키를 사용하지 않는다. artifact는 workspace/model ID와 결합되어 다른 tenant로 복사할 수 없다.

백업 시 사용하던 키를 별도 Secret escrow에서 동일하게 복원해야 기존 모델을 조회·추론할 수 있다. 현재 다중 key 검증/자동 재서명 rotation 도구는 없다. 키를 단순 교체하면 기존 artifact 검증이 실패하므로 rolling rotation을 지원한다고 간주하지 않는다. 유출 시 서비스를 격리하고 기존 artifact 사용을 중단한 뒤 신뢰할 수 있는 데이터에서 새 키로 재학습한다. 정상 계획 회전은 별도 검증된 재서명 migration과 동시 배포 절차가 필요하다.

## Helm 예약 백업과 리허설

`docker build -f deploy/backup/Dockerfile -t registry.example.com/prism-backup:release .`로 전용 이미지를 빌드하고 `backup.image`에 변경 불가능한 digest를 지정한다. 이미지의 PostgreSQL 17 client가 원본과 복원 서버를 지원하는지 확인한다. `backup.enabled`와 `backup.rehearsal.enabled`로 CronJob을 생성한다. 두 예약은 기본값에서 일시 중지 상태로 생성되며 Kubernetes 1.27 이상에서 지원하는 CronJob 시간대 필드를 사용한다.

`backup.existingEncryptedClaim`에는 릴리스 전용 저장 시 암호화 PVC를 지정한다. UID 10001이 쓸 수 있어야 하며 공유 파일 잠금과 원자적 rename을 지원해야 한다. 볼륨 snapshot과 offsite 사본에도 동일한 보호를 적용한다. `backup.sourceSecret`에는 원본 DB URL과 S3 읽기 자격 증명을 저장한다. DB 역할은 메타데이터를 읽고 서비스 테이블에 SHARE ROW EXCLUSIVE 잠금을 걸 수 있어야 한다. `backup.rehearsal.restoreSecret`에는 원본과 별개인 빈 DB와 이름이 다른 빈 bucket의 접속 정보와 복구한 서명·암호화 키를 저장한다. 복원 자격 증명과 네트워크 경로는 격리된 대상에 한정한다.

운영자가 쓰기·GC·업로드를 중지하고 작업을 비운 뒤 `backup.authorizationSecret`에 다음 형식의 `window.json`을 제공한다. 각 창의 ID는 새로운 소문자 16진수 32자로 생성한다. 시간대가 포함된 현재 시각을 사용하며 최대 허용 구간은 24시간이다. Secret에 쓰기 권한을 가진 운영자만 승인할 수 있도록 관리한다.

```json
{
  "id": "5d842c579fac48fdafca7658fa48a05f",
  "action": "backup",
  "starts_at": "2026-11-08T03:00:00Z",
  "expires_at": "2026-11-08T05:00:00Z",
  "writers_paused": true,
  "gc_paused": true,
  "uploads_paused": true,
  "jobs_drained": true
}
```

`backup.suspend=false`와 UTC 일정으로 승인 시간에 실행한다. 유효하고 사용되지 않은 승인이 없으면 실행을 건너뛴다. 승인은 한 번 사용하며 시간이 지나면 작업을 중단한다. `backup.activeDeadlineSeconds`를 고려하여 창을 잡고 백업 검증과 작업 종료를 확인한 뒤 writer를 재개한다.

주기 리허설에는 매번 새 빈 대상을 준비하고 운영 접근이 차단되었는지 확인한다. 별도 `backup.rehearsal.authorizationSecret`에 `action: "rehearse"`와 `fresh_isolated_target: true`, `traffic_blocked: true`를 지정한다. `backup.rehearsal.suspend=false`로 월간 예약을 실행하면 마지막으로 검증한 백업을 사용한다. 모델 서명, 권한 메타데이터, 객체 해시를 검증하며 보고서에 snapshot 경과 시간과 복구 단계별 시간을 남긴다. 서비스 RPO/RTO 산정에는 복구 결정과 서비스 검증 시각도 기록한다.

두 작업은 볼륨 잠금을 공유한다. 실패하면 마지막으로 검증한 백업과 `state/recovery-interlock`을 보존하고 두 CronJob을 중지한다. 노드 장애로 중지 패치를 보내지 못하면 다음 실행이 interlock을 확인하고 작업을 시작하기 전에 중지를 재시도한다. 부분 복원 대상은 트래픽을 차단한 채 격리한다. Helm 또는 GitOps 설정도 중지 상태와 일치시키고 보고서와 이벤트를 확인한다. 원인을 해결하고 작업이 멈췄음을 확인한 뒤 interlock을 제거한다. 실패한 리허설은 새 대상과 새 승인으로 실행한다. 이미지 다운로드나 PVC 마운트 문제로 시작하지 못한 작업은 Kubernetes 이벤트를 확인하고 제어 평면에서 예약을 중지한다.
