# 개인 PC에 설치하기

[English](01-local.md) · 한국어

[설치 목차](README.ko.md) · [설치 요구사항](00-requirements.ko.md)

로그인 없이 한 사람이 사용하는 설치입니다. 소스와 Docker 중 하나를 선택하세요.

## 소스로 실행

Bash, GNU Make, Python 3.12, Node.js 26 LTS와 npm을 준비합니다. [ZIP을 풀거나 저장소를 clone](README.ko.md#소스-받기)한 다음 저장소 최상위 디렉터리에서 다음 두 명령을 차례로 실행하세요.

```bash
bash scripts/install.sh --mode local
bash scripts/run-local.sh
```

첫 명령은 의존성을 설치하고 웹을 빌드합니다. 두 번째 명령은 웹과 API를 시작합니다. 데이터는 기본적으로 `backend/.local/`에 저장됩니다.

## Docker로 실행

Bash와 Docker를 준비합니다. 최초 빌드 시 Docker Hub, Debian 저장소, PyPI, npm에 접근할 수 있어야 합니다.

```bash
bash scripts/install.sh --mode docker
bash scripts/run-local.sh --mode docker
```

`prism:local` 이미지로 서버를 실행하고 `prism-local` 볼륨의 `/scratch/data`에 저장합니다.

## 설치 확인

브라우저에서 `http://127.0.0.1:8000`을 여세요. **설정 → 내 프로필 → 로그인 방식**이 **로컬 단일 사용자**인지 확인합니다. 작은 CSV로 차트를 만들고 대시보드를 저장해 보세요. 터미널에서 Ctrl+C로 종료한 뒤 같은 실행 명령을 사용하면 저장한 데이터가 다시 열립니다. [첫 데이터로 분석하기](../product/user-guide.ko.md)

## 포트와 저장 위치 변경

[환경 파일 예제](examples/local-install.env.example)를 복사한 뒤 필요한 값을 편집합니다. 아래 명령에서 설치와 실행에 같은 설정 파일을 사용하세요.

```bash
cp docs/install/examples/local-install.env.example .env.local
bash scripts/install.sh --env-file .env.local --dry-run
bash scripts/install.sh --env-file .env.local
bash scripts/run-local.sh --env-file .env.local
```

| 변수 | 용도 |
| --- | --- |
| `PRISM_LOCAL_PORT` | 두 모드의 웹·API 포트. 기본값은 8000이며 호스트의 루프백 주소에 연결한다. |
| `DATA_VIZ_DATA_DIR` | 소스 실행의 SQLite·데이터 파일 경로. 기존 데이터를 열려면 같은 경로를 지정한다. |
| `PYTHON` | 소스 설치 시 가상환경을 만들 Python 3.12 실행 파일. |
| `PRISM_IMAGE` / `PRISM_LOCAL_VOLUME` | Docker에서 사용할 이미지 태그와 영속 볼륨 이름. 기본값은 각각 `prism:local`, `prism-local`이다. |

## 최소 설치에 DB·S3 연결 추가

**설정 → 데이터 연결**에서 원천 DB나 스토리지를 등록하고, **데이터 → 데이터 관리**에서 연결을 선택합니다. SQLite·DuckDB는 DB 파일을 업로드합니다. 로컬에서는 접속 인증정보를 암호화하는 `.connector-key`가 데이터 디렉터리에 생기므로 백업에 포함하세요. [데이터 연결 설치 안내](04-connectors.ko.md)

## 여러 공간과 데이터 보관

홈의 **새 워크스페이스**로 공간을 나눌 수 있습니다. 기본 `local` 데이터, 공간 목록 `workspace-directory.sqlite3`, 추가 공간의 `workspaces/<id>/` 파일까지 데이터 디렉터리 전체를 백업하세요. 팀 서비스로 이전할 때는 별도의 클러스터를 설치하고 원본을 다시 등록한 뒤 대시보드의 데이터 참조와 공유 권한을 확인합니다. [팀 서비스 설치](02-cluster.ko.md). AI·Python·메일까지 포함한 팀 서비스는 [전체 기능 설치](08-full-service.ko.md)를 따릅니다.

개발용 자동 새로고침, Docker 수동 실행 및 로컬 클러스터 시험은 별도 절차를 따르세요. [개발·수동 실행](reference/local-manual.ko.md)

로컬 실행 스크립트와 Docker 기본 명령은 CPU·메모리 여유에 따라 Polars 스레드를 배분합니다. 화면 조회와 백그라운드 작업이 자원을 나눠 쓰도록 단일 작업의 기본 상한은 8스레드입니다. 여러 사용자와 독립적인 작업을 별도 프로세스에서 처리하려면 [클러스터 워커 구성](reference/cluster-capacity.ko.md#워커-병렬-처리)을 사용하세요.
