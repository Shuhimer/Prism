# 클러스터 용량과 배치 설계

[English](cluster-capacity.md) · 한국어

[설치 목차](../README.ko.md) · [운영 점검](../06-operations.ko.md)

운영할 데이터 크기와 동시 작업 수를 기준으로 노드·스토리지와 워커를 산정합니다. 아래 예시는 실제 데이터를 이용한 부하 시험의 시작점입니다.

## 용량 계획

아래는 **부하 시험을 시작하기 위한 예산 예시**이며 성능 보장이 아니다. 행 수뿐 아니라 컬럼 수·문자열 크기·Join 카디널리티·동시 작업 수를 측정해야 한다.

| 구간 | 시작 예시 |
| --- | --- |
| 로컬 기능 확인 | 4 CPU, RAM 8–16 GiB, SSD 여유 20 GiB 이상; 대용량 분석 제외 |
| 초기 운영 앱 노드 | 3 × 8 vCPU / RAM 32 GiB, 외부 관리형 DB·MQ·S3 사용 가정 |
| PostgreSQL | 4 vCPU / RAM 16 GiB / SSD 100–200 GiB부터 관측 |
| RabbitMQ | 운영 HA 구성 시 3 노드, 각 2 vCPU / RAM 4 GiB부터 관측 |
| S3 | 데이터·이전 버전·결과·백업을 합산; 초기 예산 1 TiB부터 산정 |
| 큰 배치 전용 노드 | 예: 32 vCPU / RAM 128 GiB; worker당 8–16 CPU / 32–64 GiB |
| worker scratch | 일반 기본 24 GiB; 큰 배치는 200–500 GiB 등 실측에 맞춰 증설 |

Pod를 늘리면 **동시 처리량**이 늘어난다. 단일 Polars 작업이 여러 Pod의 메모리를 합쳐 사용하는 것은 아니다. Parquet 조회는 필요한 객체 범위를 읽으며 프로세스별 RAM 캐시를 사용한다. 전체 파일을 요구하는 가져오기·변환과 spill은 여전히 로컬 디스크를 사용하므로 범위 캐시·staging 캐시·scratch·메모리·노드 디스크를 함께 조정한다. 기본 Helm 값은 1억 행 처리용 용량 설정이 아니다.

## 배포 전 자원 예산

[cluster-values.yaml](../examples/cluster-values.yaml)은 autoscaler를 끈 8개 앱 Pod의 **기능 검증용 시작 구성**이다. replica 수만으로 HA를 보장하지 않는다. API PDB(`maxUnavailable: 1`)는 기본 유지한다. worker/dispatcher PDB와 역할별 topology spread는 선택 설정이며 운영 예제에서는 켜져 있다. 기본 chart에서는 꺼져 있다. anti-affinity와 일반 앱 NetworkPolicy는 별도 운영 정책이다. replica 수와 soft spread만으로 노드/AZ 장애 복구를 보장하지 않는다.

| 구성요소 | 개수 | Pod당 CPU request / limit | Pod당 RAM request / limit | Pod당 ephemeral request / limit | scratch emptyDir cap |
| --- | ---: | --- | --- | --- | --- |
| API | 2 | 250m / 2 | 512Mi / 2Gi | 1Gi / 8Gi | 8Gi |
| interactive worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| batch worker | 2 | 1 / 2 | 2Gi / 4Gi | 10Gi / 24Gi | 24Gi |
| dispatcher | 2 | 100m / 1 | 128Mi / 512Mi | 미지정 / 미지정 | 1Gi |
| 합계: 상주 8개 | 8 | **4.7 / 14 CPU** | **9.25 / 21Gi** | **명시된 값만 42 / 112Gi** | **114Gi** |

scratch cap은 미리 확보되는 디스크 용량이 아니다. 컨테이너 로그·이미지 레이어·JDBC JAR·노드 시스템 예약도 별도로 필요하다. dispatcher에는 ephemeral request/limit가 없으므로 표의 112Gi가 전체 Pod의 강제 디스크 상한은 아니다. rollout은 각 Deployment에 `maxSurge: 1`, `maxUnavailable: 0`이므로 최대 4개 추가 Pod 자리도 필요하다. autoscaler를 켜면 최대 replica 기준으로 다시 계산한다.

