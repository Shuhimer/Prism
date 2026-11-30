# Python 전처리 실행 환경

[English](preparation-runtime.md) · 한국어

[Python 노드 사용법](preparation-python.ko.md) · [선택 기능 설치](../install/05-options.ko.md)

## 로컬 실행 설정

```bash
docker build -t prism-python-preparation:0.1 deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:0.1
```

설정 후 로컬 API를 재시작한다. 서비스 계정에 로컬 Docker daemon 접근 권한이 있어야 한다. Docker daemon 권한은 신뢰하는 백엔드에만 부여하며 사용자 컨테이너에는 소켓을 마운트하지 않는다. Docker bind 경로가 동일한 호스트에서 보이는 로컬 실행용 구성이다. 운영 Kubernetes에서는 아래 Job 방식을 사용한다.

컨테이너는 non-root, 읽기 전용 루트 파일시스템, capabilities 제거, privilege escalation 차단, PID 64개 제한, CPU 2개·메모리 2GB 제한, 네트워크 없음으로 실행한다. 입력 디렉터리는 읽기 전용으로 제공하고, 출력은 실행별 임시 저장소에서 회수한다. 서비스 자격증명·호스트 환경변수·클러스터 토큰을 전달하지 않는다. Python 실행 제한 시간은 기본 60초이며 UI에서 1~3,600초로 변경한다. 입력 스냅샷 준비와 결과 검증·프로필 생성 시간은 이 Python 실행 시간에 포함되지 않는다.

## Kubernetes

실행 이미지를 레지스트리에 업로드하고 dedicated RWX PVC를 준비한다. 예:

```yaml
pythonPreparation:
  enabled: true
  image: registry.example.com/prism-python-preparation@sha256:REPLACE_WITH_DIGEST
  existingClaim: prism-python-preparation
  memory: 2Gi
  maxOutputBytes: '1073741824'
  runtimeClassName: '' # 환경에 설치한 gVisor/Kata RuntimeClass 사용 권장
```

Helm은 배치 워커에만 공유 PVC와 Kubernetes API 토큰을 제공하고 Job 생성·조회·삭제 RBAC를 설치한다. 실제 사용자 코드는 별도 Job에서 실행하며 서비스 토큰을 마운트하지 않는다. 해당 실행의 input/output 하위 디렉터리만 마운트하고, read-only root/non-root/seccomp/capability 제한·CPU/메모리/ephemeral-storage 제한·active deadline·재시도 0·완료 후 TTL을 설정한다. 사용자 Job의 모든 ingress/egress를 차단하는 NetworkPolicy도 포함한다. `imagePullSecrets`는 차트의 기존 설정을 따른다.

운영자는 CNI가 NetworkPolicy를 실제로 강제하는지, 다른 허용 정책이 사용자 Job에 적용되지 않는지, 런타임 격리와 PVC의 UID/GID 10001 쓰기 권한을 확인해야 한다. hostile multi-tenant 코드를 운영한다면 sandbox RuntimeClass/별도 실행 노드를 사용한다. 대상 클러스터에서 실행 이미지·PVC·네트워크 정책을 함께 검증한다.

출력 Parquet 파일의 기본 한도는 1GiB(`PRISM_PYTHON_PREP_MAX_BYTES`), 컨테이너 메모리는 `PRISM_PYTHON_PREP_MEMORY`로 조정한다. 파일 한도는 실행 중 모든 임시 파일의 합계 할당량을 뜻하지 않는다. 전용 PVC의 용량·quota·모니터링이 필요하다. Kubernetes는 워커가 강제 종료되어도 Job deadline으로 실행을 종료하지만 공유 PVC의 고아 staging 디렉터리는 남을 수 있다. 로컬 Docker에서는 워커가 정상 동작할 때 외부 대기 시간 초과로 컨테이너를 제거하고, 워커 종료 후에는 컨테이너 내부 부모 프로세스의 timeout에 의존한다. 악의적 코드가 이 부모를 중단시키는 경우까지 보장하지 않으므로 로컬 Docker는 신뢰하는 개발 사용자용으로 한정하고, 남은 prism-prep-* 컨테이너를 운영자가 종료한다. 활성 Job이 없는 것을 확인한 뒤 오래된 `run-*` 디렉터리를 정리한다. 이 디렉터리에는 일시적인 원본 복사와 사용자 코드가 있으므로 접근·보존 정책을 적용한다.

