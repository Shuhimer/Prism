# Prism

[English](README.md) · 한국어

**Prism은 데이터를 탐색하고 인터랙티브 대시보드를 공유하는 자체 호스팅 분석 서비스입니다.** 분석가는 브라우저에서 데이터를 정리하고 결합한 뒤, 가설을 검정하고 근거가 되는 차트와 통계 결과를 함께 게시할 수 있습니다. 보고서를 보는 사람은 지역·상품·기간을 선택해 관심 있는 데이터를 살펴볼 수 있습니다.

[첫 대시보드 만들기](docs/product/guide/first-dashboard.ko.md) · [Prism 설치](docs/install/README.ko.md) · [서비스 아키텍처](#서비스-아키텍처)

![지역별 매출과 월별 추이, 채널별 매출과 이익을 보여주는 대시보드](docs/images/ko-guide/dashboard-report.webp)

*실습에서는 거래 1,440건으로 매출 보고서를 만듭니다. 지역 막대를 선택하면 해당 지역의 월별 추이를 볼 수 있습니다.* [예제 CSV로 따라 하기](docs/product/guide/first-dashboard.ko.md)

## 데이터에서 보고서까지

| 단계 | 할 수 있는 일 |
| --- | --- |
| **연결·준비** | CSV·Parquet·JSON·Excel 파일이나 데이터베이스 쿼리를 등록합니다. 전처리 그래프에서 데이터를 결합하고 자료형과 결측값을 처리합니다. [전처리 가이드](docs/product/guide/prepare-data.ko.md) |
| **탐색·시각화** | 컬럼 분포와 결측을 확인하고 차트 축을 바꾸거나 여러 측정값을 같은 X축으로 비교합니다. [차트 빌더](docs/product/charts.ko.md) |
| **검정·해석** | ‘지역별 건당 평균 매출이 다른가?’와 같은 질문에서 출발해 적합한 검정을 고릅니다. 집단별 표본 수와 추정치를 확인하고 결과를 차트와 함께 저장합니다. [분석 결과 읽기](docs/product/guide/read-results.ko.md) |
| **보고·공유** | 캔버스에 차트·표·분석 결과를 배치합니다. 컬럼을 연결해 서로 다른 데이터셋의 위젯을 함께 필터링하고, 보고서를 공유하거나 메일 발송을 예약합니다. [대시보드 가이드](docs/product/dashboards.ko.md) |

AI 모델을 연결하면 에이전트가 사용자의 권한 안에서 데이터셋 메타데이터를 살펴보고, 필요한 내용을 되묻고, 분석을 실행해 대시보드를 만들 수 있습니다. [에이전트 사용법](docs/product/agent-app-control.ko.md)

## 로컬에서 시작하기

단일 사용자 환경에는 Bash, GNU Make, Python 3.12, Node.js 26 LTS와 npm이 필요합니다. 저장소 루트에서 실행하세요.

```bash
bash scripts/install.sh --mode local
bash scripts/run-local.sh
```

http://127.0.0.1:8000을 열고 [첫 대시보드 만들기](docs/product/guide/first-dashboard.ko.md)를 따라 하세요. 로컬 데이터의 기본 위치는 `backend/.local/`입니다. Docker와 데이터 저장 위치는 [로컬 설치](docs/install/01-local.ko.md)에서 확인할 수 있습니다.

## 서비스 아키텍처

React·TypeScript 클라이언트는 차트 렌더링, 표 탐색, 대시보드 조작을 담당합니다. FastAPI는 접근 권한을 확인하고 서버에서 데이터를 조회합니다. 컬럼 연산에는 Parquet와 Polars를 사용하며, 중간 결과를 디스크에 기록해야 하는 일부 조회에는 DuckDB를 사용합니다.

다음은 팀 배포에서 백그라운드 작업이 실행되는 경로입니다. 대화형 조회는 API가 직접 처리할 수도 있습니다. [아키텍처 상세](docs/architecture/service.ko.md)

```mermaid
flowchart TD
    Browser["브라우저 워크스페이스"] --> API["FastAPI"]
    API -->|작업 등록| DB["PostgreSQL · 카탈로그, 작업, 전송 대기열"]
    DB -->|대기 작업| Dispatch["Dispatcher"]
    Dispatch --> Broker["RabbitMQ"]
    Broker --> Workers["Celery 워커 · 대화형 및 배치"]
    Workers -->|작업 상태 갱신| DB
    Workers -->|데이터 조회 및 결과 저장| Store["S3 호환 객체 저장소"]
    API -->|데이터 및 결과 조회| Store
```

| 설치 방식 | 구성 |
| --- | --- |
| **개인용** | API 프로세스 하나에 SQLite, 로컬 파일, 프로세스 내 작업 큐를 사용합니다. 소스 또는 Docker로 실행합니다. [로컬 설치](docs/install/01-local.ko.md) |
| **팀용** | Kubernetes에 Helm으로 배포하고 조직 로그인을 연결합니다. API와 워커 수를 별도로 조정하며, 워커를 늘리면 더 많은 작업을 동시에 실행할 수 있습니다. [클러스터 설치](docs/install/02-cluster.ko.md) · [용량 산정](docs/install/reference/cluster-capacity.ko.md) |

## 문서 목차

이미지 빌드부터 Kubernetes 배포, AI·Python·메일 연동까지 순서대로 진행할 때는 [전체 기능 설치](docs/install/08-full-service.ko.md)를 따르세요. [전체 문서 목차](docs/README.ko.md)

| 읽는 목적 | 시작할 곳 |
| --- | --- |
| 내 PC에서 처음 실행하기 | [로컬 설치와 실행](docs/install/01-local.ko.md) |
| 팀원이 각자 로그인하는 서비스 설치하기 | [설치 요구사항](docs/install/00-requirements.ko.md) · [Kubernetes 설치](docs/install/02-cluster.ko.md) |
| 데이터를 올려 첫 대시보드 만들기 | [화면으로 따라 하는 사용자 가이드](docs/product/user-guide.ko.md) |
| 계정·권한·보고서·백업 관리하기 | [계정과 역할](docs/product/accounts.ko.md) · [운영 가이드](docs/operations/README.ko.md) · [MCP](docs/operations/mcp.ko.md) |
| 서비스 구조와 개발·검증 절차 확인하기 | [서비스 아키텍처](docs/architecture/service.ko.md) · [개발 가이드](docs/development/README.ko.md) |

외부 배포·재사용 조건은 저장소 소유자에게 문의하세요. [변경 내역](CHANGELOG.md) · [보안 정책](SECURITY.ko.md)