임시/선택 자원은 위 합계에 포함되지 않는다.

- migration Job: CPU 100m/1, RAM 128Mi/256Mi(request/limit). maintenance Job: CPU 100m/1, RAM 256Mi/1Gi, scratch cap 1Gi.
- 자유 Python Job 1개: 두 컨테이너 합산 CPU request 300m / limit 3, RAM request 288Mi / 기본 limit 2176Mi(`2Gi + 128Mi`). executor `pythonPreparation.memory` 변경 시 다시 계산한다. `/tmp` 256Mi와 출력 최대값+1Mi의 메모리 emptyDir 사용량도 Pod 메모리 계획에 포함한다. 동시에 실행하는 Job 수만큼 증가하며 기존 batch worker 자원도 계속 사용한다.
- [platform.yaml](../examples/platform.yaml)의 PostgreSQL 3개 + RabbitMQ 3개는 추가 CPU request 6 / limit 18, RAM request 12 / limit 36Gi, PVC 합계 360Gi(3×100Gi + 3×20Gi)이다. operator·S3·Ingress·OIDC·모니터링 자원은 미포함이다. [SeaweedFS 평가 예제](../examples/seaweed-values.yaml)의 명시된 data PVC는 112Gi이며 외부 차트가 추가하는 자원/기본값은 렌더링해서 확인한다.

기능별 한도는 노드의 물리적 여유와 함께 설정한다. 예제는 업로드 한도를 1GiB(`runtime.maxUploadBytes: 1073741824`)로 낮춰 시작한다. 앱 기본 5GiB 한도로 올리려면 처리 중 동시 파일·spill 여유를 먼저 확보한다. 예제의 `runtime.cacheBytes: 2147483648`은 **전체 객체 staging cache**의 2GiB 예산이다. Parquet 조회의 range cache와 쿼리 메모리·spill·업로드/내보내기 파일까지 포함한 총 RAM/디스크 제한이 아니다. 범위 읽기를 사용해도 CSV/Excel/연결 파일 staging은 전체 객체를 저장할 수 있다. `PRISM_RANGE_BLOCK_BYTES`(기본 1MiB), `PRISM_RANGE_CACHE_BYTES`(기본 64MiB), `PRISM_SOURCE_SCHEDULE_SECONDS`(기본 5초)는 현재 별도 chart values 키가 없으며 필요한 경우 `runtime.existingSecret` 환경변수로 지정한다. 실제 range cache 최소 예산은 block 크기다. 단일 작업에서 메모리가 부족하면 해당 워커의 메모리와 spill 디스크 사용량을 함께 확인한다.

## 워커 병렬 처리

Helm 워커는 시작할 때 컨테이너의 CPU·메모리 한도를 읽어 Celery prefork 프로세스 수를 정한다. 독립적인 작업은 여러 자식에서 동시에 실행하고, 각 자식에서는 Polars가 할당된 스레드로 Parquet를 읽고 집계한다. 기본 설정에서 **2 CPU·4 GiB**는 **1프로세스 × 2스레드**, **8 CPU·16 GiB**는 **4프로세스 × 2스레드**가 된다. 작업이 1개뿐이면 그 작업을 맡은 프로세스만 실행한다. 워크스페이스별 실행 한도와 큐에 대기 중인 작업 수도 실제 동시 처리량에 영향을 준다.

| 운영 목적 | 워커별 Helm 값 |
| --- | --- |
| 여러 사용자의 짧은 조회를 동시 처리 | `workers.interactive.maxProcesses`로 프로세스 상한 설정. 기본 4 |
| 대형 배치 하나에 CPU와 메모리 집중 | `workers.batch.maxProcesses: 1` |
| 동시 실행 작업당 메모리 여유 확대 | `workers.batch.processMemoryMiB` 또는 `workers.interactive.processMemoryMiB`를 실측 RSS 기준으로 높임. 기본 3072 |

