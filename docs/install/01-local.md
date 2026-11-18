# 1. 최소 설치

[설치 목차](README.md) · 다음: [다중 사용자 설치](02-cluster.md)

## 스크립트로 설치·실행

| 모드 | 설치할 때 | 실행할 때 | 기본 저장 위치 |
| --- | --- | --- | --- |
| `local` | Python 가상환경과 잠금 의존성을 설치하고 웹을 빌드 | 한 프로세스에서 웹과 API를 함께 제공 | 저장소의 `backend/.local/` |
| `docker` | Dockerfile에서 `prism:local` 이미지를 빌드 | 컨테이너를 포그라운드에서 실행 | `prism-local` 볼륨의 `/scratch/data` |

소스 실행은 Bash, GNU Make, Python 3.12, Node.js 22와 npm을 준비한다. Docker 모드는 Bash와 Docker를 준비한다. 저장소를 받은 뒤 원하는 모드로 한 번 설치하고, 서버를 시작할 때마다 실행 명령을 사용한다.

```bash
./scripts/install.sh --mode local
./scripts/run-local.sh
```

Docker를 선택했다면 두 명령 모두에 `--mode docker`를 지정한다. 웹은 `http://127.0.0.1:8000`, API 상태는 `http://127.0.0.1:8000/api/health`에서 확인한다. 터미널에서 Ctrl+C로 종료한 뒤 같은 설정으로 실행하면 저장한 데이터를 다시 열 수 있다.

포트와 저장소를 고정하려면 [로컬 환경변수 예제](examples/local-install.env.example)를 복사해 편집한다. 아래는 설정 파일에서 설치 모드를 읽는 예다.

```bash
cp docs/install/examples/local-install.env.example .env.local
./scripts/install.sh --env-file .env.local --dry-run
./scripts/install.sh --env-file .env.local
./scripts/run-local.sh --env-file .env.local
```

| 변수 | 용도 |
| --- | --- |
| `PRISM_LOCAL_PORT` | 두 모드의 웹·API 포트. 기본값은 8000이며 호스트의 루프백 주소에 연결한다. |
| `DATA_VIZ_DATA_DIR` | 소스 실행의 SQLite·데이터 파일 경로. 기존 데이터를 열려면 같은 경로를 지정한다. |
| `PYTHON` | 소스 설치 시 가상환경을 만들 Python 3.12 실행 파일. |
| `PRISM_IMAGE` / `PRISM_LOCAL_VOLUME` | Docker에서 사용할 이미지 태그와 영속 볼륨 이름. 기본값은 각각 `prism:local`, `prism-local`이다. |

