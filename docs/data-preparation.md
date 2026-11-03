# GUI · Python 데이터 전처리

데이터 등록 후 **데이터 모델링 → 전처리**에서 원본을 선택한다. GUI와 Python 노드를 워크플로우에 추가하고 표본에서 확인한 뒤 **전체 데이터로 새 데이터셋 생성**을 실행한다. 원본은 바뀌지 않으며 새 데이터셋은 차트·Join·Pivot·통계·ML·대시보드의 입력으로 사용할 수 있다.

## 워크플로우

원본 → GUI → Python → GUI → 결과처럼 최대 20개 노드를 순차 연결한다. 노드를 클릭해 이름과 작업을 편집하고 화살표로 순서를 바꾸거나 삭제한다. 분기·병합 DAG 편집은 현재 지원하지 않는다.

**선택 노드까지 미리보기**로 중간 결과를 확인할 수 있다. Python에서 만든 컬럼은 해당 노드 미리보기 이후 다음 GUI 노드의 검색 목록에서도 선택할 수 있다. **표본 미리보기**는 전체 흐름을 검사한다. 미리보기는 원본 앞 1,000행으로 시작하며 각 Python 출력도 최대 1,000행으로 제한되고 화면에는 최대 100행·50열을 표시한다.

전체 실행에서는 노드 출력을 다음 노드로 전달하고, Python 중간 결과는 실행 전용 임시 디렉터리에 보관한다. 모든 노드가 성공해야 최종 데이터셋 하나만 등록한다. 오류 시 중간 결과를 데이터셋으로 공개하지 않고 임시 파일을 정리한다. 워커 강제 종료 시 임시 파일 정리는 운영 정책에 따른다. 최종 결과에 전체 워크플로우와 원본 버전을 기록하며 설정 재사용과 JSON 다운로드가 가능하다.

## GUI

단계를 추가·삭제·재정렬하고 위에서 아래로 적용한다. 뒤 단계에서 앞 단계의 결과 컬럼을 참조할 수 있다. 컬럼 선택에는 검색이 포함된다.

| 작업 | 동작 |
| --- | --- |
| 계산 컬럼 | 두 컬럼과 연산자를 GUI로 선택해 수식 작성. 직접 수식 편집도 가능 |
| 문자열 치환 | 정규식이 아닌 문자 그대로 전체 치환 |
| 공백·대소문자 | 문자열 양쪽 공백 제거, 소문자·대문자 변환 |
| 결측값 채우기 | 기존 자료형으로 변환 가능한 값으로 null을 채움 |
| 자료형 변환 | string, integer, float, boolean, date, datetime. 변환 불가능한 값은 실패 처리 |
| 컬럼 이름 변경·삭제 | 중복 이름과 마지막 컬럼 삭제는 거부 |
| 행 필터 | 컬럼과 비교값으로 조건 구성, 복합 조건은 수식 편집 |
| 중복 제거 | 선택 컬럼 값이 같은 행 중 첫 행 유지. 다른 컬럼이 달라도 제거 가능 |

수식은 `col("매출") - col("비용")`, `(col("매출") > 100) & (col("지역") == "서울")`처럼 작성한다. `+ - * / %`, 비교, 괄호, `& |`를 지원한다. 0으로 나누면 null이 된다. 이 수식은 Python `eval`로 실행하지 않고 허용한 AST만 Polars 식으로 변환한다. import·파일 접근·함수 임의 호출은 GUI 수식에서 허용하지 않는다. 컬럼명 충돌은 명시적인 덮어쓰기 선택이 필요하다.

## 자유 Python 코드

Python은 관리자가 별도 실행 이미지를 활성화한 환경에서 제공한다. 앱 서버나 Celery 프로세스 안에서 사용자 Python 코드를 실행하는 fallback은 없다.

`df`는 앞 노드 결과(첫 노드이면 원본)의 읽기 전용 Parquet를 참조하는 Polars `LazyFrame`이고, `pl`, `pd`가 제공된다. 최종 결과를 **`result`**에 지정한다. Polars `LazyFrame`/`DataFrame`과 pandas `DataFrame`을 지원한다.

