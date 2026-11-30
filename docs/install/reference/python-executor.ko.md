# 격리 Python 전처리 설정

[English](python-executor.md) · 한국어

[설치 목차](../README.ko.md) · [선택 기능](../05-options.ko.md)

사용자가 작성한 pandas·Polars 코드를 실행할 환경을 설치합니다. 개인 PC는 Docker 실행기, 팀 서비스는 Kubernetes Job 실행기를 사용합니다.

GUI 계산·치환·Join·Concat·DAG는 별도 Airflow 없이 동작한다. 자유 pandas/Polars 코드 실행만 격리 executor가 필요하다.

## 로컬 Docker executor

호스트에서 실행하는 API와 Docker daemon이 같은 파일 경로를 볼 수 있는 구성을 사용한다.

```bash
docker build -t prism-python-preparation:local deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:local
# 기본 소켓이 다를 때만 실제 daemon 경로 지정:
# export PRISM_PYTHON_DOCKER_HOST=unix:///actual/path/docker.sock
make api
```

API 서비스 계정에 Docker 실행 권한이 필요하다. 이는 강한 호스트 권한이므로 신뢰하는 로컬 백엔드에만 부여한다. 앱 컨테이너에 docker.sock만 마운트해서 같은 구성이 된다고 가정하지 않는다. 사용자 실행 컨테이너에는 소켓·서비스 자격증명을 전달하지 않는다.

## Kubernetes executor

1. executor 이미지를 빌드하고 worker가 pull할 수 있는 레지스트리에 push한다.
2. 전용 **ReadWriteMany** PVC를 생성한다. 관리형 NFS/EFS/Filestore/CephFS 등 CSI와 StorageClass가 먼저 있어야 한다.
3. PVC가 UID/GID 10001에 쓰기 가능하게 구성하고 용량/쿼터를 지정한다. RWO 디스크로 다중 노드 batch worker를 연결하지 않는다.
4. NetworkPolicy를 실제로 집행하는 CNI를 확인한다. 신뢰할 수 없는 사용자 코드에는 별도 sandbox RuntimeClass(gVisor 등)를 설치·검증한다.

```bash
docker build -t "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG" deploy/python-preparation
docker push "$PRISM_REGISTRY/prism-python:$PRISM_RELEASE_TAG"
```

PVC 예:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prism-python-work
  namespace: prism
spec:
  accessModes: [ReadWriteMany]
  storageClassName: REPLACE_WITH_RWX_STORAGE_CLASS
  resources:
    requests:
      storage: 100Gi
```

values 추가:

```yaml
pythonPreparation:
  enabled: true
  image: registry.example.com/analytics/prism-python:REPLACE_WITH_COMMIT_SHA
  existingClaim: prism-python-work
  memory: 2Gi
  maxOutputBytes: '1073741824'
  runtimeClassName: '' # 설치된 sandbox runtime 이름으로 교체 가능
