# 클러스터 아키텍처

[English](cluster.md) · 한국어

클러스터 모드는 FastAPI, outbox 디스패처, 대화형 Celery 워커와 배치 Celery 워커를 각각 별도의 Kubernetes Deployment에서 실행한다. 기본 Helm 차트의 시작 복제본은 역할별 2개이며 API HPA의 최소 복제본도 2개다. PostgreSQL, RabbitMQ, S3 호환 스토리지, OIDC 인증 제공자와 프록시는 별도로 설치한다. [클러스터 설치](../install/02-cluster.ko.md) · [기반 서비스](../install/03-platform.ko.md)

```mermaid
flowchart LR
  Browser["브라우저"] --> Proxy["OIDC 프록시"]
  Proxy --> API["FastAPI"]
  API --> DB[("PostgreSQL · 카탈로그, 작업, outbox")]
  API --> S3[("S3 · 입력, Parquet, 내보낸 파일")]
  DB --> Dispatcher["Outbox 디스패처"]
  Dispatcher --> MQ["RabbitMQ"]
  MQ --> Interactive["Celery · prism.interactive"]
  MQ --> Batch["Celery · prism.batch"]
  Interactive --> DB
  Batch --> DB
  Interactive --> S3
  Batch --> S3
```

PostgreSQL에 작업 상태, 대시보드 리비전, ACL, 카탈로그 데이터를 저장한다. RabbitMQ는 내구성을 갖춘 quorum 큐로 작업 메시지를 전달한다. Celery는 자체 결과 백엔드를 사용하지 않으며, ACK는 실행 이후에 보내고 prefetch multiplier는 1로 설정하며 워커를 잃으면 메시지를 다시 전달한다. API와 워커 인스턴스는 자체 임시 디스크를 사용한다. 일반 데이터 처리에는 고정 세션이나 공유 파일시스템이 필요 없다. Kubernetes에서 선택 기능인 자유 작성 Python을 실행할 경우 파일 전달을 위한 전용 RWX 볼륨이 필요하다. [큐 설정](../../backend/app/cluster/queue.py) · [Python 실행 환경](../install/reference/python-executor.ko.md)

## 작업 접수, 전달, 복구

1. API는 데이터셋 버전을 고정한다. 새 작업과 outbox 항목은 같은 PostgreSQL 트랜잭션에서 커밋한 뒤 비동기 접수를 응답한다. 파일 업로드는 S3에 입력 파일을 준비한 뒤 작업을 생성한다. 워크스페이스 내에서 같은 요청에 같은 `Idempotency-Key`를 사용하면 기존 작업을 반환한다. 요청 내용이 다른데 같은 키를 재사용하면 HTTP 409를 반환한다.
2. 디스패처는 outbox 예약을 커밋하고 트랜잭션 밖에서 메시지를 발행한 뒤 브로커 확인을 받아 전달 완료를 기록한다. 실행 가능한 작업이 있으면 PostgreSQL 알림이 디스패처를 깨운다. 디스패처마다 알림용 세션을 한 개 사용한다. 알림을 놓치거나 지연된 재시도를 처리하기 위해 복구 순회가 끝나면 1초 뒤 outbox를 다시 조회한다.
3. 워커는 원자적으로 작업 실행권을 확보한다. 증가하는 시도 번호로 쓰기와 완료 권한을 제한한다. 기본 임대는 90초이며 5초 간격으로 갱신을 시도한다. 복구 가능한 작업은 기본적으로 최대 세 번 실행한다. 관리형 소스 새로고침과 버전 2 Agent 프롬프트 추천의 재시도 규칙은 별도다. 메시지 유실에 대비해 디스패처는 오래 대기한 작업을 다시 발행한다.
4. 작업 완료와 새 데이터셋 메타데이터 공개는 함께 커밋한다. 중복 전달로 계산이 반복되거나 참조되지 않는 객체가 남을 수 있지만, 현재 실행권을 검사하므로 이전 시도가 현재 결과를 덮어쓸 수 없다. 참조를 확인하는 가비지 수집이 조건에 맞는 객체를 정리한다. [작업 저장소](../../backend/app/cluster/repository.py) · [디스패처](../../backend/app/cluster/dispatcher.py) · [보존과 보고](../operations/retention-reporting.md)

차트, 차트 미리 보기, 표 조회는 `prism.interactive`에서 처리한다. 가져오기, 분포, 조인, 분석, 전처리, 파일 내보내기 등 다른 작업은 `prism.batch`에서 처리한다. API는 메타데이터, 인가, 작업 상태 조회를 직접 처리할 수 있다. 일반 작업의 강제 종료 한도는 대화형 120초, 배치 3,600초다. 스트리밍 AI 작업은 별도의 시간 제한을 적용한다. 기본 접수 한도에는 대기 중이거나 실행 중인 작업을 합산하며, 워크스페이스별 20개, 전체 1,000개, 워크스페이스 내 사용자별 10개다. 워크스페이스마다 각 큐에서 기본 동시 실행 슬롯 1개와 실행 크레딧 8개를 사용한다. 크레딧은 연산 단위를 제한하며 실제 메모리 제한과 별개다. [큐 경로와 접수](../../backend/app/cluster/repository.py) · [스케줄링](../../backend/app/cluster/scheduling.py)

## 인증과 데이터 접근