```python
import polars as pl

result = df.with_columns(
    (pl.col("매출") - pl.col("비용")).alias("이익"),
    pl.col("지역").str.strip_chars().str.replace_all("Seoul", "서울", literal=True),
).filter(pl.col("매출") > 0)
```

```python
import pandas as pd

data = pd.read_parquet("/input/source.parquet")
data["이익"] = data["매출"] - data["비용"]
result = data.drop_duplicates()
```

임의 Python 구문과 이미지에 설치된 라이브러리를 사용할 수 있다. 기본 이미지에는 pandas·Polars·PyArrow 및 의존 라이브러리가 포함된다. 패키지 추가는 관리자가 실행 이미지를 빌드해 제공한다. 실행 중 인터넷 접근과 패키지 다운로드는 허용하지 않는다. pandas나 `collect()`는 메모리에 데이터를 적재하므로 대용량에는 Polars lazy 연산을 사용한다. 모든 Python 알고리즘이 1억 행을 처리할 수 있다는 보장은 없다.

코드 실패 시 짧은 오류 내용을 표시한다. 출력은 일반 스칼라 컬럼을 가진 Parquet여야 하며 중첩 컬럼·비어 있는 결과는 등록하지 않는다. 코드와 원본 버전, 설정 해시, 실행 이미지 식별자는 생성한 데이터셋의 전처리 메타데이터로 보관한다. 코드에 자격증명을 하드코딩하지 않는다. 같은 workspace의 결과 데이터셋 접근자는 이 설정도 볼 수 있다.

## 미리보기와 버전

- 미리보기는 **원본 앞 1,000행**에서 동일한 전처리를 실행해 최대 **100행·50열**을 반환한다. 임의 샘플링이나 전체 결과의 축약이 아니다. 중복 제거·집계·필터·사용자 코드의 결과는 전체 실행과 다를 수 있다.
- 새/변환 컬럼을 우선 표시한다. 미리보기 컬럼 선택에서 검색해 최대 50개를 지정할 수 있다. 전체 결과의 컬럼 수를 50개로 제한하는 것은 아니다.
- 미리보기 표와 스키마 표는 가상 테이블로 렌더링한다. 표본 성공은 전체 데이터에서의 형 변환 성공을 보장하지 않는다.
- 전체 생성은 기존 영속 작업 큐에서 실행한다. 화면을 떠나도 작업은 계속되며 모델러의 최근 서버 작업에서 결과를 열 수 있다.
- 제출 시 원본 버전을 고정한다. SQL 원본이 갱신되어도 이미 제출된 전처리 작업과 생성 결과는 바뀌지 않는다. 제출 전에 원본 버전이 달라졌다면 409로 거부하고 원본 정보를 다시 읽도록 안내한다.
- 생성 결과를 원본으로 선택하면 **원본에서 이 전처리 설정 다시 사용**으로 이전 설정을 불러올 수 있다. 재실행은 현재 선택 원본 버전을 사용하므로 원본이 갱신되었다면 표본부터 다시 확인한다. 설정 JSON 다운로드도 지원한다.
- 원본 접근 권한을 회수하면 그 원본에서 생성한 전처리 결과와 저장 작업 결과에도 같은 권한 재검증을 적용한다. 별도의 dataset ACL/RLS를 추가한 기능은 아니다.

## 로컬 실행 설정

```bash
docker build -t prism-python-preparation:0.1 deploy/python-preparation
export PRISM_PYTHON_PREP_BACKEND=docker
export PRISM_PYTHON_PREP_IMAGE=prism-python-preparation:0.1
```

설정 후 로컬 API를 재시작한다. 서비스 계정에 로컬 Docker daemon 접근 권한이 있어야 한다. Docker daemon 권한은 신뢰하는 백엔드에만 부여하며 사용자 컨테이너에는 소켓을 마운트하지 않는다. Docker bind 경로가 동일한 호스트에서 보이는 로컬 실행용 구성이다. 운영 Kubernetes에서는 아래 Job 방식을 사용한다.