```

chart는 **batch worker에만** `/python-preparation` PVC와 Kubernetes service-account token을 마운트합니다. Role/RoleBinding은 namespace의 `batch/jobs`에 `create,get,delete` 권한을 부여합니다. 사용자 Job에는 service-account token을 마운트하지 않습니다. 생성 Job은 UID/GID 및 fsGroup 10001, 읽기 전용 루트, capability 제거, 별도 process namespace를 사용합니다. chart는 `prism-python-preparation=true` Job Pod의 ingress/egress를 모두 거부하는 NetworkPolicy를 만듭니다. CNI의 실제 강제와 다른 허용 정책의 영향을 확인하세요.

입력은 PVC의 실행별 디렉터리를 읽기 전용으로 마운트합니다. 사용자 컨테이너에는 쓰기 가능한 host/PVC 출력 마운트가 없습니다. `/output`은 Docker tmpfs 또는 Kubernetes memory emptyDir이며 한 실행당 `maxOutputBytes + 1 MiB`, `/tmp`는 256 MiB로 제한합니다. Docker는 출력 inode도 4,096개로 제한합니다. 메모리 파일시스템 사용량도 container memory 한도에 포함되므로 Python 작업 메모리와 함께 `memory`를 산정합니다.

Docker는 `--hold` runner에서 두 파일만 deadline/바이트 제한을 적용해 읽어옵니다. Kubernetes는 별도 trusted exporter 컨테이너가 scratch를 읽기 전용으로, 실행별 PVC 출력을 쓰기 가능하게 마운트합니다. `result.parquet`(설정된 최대 크기)와 `status.json`(8 KiB)만 regular-file/no-symlink 검사 후 원자적으로 복사합니다. executor 이미지의 exporter 프로세스에는 128 MiB 메모리 한도가 있습니다. 임의 추가 파일은 메모리 scratch에만 남았다가 실행 종료 시 제거됩니다.

**업그레이드 시 앱 API/worker와 executor 이미지를 함께 갱신해야 합니다.** 예전 executor 이미지는 `--hold/--ready/--read/--export` 출력 전달 규약을 지원하지 않습니다. immutable tag/digest를 사용하고 `imagePullSecrets`를 설정하면 생성 Job도 해당 pull secret 목록을 사용합니다. PVC는 여전히 입력 staging과 검증된 결과를 저장하므로 동시 실행 수·입력 크기·보존 용량을 별도로 계획합니다. RuntimeClass 구현 자체나 RWX CSI는 chart가 설치하지 않는다. 추가 Python 패키지는 검토한 executor 이미지에 미리 넣는다. 코드에서 `pip install`이나 외부 DB 접속을 하는 실행 환경이 아니다.

검증: 작은 GUI → Python → 두 출력 데이터셋의 DAG 실행, timeout/메모리 초과 실패 표시, 다른 실행의 파일 접근 차단, 외부 네트워크 차단을 검사한다. [전처리 문서](../../product/data-preparation.ko.md)에 입력/출력 코드 규약이 있다.

## 자유 Python 활성화 전 CNI 인수

NetworkPolicy 선언만으로 실제 격리가 증명되지는 않는다. `tools/python_isolation_smoke.py`는 동일 namespace/image/runtime의 control Job과 `prism-python-preparation: "true"` 레이블을 가진 executor Job을 비교한다. 운영자가 준비한 내부·외부의 **실제로 연결 가능한 숫자 IP:port** 두 곳을 지정한다. DNS는 검사하지 않으며 인증 정보나 요청 본문은 보내지 않고 TCP 연결만 시도한다. 주소는 조직에서 승인한 시험용 서비스로 선택한다. 아래 IP는 문서 예시이며 실제 인수 주소로 반드시 바꾼다.

```bash
# 기본 동작은 JSON manifest 출력이며 클러스터를 변경하지 않는다.
python tools/python_isolation_smoke.py --namespace prism \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  > /secure-reports/python-isolation-jobs.json
# 설치와 같은 image/runtimeClass/imagePullSecret를 설정하고 명시한 context에서만 실행.
python tools/python_isolation_smoke.py --namespace prism --context APPROVED_CONTEXT \
  --image REGISTRY/prism-python@sha256:ACTUAL_DIGEST \
  --internal-target 10.0.0.10:443 --external-target 203.0.113.10:443 \
  --execute > /secure-reports/python-isolation-result.json
```

필요하면 `--runtime-class NAME`, `--image-pull-secret NAME`을 설치와 일치시킨다. `--execute`만 고유 이름의 Job 2개를 생성·조회·삭제하며 서비스, NetworkPolicy, Secret은 수정하지 않는다. 중단/정리 실패 시 `prism-isolation-smoke` 레이블의 해당 Job만 확인한다. Job TTL은 600초이며 TTL 컨트롤러 가동은 운영 전제다.

exit 0은 control이 두 곳 모두 연결되고 executor는 둘 다 차단된 경우다. exit 1은 executor 연결 성공, exit 2는 control 연결 실패·스케줄링/이미지/권한 문제 등 **격리를 판단할 수 없는 상태**다. 실패/미검증 상태에서는 비신뢰 사용자 자유 Python을 활성화하지 않는다. namespace 전체 deny 정책 때문에 control도 차단되면 격리 성공으로 처리하지 말고 운영 시험 계획에 맞는 연결 가능한 control을 준비한다. 테스트를 위해 운영 deny 정책을 해제하지 않는다.

이 결과는 두 TCP 경로만 검증한다. ingress, DNS, 다른 목적지, 다른 Pod label의 조합, 실제 작업의 입력 PVC subPath 범위·출력 전달, 정책 변경 이후 상태를 보장하지 않는다. 실제 executor 작업의 파일 경계/SA token 미탑재와 함께 검증하고 CNI·NetworkPolicy·runtime·이미지가 바뀌면 다시 실행한다. 현재 개발 환경에서는 manifest/판정 계약 테스트만 수행했으며 실제 운영 CNI 통과를 주장하지 않는다.
