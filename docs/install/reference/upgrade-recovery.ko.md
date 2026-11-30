# 백업·복구와 버전 업그레이드

[English](upgrade-recovery.md) · 한국어

[설치 목차](../README.ko.md) · [운영 인수](../06-operations.ko.md)

버전 또는 Secret을 변경하기 전에 동일한 복구 시점의 메타데이터, 객체, 키와 Helm 설정을 확보합니다.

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

복원과 검증 시간을 함께 측정하려면 같은 빈 대상에서 `restore` 대신 `rehearse ... --confirm-empty-target`를 사용한다. 복원 후에는 `validate ...`로 다시 검사할 수 있다. 모델 서명·저장 자격증명 검증을 위해 원래 키가 필요하다. 모든 CLI 동작은 기본적으로 백업의 형제 `.prism-recovery-records`에 단계 시간과 마지막 성공/실패 기록을 남기며 `--record-directory`로 보호된 기록 위치를 지정한다. 개별 기록은 기본 최근 100개이고 `--record-limit`으로 변경한다. DB/객체/키 검증 통과가 실제 사용자 권한·모델 추론·운영 RPO/RTO 승인을 뜻하지 않는다. 상세 판정과 제한은 [복원 리허설](../../operations/README.ko.md#복원-리허설검증-기록)을 따른다. 온라인/PITR 방식이 아니며 writer 중지 계약은 유지한다.

복구한 DB와 일치하는 signing key·connector/AI/SMTP encryption key를 공급한 뒤 별도 검증 환경에서 먼저 실행한다. 대상 DB/버킷 설정을 확인하지 않고 운영 환경변수를 그대로 사용하지 않는다. 앱 재설치·Helm rollback은 데이터 복구를 대신하지 않는다.

## 보존과 정리

관리자 화면에서 수행 이력·감사 이력·휴지통·최근 변경 N건 정책을 결정한다. 기본값과 영향을 [보존 정책](../../operations/retention-reporting.md)에서 확인한다. 이 설치 가이드의 values는 초기 검토를 위해 maintenance를 꺼 두었으므로 정책 승인·백업 후 `maintenance.enabled: true`로 켠다. 로그/자산 정책 scheduler와 S3 파일 GC는 각각 역할이 있다.

정리 예외·backlog를 관측하고 S3 noncurrent version, DB WAL, 수집 로그, 백업 자체의 만료도 별도로 설정한다. 현재 참조되는 S3 파일에 일괄 TTL을 적용하지 않는다. 보존 기간 단축으로 영구 삭제된 이력은 UI에서 되살릴 수 없다.

## 업그레이드

API·worker·dispatcher와 프런트엔드는 같은 릴리스의 이미지로 갱신합니다. 새 좌표 전처리가 포함된 저장 모델은 JSON 아티팩트 v2이며 기존 v1은 계속 읽습니다. 새 시나리오도 버전이 있는 종류 봉투를 사용합니다. 구버전 소비자는 새 상태를 지원 불가로 처리하므로, 업데이트가 끝나기 전에 새 분석·모델 생성을 재개하지 않습니다. 이 변경은 추가 DB 마이그레이션·인프라를 요구하지 않습니다. [수치·저장 계약](../../development/README.ko.md#차트분석의-수치저장-계약)과 실제 릴리스별 인수 결과를 확인합니다.

1. 변경 사항·migration·의존 드라이버 변경을 검토하고 staging에서 같은 데이터 형태로 검증한다.
2. 복구 가능한 백업과 현재 이미지/values/Secret 버전을 확보한다.
3. 새 commit 태그 이미지를 빌드·push하고 `helm template`/`helm lint`를 실행한다.
4. 배포 values의 `image.tag`를 갱신한 뒤 기존 릴리스 이름·namespace·values로 Helm 업그레이드를 실행한다. [Helm 명령](helm-manual.ko.md#values-작성과-설치) migration hook 성공 후 네 Deployment rollout을 확인한다. `--atomic`은 Kubernetes release 복구를 도울 뿐 이미 반영된 DB migration을 취소하지 않는다.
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

## 설치 산출물 보관

운영 인계에는 실제 서비스 버전, values, 비밀이 없는 연결 목록, Secret 저장 위치/담당자, DNS/TLS, 용량과 알림 임계치, 백업·복구 결과, 선택 기능별 인수 결과를 남긴다. 비밀번호·토큰·개인 데이터는 문서에 복사하지 않는다. 전체 해체 시 Helm release 삭제와 DB/PVC/S3 삭제를 분리하고, 보존 데이터의 최종 백업과 삭제 범위를 확인한다.
