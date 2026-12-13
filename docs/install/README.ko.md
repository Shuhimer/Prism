# 설치 가이드

[English](README.md) · 한국어

설치할 환경을 고르세요. 명령은 내려받은 저장소의 최상위 디렉터리에서 실행합니다.

| 사용할 환경 | 준비할 것 | 시작하기 |
| --- | --- | --- |
| 개인 PC · 소스 실행 | Bash, Python 3.12, Node.js 22, npm, GNU Make | [개인용 설치](01-local.ko.md) |
| 개인 PC · Docker 한 개 | Bash, Docker와 영속 볼륨 | [Docker로 설치](01-local.ko.md#docker로-실행) |
| 팀에서 계정별로 로그인 | Kubernetes, PostgreSQL, RabbitMQ, S3 호환 스토리지, 조직 인증 | [팀 서비스 설치](02-cluster.ko.md) |
| AI·Python·메일까지 사용하는 팀 | 팀 서비스와 필요한 외부 연동 | [전체 기능 설치 순서](08-full-service.ko.md) |

개인용 설치에서는 한 사람이 여러 워크스페이스를 만들 수 있습니다. 여러 사용자가 각자 로그인해 대시보드를 공유하려면 팀 서비스를 선택하세요. [설치 방식별 요구사항](00-requirements.ko.md#다중-사용자-설치-여부)

사내 DB·SSO·조직도 연결 방법은 [사내 환경과 Prism 연결](reference/enterprise-directory.ko.md)을 참고하세요.

## 설치 스크립트 사용법

`bash scripts/install.sh --help`에서 설치 옵션을 확인합니다. 모드는 `local`, `docker`, `cluster` 중 하나이며 기본값은 `local`입니다. `--dry-run`으로 로컬 작업 계획을 미리 보거나 클러스터 차트를 오프라인으로 검사할 수 있습니다. 클러스터 dry-run은 차트를 내부적으로 렌더링하지만 매니페스트를 출력하거나 클러스터와 런타임 Secret을 확인하지는 않습니다.

설정은 **명령 옵션 → 셸에서 export한 환경변수 → 환경 파일 → 기본값** 순으로 우선합니다. `--env-file 경로`로 읽을 파일을 지정하세요. 각 줄에 `KEY=VALUE`를 쓰며 빈 줄과 별도 줄의 `#` 주석은 건너뜁니다. 값 전체를 감싼 따옴표는 제거되고 값 안의 `$`, `#`, `=`, 역슬래시는 그대로 전달됩니다. 값은 확장되지 않으며 같은 줄의 주석도 값에 포함됩니다. 중복 키는 허용하지 않습니다. 파일에는 `PRISM_*`, `DATA_VIZ_*`, `PYTHON`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_SESSION_TOKEN`을 쓸 수 있으며 `PRISM_ROOT`와 `PRISM_ENV_FILE`은 예약되어 있습니다. 비밀 값이 담긴 파일은 저장소 밖에 보관하고 소유자만 읽을 수 있게 설정합니다. [개인용 설정 예제](examples/local-install.env.example) · [팀 서비스 설정 예제](examples/cluster-install.env.example)

Windows에서는 WSL2의 Bash를 사용하세요. ZIP에서 푼 스크립트도 `bash scripts/install.sh`와 `bash scripts/run-local.sh`로 실행할 수 있습니다.

## 운영자 참고 문서

| 작업 | 문서 |
| --- | --- |
| 버전·네트워크·자원 산정 | [설치 요구사항](00-requirements.ko.md) · [클러스터 용량 계획](reference/cluster-capacity.ko.md) |
| 기반 서비스·조직 로그인·이미지 공급 | [기반 서비스 준비](03-platform.ko.md) · [이미지 빌드와 배포](07-images.ko.md) |
| 데이터 원본·선택 기능 연결 | [DB·API·스토리지 연결](04-connectors.ko.md) · [AI·Python·메일 설정](05-options.ko.md) |
| 인수·모니터링·장애 복구 | [운영 인수와 증상별 확인](06-operations.ko.md) · [업그레이드·복구](reference/upgrade-recovery.ko.md) |

## 소스 받기

[Prism 저장소](https://github.com/Shuhimer/Prism)에서 **Code → Download ZIP**을 선택하고 압축을 풉니다. 터미널에서 압축을 푼 디렉터리 중 `scripts/install.sh`와 `Dockerfile`이 있는 최상위 디렉터리로 이동하세요. 예를 들어 `master` 브랜치 ZIP을 현재 디렉터리에 풀었다면 다음과 같습니다.

```bash
unzip Prism-master.zip
cd Prism-master
```

ZIP 파일과 디렉터리 이름은 브랜치에 따라 달라집니다. 설치 소스, 잠금 파일, Dockerfile, Helm 구성과 가이드가 포함됩니다. 운영 점검·백업 복구·Python 격리 확인 도구도 들어 있습니다. 개발 테스트·벤치마크·브라우저 QA 도구와 검증 기록은 제외됩니다. 이를 포함한 개발용 checkout은 다음과 같이 받습니다.

```bash
git clone https://github.com/Shuhimer/Prism.git
cd Prism
```

어느 방법으로 받든 저장소 루트에서 [개인용 설치](01-local.ko.md) 또는 [팀 서비스 설치](02-cluster.ko.md)를 시작하세요. 개인용으로 먼저 확인한 뒤 AI·Python·메일을 포함한 다중 사용자 서비스를 구축하려면 [전체 기능 설치](08-full-service.ko.md)를 따릅니다.
