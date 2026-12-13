# 개발 환경과 Docker 수동 실행

[English](local-manual.md) · 한국어

[설치 목차](../README.ko.md) · [개인용 설치](../01-local.ko.md)

소스 변경을 즉시 확인하려면 Vite와 API를 따로 실행합니다. 컨테이너의 마운트나 로그 수집을 직접 관리할 때는 Docker 명령을 사용합니다.

## 소스 변경을 바로 반영하는 개발 환경

최소 설치는 **인증 없는 개인용 local 모드**다. SQLite와 로컬 파일만 사용하므로 PostgreSQL·RabbitMQ·S3·IdP가 필요 없다. 여러 워크스페이스를 만들어도 사용자 인증이 추가되지는 않는다. 다른 사용자에게 공개하는 서비스는 [cluster 설치](../02-cluster.ko.md)를 따른다.

| 실행 방법 | 호스트 준비물 | 별도 준비가 필요한 기능 |
| --- | --- | --- |
| 소스 개발 | Git, GNU Make, Python **3.12**와 venv/pip, Node.js **22**, npm, Bash | Chromium/글꼴, 사용할 외부 DB의 네이티브 드라이버·Java |
| 앱 Docker 이미지 | Git, Linux 컨테이너를 실행하는 Docker Engine/CLI 또는 Docker Desktop, BuildKit | 자유 Python용 별도 executor; 외부 연결·AI·SMTP 설정 |

Python lock은 Python 3.12 Linux 기준이며 Node는 저장소 `.nvmrc`와 같은 22를 사용한다. 최신 Python/Node로 임의 변경하지 않는다. Windows에서는 WSL2 Linux 환경을 권장한다. 저장소가 private이면 GitHub 읽기 권한이 필요하다. 다운로드를 위해 Git 저장소·PyPI·npm registry에 접근할 수 있어야 한다.

```bash
git clone https://github.com/Shuhimer/prism.git
cd prism
make setup PYTHON=python3.12
.venv/bin/python -m pip check
make api
```

다른 터미널에서:

```bash
cd prism
make web
```

브라우저에서 `http://localhost:5173`을 연다. API는 `127.0.0.1:8000`, Vite는 `/api`를 해당 API로 프록시한다. `npm run preview`를 개발 프록시 대신 사용하지 않는다. API 확인:

```bash
curl --fail http://127.0.0.1:8000/api/health
```

로컬 데이터는 기본 `backend/.local/`에 저장된다. 다른 위치는 API 시작 전에 `DATA_VIZ_DATA_DIR`로 지정한다. 설정 파일을 만들기만 해서는 자동으로 로드되지 않는다. 환경변수를 export하거나 uvicorn의 `--env-file`을 명시한다. 로컬 모드는 인증 없는 개인 개발 모드이므로 외부에 공개할 설치는 [cluster 모드](../02-cluster.ko.md)를 사용한다.

### 프런트엔드를 빌드해 API 하나로 제공

개발용 Vite 대신 빌드한 웹을 제공하려면 `make api`를 중지하고 다음을 실행한다. `PRISM_STATIC_DIR`은 실제 빌드 경로를 가리켜야 한다. Python·Node 패키지는 `make setup`이 runtime/dev lock과 `npm ci`로 설치하므로 개별 패키지를 최신 버전으로 재설치하지 않는다.

```bash
make build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

빌드 결과를 별도 서버로 복사할 때는 `frontend/dist` 디렉터리 전체를 복사합니다. `assets`의 JS·CSS와 함께 생성된 `.gz` 파일을 포함하면 Prism이 gzip을 지원하는 브라우저에 압축된 파일을 제공합니다.

보고서 캡처를 소스로 실행할 때는 빌드한 웹과 Chromium, Noto 글꼴을 함께 준비한다. Debian/Ubuntu 계열의 패키지명은 `chromium`, `fonts-noto-core`, `fonts-noto-cjk`이며 배포판에 따라 다르다. 브라우저 경로가 `/usr/bin/chromium`이 아니면 `PRISM_CHROMIUM_PATH`를 지정한다. JDBC는 JRE와 공급자 JAR, ODBC는 unixODBC와 해당 드라이버가 추가로 필요하다. 자세한 요구사항은 [데이터 연결](../04-connectors.ko.md)과 [선택 기능](../05-options.ko.md)을 따른다.

## 하나의 Docker 컨테이너로 실행

Docker Engine/CLI 또는 Docker Desktop을 설치하고 저장소 루트에서 실행한다. 이 경로에는 Python·Node의 호스트 설치가 필요 없다. 최초 이미지 빌드에는 Docker Hub, Debian 저장소, PyPI, npm registry 접근과 이미지/빌드 캐시를 위한 여유 디스크가 필요하다. Dockerfile의 Node 22 단계에서 웹을 빌드하고 Python 3.12 단계에서 runtime lock을 설치한다. 런타임에는 Chromium·Noto 글꼴·JRE·unixODBC·FreeTDS가 포함되지만 모든 공급자 JDBC JAR/ODBC 드라이버가 포함되는 것은 아니다. CPU/RAM/디스크의 시작 예산과 대용량 제한은 [용량 계획](cluster-capacity.ko.md#용량-계획)을 확인한다.

사내 CA/프록시, CPU 아키텍처, 레지스트리 push와 이미지 업데이트 절차는 [7. 이미지 빌드·배포](../07-images.ko.md)를 따른다. 아래는 기본 로컬 이미지의 최소 실행 명령이다.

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

## 실제 cluster 경로를 로컬에서 시험

전체 Git checkout에서 실행하는 개발 검증입니다. 개발용 PostgreSQL·RabbitMQ·S3를 Docker로 띄우는 통합 시험 도구가 있다. **운영 설치용이 아니며 종료 도구가 컨테이너와 볼륨을 삭제한다.**

```bash
make cluster-up
make cluster-test
# 필요하면 의존 서비스가 살아 있는 동안 이미지 smoke 수행
# .venv/bin/python tools/image_smoke.py --image prism:local
make cluster-down
```

먼저 소스 설치의 `make setup`을 완료해야 한다. 도구는 로컬 Docker 소켓 `/var/run/docker.sock`을 사용하며 PostgreSQL 17, RabbitMQ 4.1, SeaweedFS 3.85 이미지를 가져온다. 호스트의 15432, 15672, 15673, 19000 및 테스트 API 18080/18081 포트가 비어 있어야 한다. `make cluster-test`만으로 모든 opt-in 브라우저·백업·격리 Python 테스트가 켜지지는 않는다. 전체 CI 조건은 [개발 가이드](../../development/README.ko.md)를 따른다.

시험 자격증명은 `.cluster-local/`에 생성되므로 Git에 넣지 않는다. 이 도구는 브라우저 사용자용 OIDC 환경을 자동 설치하지 않는다. 자세한 검증 조건은 [cluster 문서](../../architecture/cluster.ko.md)를 참고한다.