워커는 관리자 프로세스 등을 위한 여유를 뺀 뒤 메모리와 CPU 양쪽에 들어가는 프로세스 수를 선택한다. 작업당 메모리 값은 동시성 산정 기준이다. 작업 하나가 이 값을 초과할 수 있으며, RSS가 자식 예산을 넘으면 **작업이 끝난 뒤** 자식을 교체한다. 컨테이너 전체의 강제 한도는 Kubernetes 메모리 limit이다. DuckDB 쿼리의 기본 메모리 설정은 256MB이며 세션별로 적용된다. 메모리·scratch 공간이 작은 환경에서는 Pod 수나 동시성을 올리기 전에 대표 데이터로 RSS, 임시 디스크, 대기 시간을 확인한다.

## 노드 분산·drain·dispatcher 진행 감시

`workers.interactive.podDisruptionBudget`, `workers.batch.podDisruptionBudget`, `dispatcher.podDisruptionBudget`는 `{enabled: true, maxUnavailable: 1}`로 켤 수 있다. 단일 replica에서도 자발적 drain을 영구 차단하지 않도록 `minAvailable: 1`을 기본 강제하지 않는다. 반대로 replica 1개일 때 `maxUnavailable: 1`은 일시 중단을 허용하므로 무중단이 필요하면 최소 2개와 노드 여유를 확보한다. PDB는 비자발적 노드 장애나 Deployment rollout의 가용성 보장이 아니다.

`scheduling.topologySpread.enabled: true`는 release/역할별 Pod를 기본 `kubernetes.io/hostname`, `maxSkew: 1`, `ScheduleAnyway`로 분산 권장한다. `topologyKey`를 `topology.kubernetes.io/zone`으로 바꿀 수 있으며 노드 라벨을 먼저 확인한다. `DoNotSchedule`은 가용 노드/zone이 부족할 때 Pod Pending을 만들 수 있다. hard 배치 조건은 대상 클러스터에서 검증한 뒤 적용한다.

worker `terminationGracePeriodSeconds`의 기본은 `runtime.taskTimeLimit + 60`, dispatcher는 60초다. worker별 값을 직접 지정할 수 있지만 실제 최대 작업·idle AI 응답·Python Job 정리 시간보다 짧으면 warm shutdown이 끝나기 전에 강제 종료될 수 있다. 유한 grace 안에서 끝나지 않은 작업은 lease와 멱등 실행 경로로 복구해야 한다. 노드 drain에서는 신규 작업 수신 중단, 실행 중 작업 완료/복구, 중복 결과 없음까지 확인한다.

`dispatcher.probes.enabled` 기본값은 true다. startup/readiness는 `app.cluster.dispatcher_health`가 마지막 반복 완료 시각을 검사한다. 외부 의존성 오류로 정상 재시도하는 동안 liveness 재시작을 일으키지 않는다. 반복 자체가 멈추면 readiness가 실패한다. `livenessEnabled`는 기본 false이며 활성화 전 가장 긴 정상 반복 시간을 측정하고 `livenessMaxAgeSeconds`(기본 300)를 충분히 크게 설정한다. source 갱신 스레드나 outbox 성공률은 이 파일 probe 범위가 아니므로 별도 backlog/갱신 지표로 확인한다. startup은 5초 간격 60회, liveness를 켠 경우 30초 간격 3회 실패 후 재시작한다.

## 네트워크와 스토리지

| 출발지 | 목적지 | 용도 |
| --- | --- | --- |
| 사용자 | HTTPS Ingress/프록시 443 | 웹·API·로그인 |
| 인증 프록시 | API Service 80, IdP 443 | 인증된 요청 전달 |
| API/worker/dispatcher | PostgreSQL 5432, RabbitMQ 5671/5672, S3 HTTPS | 메타데이터·작업·파일; 구성요소별 최소 권한 적용 |
| API/worker | IdP JWKS, 선택 모델 API·데이터 원본 | 토큰 검증 및 선택 연동 |
| 보고서 worker | SMTP 587/465 | 선택 예약 발송 |
| batch worker | Kubernetes API | Python Job 사용 시에만 |

