# R1 · SRE 실사

**확인됨.** `backend/app/cluster/repository.py`의 `submit/heartbeat/recover_expired`와 `scheduling.py`의 `claim/dispatch_rows`에는 트랜잭션 outbox, attempt fencing, 만료 lease 회수, workspace별 실행 상한·차선 분리·dispatch 예약이 있다. `queue.py:execute`는 heartbeat를 잃으면 Celery 자식을 종료한다. `tests/cluster/test_cluster.py`에는 워커 강제 종료 후 복구, broker 중단 중 접수 보존, stale 결과 차단 테스트가 존재한다. 이번 검토에서는 실행하지 않았다.

**확인됨.** 복구 도구 `tools/backup_restore.py:backup/restore/verify`는 writer 정지 선언, 진행 작업·열린 업로드 검사, DB 잠금, PostgreSQL dump와 S3 객체 checksum, 빈 타깃·원본 덮어쓰기 차단을 제공한다. 복원 후 객체 descriptor의 ETag/version도 교정한다. `tests/cluster/test_backup_restore.py`의 격리 타깃 roundtrip은 `PRISM_RUN_BACKUP_TESTS=1` 조건부다. 실제 복구 시간과 운영 키 복원은 미검증이다.

**확인됨.** `activity.py:collect/tick/retain_jobs`는 workspace별 제한 배치 보존과 자산 계보 보호, 감사 로그를 제공하고, `cluster/maintenance.py`의 객체 GC는 dry-run 기본이다. `report_delivery.py:run/reconcile`은 SMTP sending 경계를 먼저 기록하고 불확실한 발송을 unknown으로 남겨 자동 중복 전송을 막는다. 비밀번호 암호화·TLS 확인과 로컬 실제 SMTP 테스트(`tests/test_report_delivery.py`)도 있다. 이력 확인 후 새 발송은 가능하지만 unknown 해소를 별도 승인·주석으로 기록하는 절차는 보이지 않는다.

**확인된 공백과 개발 방향.** `cluster/metrics.py:snapshot`은 대기·outbox·실패·lease·로컬 디스크와 CLI Prometheus 출력을 제공하지만 dispatcher 마지막 성공, 보존 적체, SMTP unknown/partial, 복구 검증 신선도는 노출하지 않는다. 운영 화면에 원인·마지막 진행·안전한 다음 행동을 연결하고, dispatcher 정지·DB 단절·복원 중간 실패를 재현하는 인수 테스트를 추가할 가치가 있다. `dispatcher.dispatch_once`는 `dispatch_rows`의 전역 advisory lock을 가진 동일 트랜잭션에서 broker 전송을 순차 수행한다. 느린 broker가 다른 dispatcher 예약까지 지연시킬 가능성은 **추론**이며 지연 주입 측정이 필요하다.

**개발과 인수 구분.** Helm에는 HPA/KEDA와 다중 replica 설정이 이미 있으므로 자동 확장을 신규 기반으로 제안하지 않는다. 개발 산출물은 복구 smoke 검증, 상태 지표·운영 UI, 장애 주입 검증이다. 운영자 인수는 사용자가 별도 수행할 실제 환경의 drain·재개, 백업 보관·암호화 키 보존, SMTP 이력 대조, 알림 수신, 복원 훈련과 RPO/RTO 측정이다. 배포나 운영 접근 권한을 요청할 이유는 없다.
