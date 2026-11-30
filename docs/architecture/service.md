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

## UI·조회 성능 경계

홈은 작업 공간 차트 런타임을 불러오지 않습니다. `main.tsx`에서 홈/작업 공간/보고 화면 진입을 나누고 `WorkspaceApp.tsx`가 작업 공간 상태를 소유합니다. 무거운 편집·설정 화면은 필요할 때 로딩하며 오류·대기 상태는 앱 shell 안에서 표시합니다.

표는 가상화 외에도 자료형 판정·숫자 포맷·무조건 조회의 반복 계산을 줄입니다. 브라우저 metadata 요청은 별도 lane에서 최대 4개를 처리하고 차트와 AI 요청의 기존 lane을 유지합니다. 동일 polling 응답은 하위 화면 갱신을 유발하지 않습니다.

PostgreSQL 카탈로그 목록은 전체 profile 대신 필요한 행/컬럼 수를 투영합니다. 범주형 분포는 페이지 총수를 window 집계로 함께 구하고, 캐시·버전 pin·권한 검사는 유지합니다. 접속 이력은 기존 60초 정밀도를 유지하면서 불필요한 정책 초기화 질의를 줄입니다. [23라운드 성능 점검](https://github.com/Shuhimer/prism/blob/main/docs/validation/performance-review.md)은 로컬 측정이며 운영 SLA를 대신하지 않습니다.

## 구현 경계와 검토 결과

| 영역 | 현재 책임 / 확인한 계약 | 검증 위치 |
| --- | --- | --- |
| 앱 조립 | `bootstrap`만 HTTP 앱과 수명주기를 조립. worker가 `main`을 import하지 않음 | `contracts/test_architecture.py`, `data/test_dataset_service.py` |
| 인증·공유 | JWT workspace/subject와 활성 계정 검사, 데이터 권한 재검사, 공유 grant·revision 제한 | `cluster/test_auth.py`, `test_external_sharing.py`, `test_sharing.py` |
| 작업·복구 | 접수와 outbox 트랜잭션, lane admission, lease·fencing, 로컬 큐 슬롯 소유권 | `cluster/test_cluster.py`, `test_cache_scheduling.py`, `infrastructure/test_job_admission.py` |
| 데이터·모델링 | 불변 Parquet, 다중 소스 join/pivot, 관리 소스의 원자적 버전 게시·schema drift | `data/`, `cluster/test_managed_sources_cluster.py` |
| 전처리 | DAG source/분기/Join/Concat, GUI 표현식, 자유 Python의 별도 컨테이너/Job | `data/test_preparation.py`, `cluster/test_preparation_cluster.py` |
| 차트·대시보드 | 47종의 입력과 선택 조건, 시간 집계, 공유 화면의 실제 표시 컬럼 제한 | `dashboard/test_chart_catalog.py`, `tools/charts_acceptance.py` |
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

## 2026-11-05 운영 전 개선

- SQL/Parquet의 명시적 자료형을 보존하며, SQL 조회는 드라이버가 제공하는 결과 스키마를 우선 사용한다. SQLite 단순 열 조회는 선언된 정수·실수·문자형을 사용하지만 복잡한 식/CTE, 날짜·NUMERIC 및 메타데이터가 불완전한 드라이버는 값 추정이 남아 있다. 이 경우 명시적 SQL 캐스트와 갱신 테스트가 필요하다.
- 집단 결측값과 문자열 그룹을 분리하고, 상관분석 사전 검사를 쌍별 유효값 기준으로 맞췄다. 분위수 회귀 탐색은 pinball loss를 사용한다.
- 예약 보고서의 관계 API 계약을 보완했다. 영·일·아랍어 실제 Chromium 캡처를 CI에 추가했다.
- dispatcher는 예약을 커밋한 뒤 브로커에 전송하고, 복구·배포·소스 스케줄·보관 정책의 예외를 분리한다. 실행 중 보고서가 뒤의 예약을 막지 않도록 조회 단계에서 제외한다.
- 다운로드는 객체별 잠금과 용량 예약을 사용한다. 네트워크 다운로드는 전역 캐시 잠금 밖에서 실행하며, 캐시 결과 크기 계산도 전역 잠금 밖에서 처리한다.
- 삭제·작업 이력 정리는 workspace별 커서로 보호된 후보를 지나 계속 진행한다. 로컬 AI 취소는 다음 모델/도구 호출을 중단하며 이미 접수된 분석은 별도 작업으로 유지한다.

### 후속 개선 및 검증 범위

자유 Python의 출력은 제한된 tmpfs/메모리 emptyDir로 옮겼으며, 사용자 컨테이너는 호스트/PVC에 직접 쓸 수 없다. 별도 결과 전달 단계가 일반 파일 여부와 크기를 재검사한다. Docker의 실제 다중 파일 용량 초과·심볼릭 링크 공격 테스트가 통과했다. Python 실행 이미지는 API/worker와 함께 재빌드·갱신해야 한다.

캐시된 차트·표 조회는 접수 전역 잠금 없이 재사용한다. 새 작업과 idempotency 키 등록에는 원자적 전체 할당량을 지키는 짧은 잠금을 유지한다. 실제 PostgreSQL에서 캐시 조회의 독립 진행, cache miss의 행 잠금 해제, 다중 workspace 접수 한도 보존을 검증했다. 관리 소스 스케줄러는 별도 스레드에서 기본 5초 간격으로 최대 100개 후보를 처리하며, workspace·소스별 검사 시각으로 순환한다.

산점도·버블 표본과 전체 데이터의 2D 밀도 집계는 불변 물리 버전과 필터·좌표별로 재사용한다. 표본은 점 한도별로, 밀도 집계는 구간 수별로 구분한다. 다른 필터는 별도로 계산하고 전체 모드는 원래 실행 경로를 유지한다. 기본 디스크 예산은 전체 64 MiB·항목 8 MiB·256개이며 `PRISM_POINT_CACHE_BYTES`, `PRISM_POINT_CACHE_ITEM_BYTES`로 조정한다. 관계 필터·외부 파일·가상 데이터는 재사용 대상에서 제외한다. 브라우저는 시각화 요청 4개와 AI/메타데이터 요청 2개의 대기열을 분리한다. GPU 산점도는 typed array를 직접 작성하고 hover 인덱스를 재사용한다. 수치·시간축의 선형 변환을 ECharts 좌표와 대조한 뒤 직접 투영하며, 로그·분류축이나 검증 불가능한 내부 구조는 기존 좌표 경로를 사용한다.

Parquet 조회·프로파일링은 Polars와 DuckDB 모두 S3 범위 읽기를 사용한다. 버전·ETag 조건과 응답 범위를 검증하고, 객체 전체를 로컬 디스크에 저장하지 않는다. 블록 캐시는 기본 프로세스별 64 MiB다. Polars는 필요한 컬럼을 읽은 뒤 배치별로 원래 식을 적용하며, DuckDB는 자체 Parquet 조건 최적화를 유지한다. 따라서 최초 필터의 정확한 결과를 위해 필요한 값은 여전히 읽으며, 임의 필터의 전체 비용이 사라졌다는 의미는 아니다.

실제 PostgreSQL·RabbitMQ·S3에서 마이그레이션, 작업 복구, 브로커 장애, 스케줄러 후보 선택, 보관 커서와 두 엔진의 범위 읽기를 검증했다. 1억 행·4컬럼 기준 벤치마크는 정확한 집계와 기존 2 GiB RSS 기준을 통과했다(최대 1,025.98 MiB). 별도 4개 사용자 흐름/2개 프로세스 조회도 통과했다. 상세 조건과 실패→수정 기록은 [규모 검증](https://github.com/Shuhimer/prism/blob/main/docs/validation/scale.md)을 따른다. 이 결과를 임의의 300컬럼 운영 데이터·HTTP·다중 Pod 처리량 보장으로 확대하지 않는다.

Kubernetes 실행은 로컬 중첩 환경에서 overlay mount 제약과 `/dev/kmsg` 부재 때문에 kubelet을 시작하지 못했다. Docker의 실제 격리·출력 전달 테스트와 Kubernetes Job 설정/전달 코드 검증은 통과했지만, 실제 Kubernetes/CNI, IAM 및 외부 AI 제공자 연동은 대상 환경의 인수 항목이다.


최신 차트·분석 확장과 카탈로그47종/52종의 실제 실행·공유·UI 검증은 [추가 확장 검증 기록](https://github.com/Shuhimer/prism/blob/main/docs/validation/chart-analysis-followup.md)에 별도로 기록한다. 위의 기존34종 브라우저 결과를 최신47종 전체의 단일 실행으로 재명명하지 않는다.

### 차트·분석 재검토의 현재 경계

[추정치·구간과 분석 결과 비교](../product/chart-analysis-reassessment.md)는 새 forest와 기존 분석의 대비·방향·분포·생존·1차원 기능을 설명한다. [실제 검토 기록](https://github.com/Shuhimer/prism/blob/main/docs/validation/chart-analysis-reassessment.md)은 영역별 최대 30라운드와 연속 3회 PASS 종료 조건, 채택·제거 의견·조건부 설계 및 실행 범위를 구분한다.

전처리는 학습 범위에서 적합하는 재사용 가능한 원점·배율 단계와 표준화 단계로 구성한다. 큰 상수 이동이나 단위 변경으로 모델 목적함수가 달라지지 않도록 프레임·SQL 배치·CV·저장 후 예측·시나리오가 같은 의미의 변환을 사용한다. 평가 분할은 새로 만들지 않는다. 원본 행, 실제 처리 행, 평가 행, 표시 행을 구분하며 표시 한도로 통계 범위를 바꾸지 않는다.

새 좌표 변환을 포함한 저장 모델은 v2, 기존 저장 모델은 v1 읽기를 유지한다. 시나리오도 새 종류 봉투를 검증해 구버전 코드가 새 상태를 기존 원시 단위로 잘못 해석하지 않도록 한다. 데이터베이스 마이그레이션이나 추가 외부 서비스는 필요하지 않으며, API·worker는 같은 릴리스 이미지를 사용한다. 코드 함수 검증은 혼재 버전의 실제 Kubernetes 롤아웃 인수를 대체하지 않는다.

### 저장된 K-means 예측의 수치 범위

저장 모델의 중심·전처리는 유지하고, 일반 입력은 NumPy 최근접 중심 경로를 사용합니다. 거리 제곱의 오버플로·언더플로 또는 비교 정밀도가 위험한 행만 공통 항 `||x||²`를 제거한 표현을 정확한 Float64 기반 Decimal 비교로 확인합니다. 같은 거리의 선택 순서를 유지합니다. 임시 거리 작업 공간과 중복 행 캐시는 별도로 제한하며 기존 예측 배치를 사용합니다. 모델 재학습·새 스키마·원천 전체 Python 수집을 추가하지 않습니다. 예외적인 입력의 정확 비교 비용은 일반 경로와 다르므로 합성 배치 측정을 운영 SLA로 해석하지 않습니다.