- 신뢰하는 OIDC 프록시가 브라우저 세션을 만들고 API에 bearer JWT를 전달한다. API는 RS256과 ES256을 허용하며 발급자, 대상, 만료 시각, 주체를 검증한다. 서명된 소속 정보로 선택한 워크스페이스에 접근할 수 있는지 확인한다. 기본 워크스페이스 클레임이 없으면 주체를 기본 워크스페이스로 사용한다. 프록시는 로그인, 로그아웃, CSRF 방어를 담당한다. 서비스는 인증된 API 응답에 `Cache-Control: no-store`를 설정하고 변경 요청에 Origin이 포함되면 검사한다. [인증과 외부 진입점](../install/03-platform.ko.md#인증과-외부-진입점) · [인증 미들웨어](../../backend/app/cluster/auth.py)
- 데이터셋의 기본 접근 경계는 워크스페이스다. Prism은 계정 활성 여부, 역할, 기능별 자원에 대한 권한을 검사한다. 작업을 실행하거나 결과를 다시 조회할 때 관련 권한을 재검사한다. 대시보드에는 자체 ACL과 리비전 검사가 적용된다. 인증된 외부 수신자는 공유 권한으로 허용된 필드만 표시하는 대시보드 보기를 받는다. 데이터셋 권한은 워크스페이스 단위이며 데이터셋별 행 수준 보안을 제공하지 않는다. [계정과 역할](../product/accounts.ko.md) · [공유 구현](../../backend/app/cluster/shared_boards.py)
- 비공개 버킷에 워크스페이스별 해시 접두사로 객체를 저장한다. API는 권한을 확인한 뒤 완료된 파일 내보내기에 5분짜리 서명 URL을 발급한다. 이 URL의 소지자는 만료될 때까지 파일에 접근할 수 있다. 선택 기능인 직접 업로드는 서버에서 생성한 multipart 세션과 서명된 파트 URL을 사용한다. 완료 시 세션 소유권, 파트, 객체 크기를 확인한다. [객체 스토리지](../../backend/app/cluster/blobs.py) · [직접 업로드](../../backend/app/cluster/uploads.py)

## Parquet 범위 읽기와 디스크 스테이징

Polars와 DuckDB는 조회와 프로파일링에 S3 Parquet의 고정된 버전에서 필요한 바이트 범위를 읽는다. 요청에는 ETag 조건과 가능한 경우 버전 ID가 포함된다. Prism은 응답 범위, 길이, 객체 식별 정보를 검증한다. Polars는 필요한 열을 Arrow 레코드 배치로 읽고 Polars 필터를 적용한다. DuckDB는 현재 실행 범위에서만 유효한 불투명한 읽기 전용 핸들을 사용한다. 기본 캐시는 프로세스당 64 MiB이며 블록 크기는 1 MiB다. 이 한도는 캐시된 블록에 적용된다. 디코딩 배치, 엔진 메모리, spill은 별도로 산정한다.

업로드 변환과 inbox 가져오기처럼 전체 파일이 필요한 작업은 로컬 디스크에 파일을 준비할 수 있다. 스테이징 캐시 기본값은 8 GiB다. 업로드, 중간 파일, spill, 내보낸 파일은 별도 임시 공간을 사용할 수 있다. Helm의 워커 Pod당 기본 임시 공간 상한은 24 GiB다. 클러스터 inbox는 해당 워크스페이스 접두사 아래의 단일 파일을 가져온다. 클러스터로 옮길 때 로컬 카탈로그와 대시보드는 별도 이전이나 재등록이 필요하다. [범위 읽기 구현](../../backend/app/cluster/ranged.py) · [스토리지와 워크로드 용량 산정](../install/reference/cluster-capacity.ko.md)

## 배포와 검증

Helm 마이그레이션 Job은 설치 또는 업그레이드 전에 PostgreSQL 마이그레이션 원장을 적용한다. API 준비 상태는 데이터베이스 스키마와 S3를 검사하므로 브로커 장애 중에도 API가 준비되어 있으면 outbox로 작업을 접수할 수 있다. 디스패처 프로브는 루프 진행을 확인한다. 기본 API HPA는 복제본 2~10개를 사용한다. 선택 기능인 KEDA는 기본 차트 설정에서 워커 풀마다 2~12개의 복제본을 사용한다. CPU 2개와 메모리 4 GiB가 있는 워커 Pod는 Celery 자식 프로세스 1개와 Polars 스레드 2개로 시작한다. 자식 프로세스 한 개가 작업 전체를 실행하므로 Pod를 늘리면 동시 실행 수가 늘고 단일 작업의 메모리 한도는 워커 자원에 따른다. [Helm 기본값](../../deploy/helm/prism/values.yaml) · [운영](../install/06-operations.ko.md)

별도로 활성화하는 테스트는 PostgreSQL, RabbitMQ, S3 호환 스토리지를 사용하여 여러 프로세스의 동작을 검증한다. Kubernetes 배치와 노드 drain, 프록시·스토리지 연결, 브로커 quorum 복구, 워크로드 지연은 배포 대상 환경에서 인수 검사로 확인한다. 과거 용량 측정 기록에는 데이터셋의 구조, 동시 실행과 메모리 범위가 명시되어 있다. [클러스터 테스트](https://github.com/Shuhimer/Prism/tree/master/backend/tests/cluster) · [운영 인수](../install/06-operations.ko.md) · [규모 측정](https://github.com/Shuhimer/Prism/blob/master/docs/validation/scale.md) · [이전 클러스터 검토](https://github.com/Shuhimer/Prism/blob/168065440f25eb8834d6b195424d143385e658b7/docs/architecture/cluster.md)
