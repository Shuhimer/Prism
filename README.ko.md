# Prism · 데이터 분석 워크스페이스

[English](README.md) · 한국어

Prism은 브라우저에서 데이터를 준비하고, 분석 결과를 대시보드로 공유하는 서비스입니다. 파일을 올리거나 데이터베이스를 연결한 뒤, 컬럼의 분포를 살펴보고 차트와 통계·머신러닝 모델로 질문을 검토할 수 있습니다.

**처음 설치한다면** 개인 PC용 소스·Docker와 팀용 Kubernetes 중 환경을 고르세요. [설치 방식 선택](docs/install/README.ko.md)

**이미 설치했다면** 예제 매출 CSV를 올리고 지역별 매출을 클릭해 월별 추이가 바뀌는 첫 대시보드를 만들어 보세요. [첫 대시보드 실습](docs/product/guide/first-dashboard.ko.md) · [사용자 가이드](docs/product/user-guide.ko.md)

![한국어 PC 화면에서 본 Prism 대시보드](docs/images/ko-guide/dashboard-report.webp)

## Prism에서 하는 일

| 단계 | 할 수 있는 일 |
| --- | --- |
| 데이터 준비 | CSV·Parquet·JSON·Excel과 외부 데이터 소스를 등록합니다. 전처리 워크플로우에서 자료형을 바꾸거나 여러 데이터셋을 결합합니다. |
| 탐색과 시각화 | 컬럼별 분포와 결측을 확인하고, 관심 있는 항목을 필터링하거나 여러 지표를 차트로 비교합니다. |
| 통계·머신러닝 분석 | 질문에 맞는 검정이나 모델을 선택하고, 결과표·진단 차트·예측 시뮬레이션으로 결과를 해석합니다. |
| 대시보드와 보고 | 차트·표·분석 결과를 배치합니다. 한 위젯에서 고른 조건으로 다른 위젯을 탐색하고, 팀에 공유하거나 보고서를 예약 발송합니다. |

AI 모델을 연결하면 현재 워크스페이스의 데이터를 바탕으로 전처리, 차트 구성, 분석, 대시보드 작성을 자연어로 요청할 수 있습니다.

## 문서 목차

이미지 빌드부터 Kubernetes 배포, AI·Python·메일 연동까지 순서대로 진행할 때는 [전체 기능 설치](docs/install/08-full-service.ko.md)를 따르세요. [전체 문서 목차](docs/README.ko.md)

| 읽는 목적 | 시작할 곳 |
| --- | --- |
| 내 PC에서 처음 실행하기 | [로컬 설치와 실행](docs/install/01-local.ko.md) |
| 팀원이 각자 로그인하는 서비스 설치하기 | [설치 요구사항](docs/install/00-requirements.ko.md) · [Kubernetes 설치](docs/install/02-cluster.ko.md) |
| 데이터를 올려 첫 대시보드 만들기 | [화면으로 따라 하는 사용자 가이드](docs/product/user-guide.ko.md) |
| 계정·권한·보고서·백업 관리하기 | [계정과 역할](docs/product/accounts.ko.md) · [운영 가이드](docs/operations/README.ko.md) |
| 서비스 구조와 개발·검증 절차 확인하기 | [서비스 아키텍처](docs/architecture/service.md) · [개발 가이드](docs/development/README.ko.md) |

외부 배포·재사용 조건은 저장소 소유자에게 문의하세요. [변경 내역](CHANGELOG.md) · [보안 정책](SECURITY.ko.md)
