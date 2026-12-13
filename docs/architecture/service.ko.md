# Prism 서비스 아키텍처

[English](service.md) · 한국어

| 구성 요소 | 책임 |
| --- | --- |
| React 및 TypeScript | 홈, 워크스페이스, 보고 화면을 제공한다. API 응답으로 차트, 가상화 표, 대시보드 상호작용을 렌더링한다. |
| FastAPI | 경로를 조립하고 요청을 인가한다. 카탈로그를 조회해 메타데이터나 동기 실행 결과를 반환하고, 해당하는 연산은 백그라운드 작업으로 접수한다. |
| 실행 계층 | 데이터셋 버전을 고정하고 필터를 적용하며 연산에 사용할 엔진을 선택한다. 기본 엔진은 Polars다. 일부 SQL 연산, 확장 차트, 디스크 spill이 가능한 연산은 DuckDB를 사용한다. |
| 저장소 | 로컬 모드는 SQLite와 로컬 파일에 상태를 저장한다. 클러스터 모드는 PostgreSQL에 카탈로그, 접근 규칙, 리비전, 작업, outbox, 작은 결과를 저장한다. 불변 Parquet 버전과 업로드 입력, 파일 내보내기는 S3 호환 스토리지에 저장한다. |

## 배포 모드

**로컬**(`DATA_VIZ_MODE=local`)은 한 API 프로세스와 프로세스 안의 제한된 스레드 큐를 사용한다. 워크스페이스는 각자의 로컬 카탈로그와 파일을 사용한다. 같은 인스턴스에 연결한 브라우저는 하나의 서비스 ID를 공유한다. 재시작하면 로컬 작업이 중단될 수 있다. 여러 API 프로세스에서 메모리 큐를 공유할 수 없다. [로컬 설치](../install/01-local.ko.md)

**클러스터**(`DATA_VIZ_MODE=cluster`)에서는 API, 디스패처, Celery 워커 풀이 각각 실행된다. 인스턴스는 PostgreSQL과 객체 스토리지를 공유하며 임시 디스크는 따로 사용한다. 디스패처는 PostgreSQL outbox에 기록된 작업 ID를 RabbitMQ에 발행한다. 워커는 실행 권한을 확보하고 PostgreSQL에서 작업 상태를 갱신한다. 워커 프로세스를 늘리면 더 많은 작업을 동시에 처리할 수 있다. 각 작업은 워커 프로세스 한 개의 스레드와 메모리로 실행된다. [클러스터 아키텍처](cluster.ko.md)

## 조회와 결과의 범위

브라우저는 차트 집계, 선택한 점 또는 표의 한 페이지를 요청한다. 프런트엔드는 시각화, 보조 작업, 메타데이터 요청을 각각 별도 큐에서 최대 4개, 2개, 4개씩 동시에 처리한다. 이 한도는 브라우저 클라이언트별로 적용하며 백엔드의 작업 접수 및 자원 제한도 별도로 적용한다.

응답 크기에 제한이 있더라도 연산에는 필터 범위 전체의 스캔, 그룹화 또는 정렬이 필요할 수 있다. 차트와 분석 결과에는 실행 엔진과 관련 입력 범위, 사용한 경우 표본 또는 근사 정보가 기록된다. 산점도·버블 차트 전체 표시의 기본 한도는 20만 점이다. 전체 표시 요청이 한도를 넘으면 서버가 거절한다. [결과 계약](../product/result-contracts.ko.md) · [용량 산정](../install/reference/cluster-capacity.ko.md)

## 구현 경계

| 영역 | 소스 |
| --- | --- |
| HTTP 앱 조립과 수명주기 | [`main.py`](../../backend/app/main.py), [`bootstrap/`](../../backend/app/bootstrap/) |
| 워크스페이스 경로와 상태 | [`main.tsx`](../../frontend/src/main.tsx), [`WorkspaceApp.tsx`](../../frontend/src/WorkspaceApp.tsx) |
| API와 워커가 공유하는 기능 로직 | [데이터셋](../../backend/app/features/datasets/), [대시보드](../../backend/app/features/dashboards/), [시각화](../../backend/app/features/visualization/) |
| 실행 엔진과 스냅샷 접근 | [`execution.py`](../../backend/app/execution.py), [`storage.py`](../../backend/app/storage.py) |
| 로컬 작업 실행과 클러스터 조정 | [`jobs.py`](../../backend/app/jobs.py), [`cluster/`](../../backend/app/cluster/) |
| 선택 기능인 AI와 자유 작성 Python | [Agent 아키텍처](ai-agent.md), [Python 실행 환경 설정](../install/reference/python-executor.ko.md) |

## 검증

아키텍처 테스트는 실행 모듈과 워커의 테스트 모듈 및 HTTP 진입점 의존 여부와 시각화 코드의 의존 경계를 검사한다. 별도로 활성화하는 클러스터 테스트에서는 PostgreSQL, RabbitMQ, S3를 독립 프로세스와 연결한다. 대상 환경의 인증 제공자, 네트워크, Kubernetes 배치, 장애 조치, 부하는 운영 인수에서 확인한다. [아키텍처 테스트](https://github.com/Shuhimer/Prism/blob/master/backend/tests/contracts/test_architecture.py) · [개발 테스트](../development/testing.md) · [운영 인수](../install/06-operations.ko.md)

<a id="이번-점검의-실행-검증"></a>

이전 검토에서 사용한 실행 환경과 테스트 수치는 당시 기록에 있다. [Git 이력의 서비스 검토](https://github.com/Shuhimer/Prism/blob/168065440f25eb8834d6b195424d143385e658b7/docs/architecture/service.md) · [검증 기록](https://github.com/Shuhimer/Prism/blob/master/docs/validation/README.ko.md) · [아키텍처 결정](decisions/README.ko.md)
