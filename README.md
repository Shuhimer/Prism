# Prism · 데이터 분석 워크스페이스

**데이터 연결부터 전처리, 시각화, 통계·머신러닝 분석, 대시보드 공유까지 하나의 웹 작업 공간에서 제공합니다.**

파일과 다양한 데이터 저장소를 연결하고, GUI 또는 Python 워크플로우로 데이터를 준비하세요. 분석 결과를 상호작용하는 대시보드에 모아 공유하고 예약 보고서로 전달할 수 있습니다. 선택적으로 AI 에이전트를 연결하면 자연어로 분석과 차트 구성을 요청할 수 있습니다.

[설치 시작](docs/install/README.md) · [사용 안내](docs/product/user-guide.md) · [전체 문서](docs/README.md) · [변경 내역](CHANGELOG.md)

![Prism 보고 화면 — 합성 데이터 예시](docs/images/chart-analysis-showcase/report-dark.png)

*합성 관측 20,000건과 실제 서버 분석 결과를 10개 객체로 구성한 보고 화면입니다. 가로폭 맞춤·라이트/다크 테마를 사용했으며 [화면·사용법과 촬영 기록](docs/product/chart-analysis-expansion.md)을 함께 제공합니다.*

## 주요 기능

| 업무 | 제공 기능 |
| --- | --- |
| 데이터 연결 | CSV·JSON·Parquet·Excel, 10종 SQL DB, 객체 스토리지·Lakehouse·REST·관리자 등록 JDBC |
| 데이터 준비 | 여러 데이터셋의 Join·Concat, 가상 Pivot, GUI 변환과 격리 Python을 연결하는 전처리 DAG |
| 연결 분석 | 워크스페이스 전체 관계 추천, 키 근거 검사, 관측 단위를 유지하는 다단계 연결 분석 데이터 생성 |
| 시각적 탐색 | 47종 차트, 시간 집계·시간대 설정, 산점도 WebGL, 검색·필터·정렬·가상 스크롤 테이블 |
| 통계·머신러닝 | 97종 분석, 12개 분야: 기술 통계·검정·회귀·분류·군집·시계열 예측·이상 탐지·최적화, 저장 결과와 조건 비교·응답 표면 |
| 대시보드·보고 | 자유 배치 캔버스, 차트·표·분석·Markdown·이미지·AI 위젯, 교차 필터, 권한 기반 공유, PNG/PDF·예약 이메일 |
| AI 지원 | OpenAI 호환 API, 자연어 도구 호출과 변경 제안, 개인·공용 모델, 저장된 AI 설명 |
| 사용자·운영 | 개인 설정, 12개 언어·시간대·라이트/다크 테마, 감사 이력·보존·복구·예약 SQL 갱신 |

연결 유형별 실제 검증 범위는 [커넥터 계약](docs/product/connector-guarantees.md), 분석별 전제와 표본 제한은 [사용 안내](docs/product/user-guide.md)와 [분석 참고자료](docs/development/references/advanced-analysis.md)를 확인하세요.

## 빠르게 시작하기

아래 명령은 로그인 없이 한 사람이 사용하는 로컬 설치입니다. **두 명 이상이 각자 로그인해 데이터를 분석하거나 대시보드를 공유하려면** 다중 사용자 설치 경로를 선택하세요. [설치 방식별 요구사항](docs/install/00-requirements.md#다중-사용자-설치-여부) · [Kubernetes 서비스 설치](docs/install/02-cluster.md)

Python 3.12, Node.js 22와 npm, GNU Make, Bash가 있는 환경에서 저장소를 내려받아 실행합니다.

```bash
git clone https://github.com/Shuhimer/data-viz-service.git
cd data-viz-service
./scripts/install.sh --mode local
./scripts/run-local.sh
```

브라우저에서 `http://127.0.0.1:8000`을 엽니다. 종료는 터미널에서 Ctrl+C를 누릅니다. Docker를 사용하려면 두 명령에 모두 `--mode docker`를 지정하세요. 설치·실행 설정을 파일로 지정하는 방법과 소스 변경을 바로 반영하는 개발 절차도 제공합니다. [설치 모드와 환경변수](docs/install/README.md#설치-스크립트-사용법) · [로컬 실행 가이드](docs/install/01-local.md)

## 운영 구성과 적용 범위

로컬 모드는 인증 없는 단일 사용자 개발 환경입니다. 다중 사용자 운영은 **OIDC 인증 프록시 + FastAPI + PostgreSQL + RabbitMQ/Celery + S3**로 구성하며 Kubernetes Helm chart를 제공합니다. React·TypeScript·ECharts 화면과 Polars 중심의 Parquet 처리 엔진을 사용합니다.

- Pod 증설은 동시 처리량을 늘립니다. 하나의 분석 작업을 여러 Pod에 분산하는 구조는 아닙니다.
- SQL 예약 갱신은 전체 스냅샷 교체 방식입니다. DirectQuery·CDC·증분 갱신은 제공하지 않습니다.
- 차트 교차 필터는 같은 데이터셋에 적용되며, 서로 다른 데이터셋은 데이터 관계 모델에서 컬럼과 전달 방향을 연결합니다. Join/Pivot 결과도 사용할 수 있습니다. 여러 데이터셋의 속성을 하나의 모델에서 분석하려면 [연결 분석](docs/product/connected-analysis.md)으로 준비합니다.
- AI는 선택 기능이며 내부 도구는 텍스트 모델로 동작합니다. 저장 AI 설명의 재생성은 명시적으로 요청합니다.
- 공유는 인증된 사용자에 대한 권한 기반 공유입니다. 실제 성능·외부 연결·복구 목표는 운영 환경에서 검증해야 합니다.

[설치 구성요소](docs/install/README.md) → [운영 인수](docs/operations/production-readiness.md) → [백업·복구](docs/operations/README.md)

## 개발과 배포 정책

[소스 구조·모듈별 테스트](docs/development/README.md), [아키텍처 결정](docs/architecture/decisions/README.md), [검증 범위](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/README.md)를 참고하세요. 기능 변경 시 관련 문서와 테스트를 함께 갱신합니다.

이 저장소는 비공개 프로젝트이며 별도의 오픈소스 라이선스를 부여하지 않습니다. 외부 배포·재사용 조건과 지원 범위는 저장소 소유자가 정합니다. 보안 문제의 전달 원칙은 [보안 정책](SECURITY.md)을 따릅니다.

설치 경로: [요구사항](docs/install/00-requirements.md) · [최소 실행](docs/install/01-local.md) · [이미지 빌드](docs/install/07-images.md) · [Kubernetes](docs/install/02-cluster.md) · [전체 기능 활성화](docs/install/08-full-service.md)