컨테이너는 non-root, 읽기 전용 루트 파일시스템, capabilities 제거, privilege escalation 차단, PID 64개 제한, CPU 2개·메모리 2GB 제한, 네트워크 없음으로 실행한다. 원본 디렉터리만 읽기 전용으로, 해당 실행의 출력 디렉터리만 쓰기 가능하게 제공한다. 서비스 자격증명·호스트 환경변수·클러스터 토큰을 전달하지 않는다. Python 실행 제한 시간은 기본 60초이며 UI에서 1~3,600초로 변경한다. 입력 스냅샷 준비와 결과 검증·프로필 생성 시간은 이 Python 실행 시간에 포함되지 않는다.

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

운영자는 CNI가 NetworkPolicy를 실제로 강제하는지, 다른 허용 정책이 사용자 Job에 적용되지 않는지, 런타임 격리와 PVC의 UID/GID 10001 쓰기 권한을 확인해야 한다. hostile multi-tenant 코드를 운영한다면 sandbox RuntimeClass/별도 실행 노드를 사용한다. 이번 개발에서 실제 Kubernetes 클러스터에 배포하거나 격리 인수 시험을 수행하지는 않았다.

출력 Parquet 파일의 기본 한도는 1GiB(`PRISM_PYTHON_PREP_MAX_BYTES`), 컨테이너 메모리는 `PRISM_PYTHON_PREP_MEMORY`로 조정한다. 파일 한도는 실행 중 모든 임시 파일의 합계 할당량을 뜻하지 않는다. 전용 PVC의 용량·quota·모니터링이 필요하다. Kubernetes는 워커가 강제 종료되어도 Job deadline으로 실행을 종료하지만 공유 PVC의 고아 staging 디렉터리는 남을 수 있다. 로컬 Docker에서는 워커가 정상 동작할 때 외부 대기 시간 초과로 컨테이너를 제거하고, 워커 종료 후에는 컨테이너 내부 부모 프로세스의 timeout에 의존한다. 악의적 코드가 이 부모를 중단시키는 경우까지 보장하지 않으므로 로컬 Docker는 신뢰하는 개발 사용자용으로 한정하고, 남은 prism-prep-* 컨테이너를 운영자가 종료한다. 활성 Job이 없는 것을 확인한 뒤 오래된 `run-*` 디렉터리를 정리한다. 이 디렉터리에는 일시적인 원본 복사와 사용자 코드가 있으므로 접근·보존 정책을 적용한다.

## 검증

- `backend/tests/test_preparation.py`: 단계 순서·원본 보존·수식 차단·형 변환 실패·표본/전체 차이·350컬럼 미리보기·HTTP 작업 흐름·Kubernetes Job 계약.
- `PRISM_RUN_PYTHON_CONTAINER_TESTS=1`: 실제 Docker에서 GUI → Python → GUI 혼합 흐름과 실패 시 중간 결과 정리, pandas/Polars 결과, 원본 쓰기 차단, non-root·소켓/환경변수 차단·네트워크 차단, timeout/코드 실패 시 미게시 검사.
- `backend/tests/cluster/test_preparation_cluster.py`: 실제 PostgreSQL/S3에서 원본 갱신 중 제출 버전 유지, 원자적 게시, 원본 권한 회수와 workspace 격리.
- `scripts/preparation-qa.py`: 실제 로컬 API·304컬럼 데이터·격리 Docker Python을 사용한 GUI 계산/치환·표본·새 데이터셋·Python 결과·노드 선택/재정렬/삭제·중간 미리보기·차트 빌더 연결·양 테마·모바일 검사.

Kubernetes 실행은 Job 계약 검사와 Helm 렌더링으로 검증한다. 실제 운영 클러스터의 이미지 pull·RWX 동작·NetworkPolicy 강제·장애 복구 인수는 별도이다.
