# 배포 계약 점검 · 2026-11-06

이번 범위는 migration readiness와 선택적 가용성 설정, dispatcher 진행 probe, 자유 Python CNI 인수 도구다. 운영 배포는 수행하지 않았다.

## 구현

- `cluster.db.migration_registry()`가 순서형 migration 적용과 readiness 필수 목록을 함께 제공한다. `migration_status()`는 base schema 준비 여부와 누락 이름을 반환한다. 미래 marker 추가는 구버전 readiness를 실패시키지 않는다.
- dispatcher는 반복 완료 heartbeat를 기록하고 정상 종료 시 제거한다. startup/readiness는 최근 반복 진행을 확인하며, liveness는 기본 비활성이다. broker/DB 오류를 처리하며 재시도하는 반복은 정상 진행으로 취급한다. 개별 source 스레드 정상 여부나 outbox 성공률을 이 probe가 보장하지 않는다.
- worker/dispatcher PDB와 역할별 topology spread는 선택 설정이다. 기존 API PDB는 유지한다. 운영 예제는 `maxUnavailable: 1`과 soft spread를 사용한다. 단일 replica drain을 영구 차단하지 않지만 일시 중단은 가능하다. 종료 grace는 역할별로 재정의할 수 있다.
- `python_isolation_smoke.py`는 기본적으로 manifest만 출력한다. `--execute --context ...`를 명시하면 같은 namespace/image/runtime의 control/executor Job을 비교한다. control의 내부·외부 TCP 연결이 모두 성공해야 executor의 연결 차단을 통과로 판정한다. 두 Job만 생성·조회·삭제하며 운영 정책은 바꾸지 않는다.

## 실행한 검증

| 검증 | 결과 | 범위 |
| --- | --- | --- |
| Python 단위·계약 테스트 | 14 passed | 전체 migration marker/추가 marker, heartbeat 만료/복구, dispatcher 단계 실패 격리·Agent run tick, Helm 렌더링 3가지, CNI 판정·manifest 경계 |
| 실제 PostgreSQL 17 | 통과 | disposable 컨테이너에서 v1→현재 registry 반복 migration, retention/관계 marker 누락 readiness 실패, 복구 후 기존 board ID/ACL 보존 |
| Helm 3.17.3 lint | 기본/운영 예제 통과 | 기본 PDB 1개, 운영 예제 4개, 단일 replica drain 설정, 역할별 spread selector, grace/probe 값 |
| CNI 도구 manifest 출력 | 통과 | 클러스터를 변경하지 않는 기본 실행 |
| 문서 링크·공백 검사 | 통과 | 이 기록 작성 시점의 저장소 검사 |

테스트 실행 예:

```bash
PRISM_HELM_BIN=/path/to/helm PYTHONPATH=backend .venv/bin/python -m pytest \
  backend/tests/infrastructure/test_migration_readiness.py \
  backend/tests/infrastructure/test_dispatcher_health.py \
  backend/tests/infrastructure/test_dispatcher_transactions.py \
  backend/tests/infrastructure/test_helm_availability.py \
  backend/tests/infrastructure/test_python_isolation_smoke.py -q
```

Helm 또는 YAML 파서가 없는 환경의 chart 테스트 skip은 통과로 집계하지 않는다. 실제 PostgreSQL 검증은 기존 `test_migration_upgrade.py`의 시나리오를 독립 DB에 실행했으며 RabbitMQ/S3 전체 cluster suite를 이번 결과에 포함하지 않았다. 시험 컨테이너와 임시 자격증명은 종료 후 제거했다.

## 운영에서 남은 인수

실제 Kubernetes drain/Pod 장애/rolling update, 운영 CNI·DNS·ingress·PVC subPath 격리, 다른 NetworkPolicy와의 조합은 별도 인수 대상이다. CNI 도구의 exit 0도 지정한 두 TCP 경로에 한정되며 모든 목적지나 미래 정책의 격리를 보증하지 않는다. 절차와 활성화 전 조건은 [운영 설치 가이드](../install/06-operations.md)를 따른다.
