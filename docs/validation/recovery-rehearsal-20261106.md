# 격리 백업·복원 리허설 기반 · 2026-11-06

B05의 이번 범위는 기존 writer 중지 방식의 복원 인수 기반이다. 온라인 백업, WAL 아카이빙, PITR, 운영 서비스의 자동 복구는 구현 범위에 포함하지 않았다.

## 구현

`tools/backup_restore.py`의 `backup`·`verify`·`restore` 계약을 유지하면서 다음을 추가했다.

- 새 백업에 서비스 메타데이터 테이블별 행 수·정규화 내용 해시를 기록한다. 원본 DB가 참조하는 객체가 복사 목록에 없으면 백업을 성공으로 표시하지 않는다.
- `rehearse`는 별도 빈 DB/bucket에 복원한 뒤 검증한다. `validate`는 이미 복원한 격리 대상을 읽기 전용으로 검증한다. 원본 DB/bucket과 비어 있지 않은 복원 대상 거절은 유지한다.
- 객체 전체 바이트 checksum, DB 내용/행 수, 필수 migration, 객체 참조와 descriptor 바인딩, 보드/모델의 데이터셋 참조, 모델 HMAC/형식, 저장된 자격증명의 복호화를 검사한다. JSON을 담는 지정된 TEXT 컬럼도 복원 객체의 새 ETag/VersionId로 갱신한다.
- CLI는 작업별 시간·상태·검증 수량과 최근 실행/마지막 성공/마지막 실패 기록을 분리한다. 최근 개별 기록은 기본 100개이며 설정 가능하다. 원시 오류·키·복호화 값·DSN·객체 key는 상태 기록에 포함하지 않는다. 백업 manifest와 dump 자체는 보호된 백업 데이터로 별도 관리한다.

## 실행 증거

[기계 판독 가능한 리허설 결과](benchmarks/recovery-rehearsal-20261106.json)는 실제 PostgreSQL 17과 SeaweedFS 3.85 S3를 사용한 disposable 환경에서 얻었다. 원본/복원용 database 2개와 bucket 2개를 생성하고 실제 `pg_dump`/`pg_restore`를 실행했다. 테스트가 만든 database/bucket은 종료 시 제거했다.

fixture는 작은 객체 1개, source/output 데이터셋 catalog 행, 서명된 선형 회귀 artifact, 보드 ACL, 암호화된 AI/연결자 자격증명을 포함한다. 별도 S3/DB 전체 데이터 규모나 운영 백업 시간을 대표하지 않는다. 기록된 리허설 전체 시간은 **약 0.596초**이며 데이터 복사·DB restore·참조 갱신·검증 단계별 시간이 JSON에 있다. 이것을 서비스 RTO로 해석하지 않는다.

| 검증 | 확인한 결과 |
| --- | --- |
| 실제 복원 | 전체 현재 migration, metadata 행 수/내용 해시, board ACL, object checksum 및 새 descriptor 일치 |
| 키와 모델 | 올바른 signing/Fernet 키로 모델 인증·자격증명 복호화 확인. 값은 보고서에 노출하지 않음 |
| 실패 주입 | 원본 target·비어 있지 않은 target·백업 파일 변조 거절. 잘못된 서명 키, 복원 객체 손상, DB descriptor 크기 변조를 실패로 표시 |
| 상태 기록 | 실패가 마지막 성공 기록을 덮지 않음. 0700/0600, 오류 값 비노출, 최근 N건 정리와 다른 도구 파일 보존, 중단 상태 기록 |
| 검증 제한 | 기존 metadata inventory 없는 manifest는 복원할 수 있지만 완전한 내용 비교는 blocked. 필요한 키가 없으면 blocked이며 통과로 표시하지 않음 |

이번 B05 자체 검증은 `backend/tests/cluster/test_backup_restore.py` 1개와 `backend/tests/infrastructure/test_recovery_records.py` 6개다. 같은 격리 PostgreSQL에서 함께 실행한 B04 접수 테스트 12개와 합쳐 해당 실행은 **19 passed**였다. 다른 에이전트의 추가 검증이나 이전 전체 회귀 수를 이 수치에 합산하지 않는다.

```bash
PYTHONPATH=backend .venv/bin/python -m pytest \
  backend/tests/infrastructure/test_recovery_records.py -q
PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PYTHONPATH=backend \
  .venv/bin/python -m pytest backend/tests/cluster/test_backup_restore.py -q
```

두 번째 명령은 기본 cluster fixture를 사용한다. 독립 시험 DB/S3를 준비한 경우 `PRISM_TEST_DATABASE_URL`·S3 환경과 선택적인 `PRISM_TEST_PG_CONTAINER`를 사용하면 공용 `.cluster-local/env.json`을 변경하지 않고 실행할 수 있다. 자격증명 값을 명령행에 직접 넣거나 출력하지 않는다.

## 운영 인수와 남은 범위

명령과 기록 보존 정책은 [운영 절차](../operations/README.md#복원-리허설검증-기록)를 따른다. 성공은 이 도구가 수행한 검사에 한정되며 트래픽을 열지 않는다. 실제 IdP 사용자별 접근/회수 시험, 대표 Parquet 조회, 저장 모델 예측, export 다운로드, queue 재가동, 복구 키의 안전한 escrow는 별도 인수한다.

`snapshot_age_seconds`는 백업 기록 이후 경과 시간이고 `elapsed_seconds`는 이 도구 실행 시간이다. 허용 중단 시간·백업 주기·운영 RPO/RTO와 구분한다. 상태 수집기는 `latest-backup.json`의 결과와 `last-success-backup.json`의 마지막 성공 시각을 함께 감시해야 하며 성공한 `verify`가 새로운 백업 생성을 의미하지 않는다.

온라인/PITR은 PostgreSQL WAL과 객체 버전·GC 보존을 같은 복구 지점으로 연결하는 추가 설계가 필요하다. 작은 fixture의 통과를 다중 AZ 장애 복구나 운영 DB/버킷의 복원 성공으로 확대하지 않는다.