클러스터용 DB 접속 정보는 팀 서비스 설치에서 지정한다. 분석할 원천 DB는 앱의 **설정 → 데이터 연결**에서 등록한다. [클러스터 설치](02-cluster.md#변수로-클러스터-설치) · [데이터 연결](04-connectors.md)

## 소스 변경을 바로 반영하는 개발 환경

최소 설치는 **인증 없는 개인용 local 모드**다. SQLite와 로컬 파일만 사용하므로 PostgreSQL·RabbitMQ·S3·IdP가 필요 없다. 여러 워크스페이스를 만들어도 사용자 인증이 추가되지는 않는다. 다른 사용자에게 공개하는 서비스는 [cluster 설치](02-cluster.md)를 따른다.

| 실행 방법 | 호스트 준비물 | 별도 준비가 필요한 기능 |
| --- | --- | --- |
| 소스 개발 | Git, GNU Make, Python **3.12**와 venv/pip, Node.js **22**, npm, Bash | Chromium/글꼴, 사용할 외부 DB의 네이티브 드라이버·Java |
| 앱 Docker 이미지 | Git, Linux 컨테이너를 실행하는 Docker Engine/CLI 또는 Docker Desktop, BuildKit | 자유 Python용 별도 executor; 외부 연결·AI·SMTP 설정 |

Python lock은 Python 3.12 Linux 기준이며 Node는 저장소 `.nvmrc`와 같은 22를 사용한다. 최신 Python/Node로 임의 변경하지 않는다. Windows에서는 WSL2 Linux 환경을 권장한다. 저장소가 private이면 GitHub 읽기 권한이 필요하다. 다운로드를 위해 Git 저장소·PyPI·npm registry에 접근할 수 있어야 한다.

```bash
git clone https://github.com/Shuhimer/data-viz-service.git
cd data-viz-service
make setup PYTHON=python3.12
.venv/bin/python -m pip check
make api
```

다른 터미널에서:

```bash
cd data-viz-service
make web
```

브라우저에서 `http://localhost:5173`을 연다. API는 `127.0.0.1:8000`, Vite는 `/api`를 해당 API로 프록시한다. `npm run preview`를 개발 프록시 대신 사용하지 않는다. API 확인:

```bash
curl --fail http://127.0.0.1:8000/api/health
```

로컬 데이터는 기본 `backend/.local/`에 저장된다. 다른 위치는 API 시작 전에 `DATA_VIZ_DATA_DIR`로 지정한다. 설정 파일을 만들기만 해서는 자동으로 로드되지 않는다. 환경변수를 export하거나 uvicorn의 `--env-file`을 명시한다. 로컬 모드는 인증 없는 개인 개발 모드이므로 외부에 공개할 설치는 [cluster 모드](02-cluster.md)를 사용한다.

### 프런트엔드를 빌드해 API 하나로 제공

개발용 Vite 대신 빌드한 웹을 제공하려면 `make api`를 중지하고 다음을 실행한다. `PRISM_STATIC_DIR`은 실제 빌드 경로를 가리켜야 한다. Python·Node 패키지는 `make setup`이 runtime/dev lock과 `npm ci`로 설치하므로 개별 패키지를 최신 버전으로 재설치하지 않는다.

```bash
make build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

보고서 캡처를 소스로 실행할 때는 빌드한 웹과 Chromium, Noto 글꼴을 함께 준비한다. Debian/Ubuntu 계열의 패키지명은 `chromium`, `fonts-noto-core`, `fonts-noto-cjk`이며 배포판에 따라 다르다. 브라우저 경로가 `/usr/bin/chromium`이 아니면 `PRISM_CHROMIUM_PATH`를 지정한다. JDBC는 JRE와 공급자 JAR, ODBC는 unixODBC와 해당 드라이버가 추가로 필요하다. 자세한 요구사항은 [데이터 연결](04-connectors.md)과 [선택 기능](05-options.md)을 따른다.

## 하나의 Docker 컨테이너로 실행

Docker Engine/CLI 또는 Docker Desktop을 설치하고 저장소 루트에서 실행한다. 이 경로에는 Python·Node의 호스트 설치가 필요 없다. 최초 이미지 빌드에는 Docker Hub, Debian 저장소, PyPI, npm registry 접근과 이미지/빌드 캐시를 위한 여유 디스크가 필요하다. Dockerfile의 Node 22 단계에서 웹을 빌드하고 Python 3.12 단계에서 runtime lock을 설치한다. 런타임에는 Chromium·Noto 글꼴·JRE·unixODBC·FreeTDS가 포함되지만 모든 공급자 JDBC JAR/ODBC 드라이버가 포함되는 것은 아니다. CPU/RAM/디스크의 시작 예산과 대용량 제한은 [용량 계획](README.md#용량-계획)을 확인한다.

사내 CA/프록시, CPU 아키텍처, 레지스트리 push와 이미지 업데이트 절차는 [7. 이미지 빌드·배포](07-images.md)를 따른다. 아래는 기본 로컬 이미지의 최소 실행 명령이다.

```bash
docker build -t prism:local .
docker volume create prism-local
docker run -d --name prism-local \
  --read-only \
  --publish 127.0.0.1:8000:8000 \
  --env DATA_VIZ_MODE=local \
  --mount type=volume,source=prism-local,target=/scratch \
  prism:local
curl --fail --retry 30 --retry-connrefused --retry-delay 1 http://127.0.0.1:8000/api/health
```

`http://localhost:8000`에서 웹과 API를 함께 사용한다. 이미지의 쓰기 가능한 `/scratch` 전체를 볼륨으로 제공한다. 빈 호스트 디렉터리를 bind mount하면 UID/GID 10001의 쓰기 권한을 별도로 준비해야 한다. 이미지는 UID/GID **10001:10001**로 실행하며 `HOME=/scratch`, `TMPDIR=/scratch/tmp`, 데이터는 `/scratch/data`다. 새 named volume은 이미지의 `/scratch` 내용과 권한을 복사하지만, 기존 volume이나 bind mount는 권한과 `tmp` 디렉터리를 확인해야 한다. 빈 bind mount를 사용하는 경우에만 다음처럼 전용 디렉터리를 준비한 뒤 위 `--mount`를 `type=bind,source=/absolute/path/prism-local,target=/scratch`로 바꾼다.

```bash
sudo install -d -o 10001 -g 10001 -m 0700 /absolute/path/prism-local
sudo install -d -o 10001 -g 10001 -m 0700 /absolute/path/prism-local/tmp
```

`/absolute/path/prism-local`은 실제 앱 전용 경로로 바꾼다. 기존 사용자 데이터 디렉터리 전체의 소유권을 변경하는 명령이 아니다. 컨테이너 삭제와 볼륨 삭제는 서로 다르다.

```bash
docker logs --tail 100 prism-local
docker stop prism-local
docker start prism-local
```

업데이트는 컨테이너를 중지하고 볼륨을 백업한 뒤 새 이미지로 컨테이너만 교체한다. `docker volume rm prism-local`은 데이터까지 지우므로 재시작 명령으로 사용하지 않는다. SQLite와 파일의 일관된 백업을 위해 앱을 중지한 상태에서 데이터 디렉터리/볼륨 전체를 함께 보관한다.

## 설치 확인

1. **설정 → 내 프로필 → 로그인 방식**에 **로컬 단일 사용자**가 표시되는지 확인한다. 작은 CSV를 등록하고 컬럼·행 미리보기를 확인한다.
2. 차트 하나를 만들고 대시보드에 배치·저장한다.
3. 앱을 재시작하고 데이터셋과 대시보드가 남아 있는지 확인한다.
4. GUI 전처리에서 계산 컬럼을 만든 뒤 새 데이터셋으로 저장한다.
5. AI·자유 Python·SMTP는 설정 전 비활성/미설정 상태가 정상이다.

팀 서비스로 옮길 때는 [Kubernetes 설치](02-cluster.md)에 따라 새로 구성한다. 로컬 데이터를 먼저 백업하고, 대상 워크스페이스에 원본 파일을 다시 등록한 뒤 대시보드의 데이터 참조와 공유 권한을 확인한다. 로컬 SQLite와 파일은 모드 변경만으로 PostgreSQL·S3에 복사되지 않는다.

## 실제 cluster 경로를 로컬에서 시험

개발용 PostgreSQL·RabbitMQ·S3를 Docker로 띄우는 통합 시험 도구가 있다. **운영 설치용이 아니며 종료 도구가 컨테이너와 볼륨을 삭제한다.**

```bash
make cluster-up
make cluster-test
# 필요하면 의존 서비스가 살아 있는 동안 이미지 smoke 수행
# .venv/bin/python tools/image_smoke.py --image prism:local
make cluster-down
```

먼저 소스 설치의 `make setup`을 완료해야 한다. 도구는 로컬 Docker 소켓 `/var/run/docker.sock`을 사용하며 PostgreSQL 17, RabbitMQ 4.1, SeaweedFS 3.85 이미지를 가져온다. 호스트의 15432, 15672, 15673, 19000 및 테스트 API 18080/18081 포트가 비어 있어야 한다. `make cluster-test`만으로 모든 opt-in 브라우저·백업·격리 Python 테스트가 켜지지는 않는다. 전체 CI 조건은 [개발 가이드](../development/README.md)를 따른다.

시험 자격증명은 `.cluster-local/`에 생성되므로 Git에 넣지 않는다. 이 도구는 브라우저 사용자용 OIDC 환경을 자동 설치하지 않는다. 자세한 검증 조건은 [cluster 문서](../architecture/cluster.md)를 참고한다.

## 로컬의 여러 작업 공간

첫 접속은 홈입니다. **새 워크스페이스**로 공간을 만들고 **작업 공간 열기**로 진입합니다. 기존 데이터는 `local`에서 그대로 사용합니다. 새 공간은 `DATA_VIZ_DATA_DIR/workspaces/<id>/`에 SQLite·파일을 분리 저장하며, 공간 목록은 루트의 `workspace-directory.sqlite3`에 저장합니다. 백업·복구 시 루트 디렉터리 전체를 포함하세요. 재시작 복구·소스 갱신·보존 정리·보고 예약도 등록된 공간을 순회합니다. 로컬은 인증 없는 단일 사용자 모드라는 점은 변하지 않습니다.

## 최소 설치에 DB·S3 연결 추가

최소 설치에서도 **설정 → 데이터 연결 → 연결 추가**에서 DB·스토리지 연결을 등록합니다. 연결은 관리자 UI에서만 관리하며 환경변수로 연결 목록을 등록하지 않습니다.

1. 원하는 워크스페이스를 열고 관리자 설정의 **데이터 연결**을 선택합니다.
2. 원격 DB 종류를 선택하면 **연결 URI**의 placeholder가 해당 드라이버·포트·접속 형식으로 바뀝니다. 예시를 실제 서버 정보로 바꾸어 입력하세요. 예시 자체가 저장되거나 접속에 사용되지는 않습니다.
3. SQLite·DuckDB는 URI 대신 DB 파일을 업로드합니다. 나머지 연결은 허용 테이블/경로와 인증정보를 입력하고 **저장 → 연결 테스트**를 실행합니다.
4. **데이터 → 데이터 관리 → 가져오기 / 연결 → 데이터 연결**에서 등록한 연결을 선택해 데이터를 가져옵니다.

앱의 저장용 PostgreSQL/S3를 추가 설치할 필요는 없습니다. 주소는 브라우저가 아니라 앱/워커에서 접근할 수 있어야 합니다. 로컬 인증정보 암호화 키 `.connector-key`는 데이터 볼륨에 자동 생성되므로 메타데이터와 함께 백업하세요.

DB별 URI 형식, 클라우드 인증, JDBC 드라이버와 클러스터의 공통 암호화 키 준비는 [데이터 연결 설치 안내](04-connectors.md), 화면별 절차는 [연결 사용자 가이드](../product/data-connections.md)를 참고하세요.

### 변화점 분석 의존성

`ruptures`는 기본 백엔드 런타임에 포함됩니다. 별도 분석 서버나 연결자 설정 없이 최소 설치에서도 사용할 수 있습니다. 기존 환경은 위 설치 명령으로 `backend/requirements-runtime.lock`을 다시 설치하고 백엔드를 재시작하세요. 컨테이너를 사용하는 경우 변경된 의존성이 포함되도록 [이미지 빌드 가이드](07-images.md)에 따라 API·작업 워커 이미지를 재빌드해야 합니다. 사용 방법과 실행 한도는 [변화점 분석 가이드](../product/change-points.md)를 참고하세요.
