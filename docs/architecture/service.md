# 서비스 아키텍처와 유지보수 경계

이 문서는 현재 구현의 책임 경계, 검증 방법과 남은 개선 항목을 설명한다. 운영 HA와 성능 보장은 실제 배포 환경의 [운영 인수](../operations/production-readiness.md) 결과로 판단한다.

## 실행 구조

```mermaid
flowchart LR
  UI[React · TypeScript] --> API[FastAPI · 인증 · 요청 제한]
  API --> S[기능 서비스 · 권한 · 버전 pin]
  API --> Q[PostgreSQL 작업 / outbox]
  Q --> D[Dispatcher]
  D --> MQ[RabbitMQ]
  MQ --> W[Celery 대화형 / 배치 worker]
  W --> S
  S --> E[Polars / DuckDB · 통계 / ML]
  S --> P[PostgreSQL 카탈로그 / ACL / 이력]
  E --> B[S3 Parquet / 불변 결과]
  S --> PY[선택적 격리 Python executor]
```

- **Local**: SQLite 카탈로그·파일·제한된 thread queue를 사용하는 단일 API 프로세스 개발 모드다. 여러 API 프로세스가 같은 SQLite 큐를 공유하는 운영 모드가 아니다.
- **Cluster**: PostgreSQL이 작업·outbox·메타데이터를, S3가 데이터와 결과를 소유한다. API·worker·dispatcher는 각각 증설한다. Celery 작업은 한 worker 프로세스에서 실행하므로 pod 추가는 동시 처리량을 늘리며 단일 계산을 분산하지 않는다.
- **엔진**: 일반 조회는 Polars, spill이 필요한 경로와 확장 차트는 DuckDB를 사용한다. 차트·표는 서버 계산 뒤 표시량을 제한한다. 표본·근사·실행 엔진과 버전 기준은 결과 계약에 포함한다.

## 구현 경계와 검토 결과

| 영역 | 현재 책임 / 확인한 계약 | 검증 위치 |
| --- | --- | --- |
| 앱 조립 | `bootstrap`만 HTTP 앱과 수명주기를 조립. worker가 `main`을 import하지 않음 | `contracts/test_architecture.py`, `data/test_dataset_service.py` |
| 인증·공유 | JWT workspace/subject와 활성 계정 검사, 데이터 권한 재검사, 공유 grant·revision 제한 | `cluster/test_auth.py`, `test_external_sharing.py`, `test_sharing.py` |
| 작업·복구 | 접수와 outbox 트랜잭션, lane admission, lease·fencing, 로컬 큐 슬롯 소유권 | `cluster/test_cluster.py`, `test_cache_scheduling.py`, `infrastructure/test_job_admission.py` |
| 데이터·모델링 | 불변 Parquet, 다중 소스 join/pivot, 관리 소스의 원자적 버전 게시·schema drift | `data/`, `cluster/test_managed_sources_cluster.py` |
| 전처리 | DAG source/분기/Join/Concat, GUI 표현식, 자유 Python의 별도 컨테이너/Job | `data/test_preparation.py`, `cluster/test_preparation_cluster.py` |
| 차트·대시보드 | 34종의 입력과 선택 조건, 시간 집계, 공유 화면의 실제 표시 컬럼 제한 | `dashboard/test_chart_catalog.py`, `tools/charts_acceptance.py` |
| 통계·ML | 목적별 분석, 저장 실행·모델·시나리오, JSON 기반 안전한 예측 상태 | `analytics/`, `tools/analytics_acceptance.py` |
| AI | 집계 메타데이터·텍스트 화면 맥락·typed tool, 제안 검증과 사용자 적용 | `ai/`, `tools/improvement_acceptance.py` |
| 운영 | 계정·활동·보존·복구·스케줄·SMTP, 백업/복원과 비루트 배포 | `accounts/`, `infrastructure/`, `cluster/test_backup_restore.py` |
| UI·언어 | 검색·가상 표·접근성·12개 사전, 저장 설정과 라이트/다크 | `frontend/tests/`, 실제 브라우저 acceptance |

### 이번 점검에서 수정한 결함