## 출력 저장소와 이미지 업그레이드

사용자 Python 컨테이너는 호스트/PVC에 쓰기 가능한 경로를 갖지 않습니다. Docker의 `/output`은 `PRISM_PYTHON_PREP_MAX_BYTES`에 메타데이터용 1 MiB를 더한 tmpfs이며, inode는 최대 4,096개입니다. `/tmp`는 별도로 256 MiB로 제한됩니다. Kubernetes는 같은 바이트 한도의 메모리 emptyDir를 사용하며 컨테이너 메모리 사용량에도 포함됩니다. 용량 부족이나 OOM으로 실패하면 데이터셋을 게시하지 않습니다.

Docker는 runner를 잠시 유지하고 `docker exec`로 결과를 읽습니다. Kubernetes의 별도 전달 컨테이너만 출력 PVC에 쓸 수 있으며, 사용자 출력은 읽기 전용으로 접근합니다. 두 방식 모두 심볼릭 링크가 아닌 일반 파일 `result.parquet`과 `status.json`만 복사합니다. 복사 중에도 결과 크기 제한과 상태 파일 8 KiB 제한을 검사하고, 완료된 복사본만 원자적으로 게시합니다. 다른 임시 파일은 컨테이너/Job과 함께 제거됩니다. 이는 실행별 출력 제한으로, 동시 실행 메모리·입력 복사본·보관 결과를 위한 전체 용량 계획은 별도로 필요합니다.

**업그레이드 시 `deploy/python-preparation/Dockerfile`로 실행 이미지를 다시 빌드하고 API/worker와 함께 갱신해야 합니다.** 이전 runner 이미지는 새 결과 전달 프로토콜을 지원하지 않습니다. 실제 Docker에서 Polars/pandas, 다중 파일 용량 초과, 심볼릭 링크 차단을 검증했습니다. Kubernetes는 생성 Job 설정과 전달 코드의 단위 테스트를 검증했으며 실제 대상 클러스터의 실행·CNI 차단은 배포 인수에서 확인해야 합니다.

## 설치 후 검증

- `backend/tests/data/test_preparation.py`: 단계 순서·원본 보존·수식 차단·형 변환 실패·표본/전체 차이·350컬럼 미리보기·HTTP 작업 흐름·Kubernetes Job 계약.
- `PRISM_RUN_PYTHON_CONTAINER_TESTS=1`: 실제 Docker에서 GUI → Python → GUI 혼합 흐름과 실패 시 중간 결과 정리, pandas/Polars 결과, 원본 쓰기 차단, non-root·소켓/환경변수 차단·네트워크 차단, timeout/코드 실패 시 미게시 검사.
- `backend/tests/cluster/test_preparation_cluster.py`: 실제 PostgreSQL/S3에서 원본 갱신 중 제출 버전 유지, 원자적 게시, 두 번째 소스 갱신의 버전 고정과 권한 회수, workspace 격리.
- `scripts/preparation-qa.py`: 실제 로컬 API에서 304컬럼 입력 + 두 번째 데이터셋 → GUI/Join/Concat/분기 → 4개 출력(80/80/160/40행)을 검증한다. 노드 이동·미리보기·전체 실행·설정 다운로드·양 테마·모바일도 검사한다.

- `backend/tests/ai/test_preparation_agent.py`: 메타데이터 도구 → GUI/Python 초안, 실행 없는 적용 계약, SQL 소스 그룹·권한·비밀 제외를 검사한다. 외부 모델 응답은 모의 응답을 사용한다.
- 브라우저 Agent 검증은 결정적 모의 응답으로 코드 채우기·오래된 제안 차단·대화 유지·적용 시 미실행을 확인한다. 실제 외부 모델의 응답 품질·연결 검증은 별도이다.

Kubernetes 실행은 Job 계약 검사와 Helm 렌더링으로 검증한다. 실제 운영 클러스터의 이미지 pull·RWX 동작·NetworkPolicy 강제·장애 복구 인수는 별도이다.