DNS·인증서 갱신·레지스트리 pull 경로도 허용한다. RabbitMQ management 15672, DB, S3 관리 콘솔은 일반 사용자에게 공개하지 않는다. 자체 CA는 OS/드라이버 trust store에 배포하며 TLS 검증을 끄지 않는다. 현재 chart에 임의 `extraVolumes`/`extraEnv`를 추가하면 자동으로 사용되는 것은 아니다. CA·ADC 파일·SFTP known_hosts 등의 파일 마운트는 명시적인 chart 확장 또는 검토한 post-render/Kustomize 패치가 필요하다.

이미지와 chart는 UID/GID **10001:10001**, non-root, 읽기 전용 루트로 실행한다. chart의 scratch init container가 `emptyDir`에 `/scratch/tmp`를 만들고 Pod `fsGroup: 10001`을 설정한다. 추가 PVC/호스트 마운트도 이 ID의 접근 권한을 충족해야 하며 CSI의 fsGroup 동작을 확인한다. 일반 API/worker는 공유 파일시스템 없이 S3와 임시 캐시를 사용한다. **자유 Python Kubernetes executor만 전용 RWX PVC가 필요하다.** 일반 worker의 `emptyDir`은 재시작 시 사라져도 되는 캐시이며 영속 저장소 대신 사용할 수 없다.

## 확장 전 확인

chart 기본값은 API HPA가 켜져 있지만 이 장의 `cluster-values.yaml` 예시는 HPA·Ingress·maintenance를 끈다. 예시대로 설치한 뒤 필요한 의존성을 확인하고 명시적으로 활성화한다. API HPA는 Metrics Server 설치 후 `api.hpa.enabled: true`로 켠다. worker 자동 확장은 KEDA 설치 후 `keda.enabled: true`로 켠다. 수동 replicas 제어와 autoscaler를 동시에 운영하지 않는다. `runtime.workspaceRunningInteractive`, `workspaceRunningBatch`, `maxWorkspaceJobs`, `maxGlobalJobs`와 DB 연결 수를 함께 계획한다.

기본 replica 8개(API 2, worker 4, dispatcher 2)의 앱 리소스 요청 합은 약 **4.7 CPU / 9.25 GiB RAM / 42 GiB ephemeral-storage**이며 기반 서비스·시스템 Pod·migration·rolling update 여유는 별도다. 이 값은 노드 최소 사양이나 큰 데이터 작업의 메모리 보장이 아니다. 기본 `runtime.cacheBytes`는 8 GiB, worker scratch는 24 GiB다. 현재 Parquet 조회는 S3 range read를 사용하므로 8 GiB 전체 객체 캐시보다 큰 Parquet라는 이유만으로 조회가 차단되지는 않는다. 업로드·포맷 변환·가져오기·결과 물질화는 로컬 staging/spill과 해당 실행 경로의 캐시 공간이 여전히 필요하다. 여러 Pod를 늘리기 전에 단일 최대 작업이 들어갈 메모리·캐시·spill 공간부터 확보한다. `PRISM_DB_POOL_SIZE`는 프로세스별 한도이므로 worker 자식 프로세스·migration·모니터링 여유까지 DB 연결 예산에 반영한다.

작업 알림을 받는 PostgreSQL 연결을 dispatcher replica당 하나씩 추가로 확보한다. 작업이 실행 가능해지거나 실행 슬롯이 비었을 때 알림을 받으려면 직접 연결하거나 세션 풀링을 사용한다. dispatcher는 누락된 알림과 지연된 재시도도 처리할 수 있도록 영속 outbox를 1초 간격으로 조회한다.

설치 후 [운영 인수 검사](../06-operations.ko.md)를 완료한다. 로컬 SQLite 데이터를 cluster로 자동 이전하는 설치 절차는 없으며 데이터 재등록/별도 이관 계획이 필요하다.