1. 로컬 큐의 pin 저장·executor 시작 실패가 대기 슬롯을 누수하거나 queued 작업을 남길 수 있었다. 시작 경계에서 슬롯을 정확히 반환하고 실패 상태를 기록한다.
2. 외부 공유의 필터 규칙이 이전 차트 목록에 고정되어 시간·다변량·계층 선택을 거절할 수 있었다. 저장된 owner 설정과 실제 컬럼 자료형으로 `selection_roles`를 계산한다. 숨겨진 Y·크기·다른 데이터셋 컬럼에 대한 임의 필터 권한은 부여하지 않는다.
3. 확장 시각화가 기존 SQL 차트 모듈을 역으로 import하던 구조를 해소했다. 권한과 필터를 적용한 SQL context는 `features/visualization/context.py`가 소유한다.
4. 샘플 날짜를 문자열 대신 실제 timestamp로 저장하여 시간축·시간 집계를 바로 검증할 수 있게 했다.
5. 테스트 간 helper import, 시스템 Python 고정 실행, 실행 환경에 따른 언어 차이, fixture 준비 실패 시 정리 누락을 개선했다. 테스트는 importlib 모드와 `tests/support` 경계를 사용한다.
6. 이전 메뉴명을 쓰던 전처리 QA를 갱신하고 최신 차트·분석·UI 검증을 CI browser job에 추가했다. 기존 opt-in cluster 브라우저도 CI에서 활성화한다.
7. 대시보드 객체 선택을 pointerdown에서 click 이후로 옮겼다. 위치·크기 편집창이 포인터를 누르는 도중 캔버스를 밀어 차트 첫 클릭을 잃는 문제를 방지한다. 실제 WebGL 클릭→연동 필터 검사로 확인한다.
8. acceptance 화면은 기본적으로 Git에서 제외된 `.tools/acceptance/`에 쓴다. 가이드 갱신은 명시적 `--output docs/images/...` 또는 가이드 전용 생성기로 수행한다. CI는 문서 변경이 없는지도 확인한다.

## 유지해야 할 제약과 추가 개선

| 우선순위 | 개선 방향 | 이유 / 완료 판정 |
| --- | --- | --- |
| 높음 | 주요 브라우저·실제 cluster 검증을 릴리스 게이트로 유지 | 기본 테스트의 skip을 운영 계약 통과로 오인하지 않도록 분리 실행 |
| 높음 | 실제 운영 용량·외부 연결·OIDC·SMTP·Kubernetes 격리 검증 | 로컬 PostgreSQL/RabbitMQ/S3와 합성 데이터 검사는 운영 네트워크·HA·전송 성공을 보장하지 않음 |
| 중간 | AI·connector·계정 모듈의 API/서비스/저장소 추가 분리 | 일부 기존 모듈은 라우터와 업무 로직이 함께 있음. 권한·트랜잭션·응답 계약을 유지하며 업무 단위로 분리 |
| 중간 | 차트 라이브러리·지도·설정 화면의 지연 로딩 | 현재 frontend 단일 번들 경고가 있음. 초기 전송량과 화면 이동 지연을 함께 측정해야 함 |
| 중간 | 전처리 DAG 공통 중간 결과 재사용 | 분기별 중복 스캔을 줄일 여지가 있음. snapshot·필터·결정성·메모리 경계 보존 필요 |
| 중간 | 고카디널리티·1억 행 데이터의 새 기능 성능 측정 | 기존 scale 기록은 당시 경로의 증거. 새 차트·KDE·다중 join까지 자동 적용되는 보장은 아님 |

문서·소스 파일은 이름만 보고 삭제하지 않는다. Git에 배포되는 파일의 실제 참조와 역할을 기준으로 판단한다. 사용자 가이드·운영 문서·과거 실측 증거는 유지하며, 임시 실행 상태와 테스트 자격증명은 disposable 도구가 정리한다. 사용자 미추적 작업 파일은 정리 대상에서 제외한다.


## 이번 점검의 실행 검증

2026-11-04, Python 3.12·Node 24·Chromium의 격리 개발 환경에서 확인했다.

- Backend: Polars와 DuckDB 각각 **619 passed, 53 skipped**. skip은 별도 인프라/브라우저/격리 Python 실행 조건이며 성공으로 집계하지 않는다.
- Cluster: 별도 opt-in 실행 **61 passed**. 실제 PostgreSQL·RabbitMQ·S3, 두 API·worker·dispatcher 복구, 백업/복원, 공유 시간 필터, 인증 브라우저·WebGL·UUID·가상 표를 포함한다.
- Frontend: **104 passed**, TypeScript/Vite production build 성공. 큰 번들 경고는 위 개선 항목으로 유지한다.
- Backend 8개 모듈의 독립 수집 성공. 개발 의존성 lock과 `pip check`, 문서 38개 파일의 링크, 12개 언어·2,144개 메시지 계약 통과.
- 실제 브라우저: 34종 차트, 시간 파라미터 편집·보드 복원, 분류·튜닝·다변량 시뮬레이션, 6개 화면의 3개 화면 폭과 두 테마, 설정·325열 표·필터·정렬·키보드 이동 통과.

이번 작업에서 운영 Kubernetes 배포, 실제 외부 DB별 연결, 실제 메일 발송, 자유 Python 실행 이미지, 1억 행의 새 성능 측정은 수행하지 않았다. 기존 이력은 별도 검증 문서에 유지하며 이번 결과와 합산하지 않는다.
