# Prism 문서

[English](README.md) · 한국어

처음 분석하는 분은 사용자 가이드에서 시작하세요. 설치와 운영은 개인 PC에서 사용할지, 여러 사람이 조직 계정으로 로그인할지에 따라 준비물이 달라집니다. [서비스 소개](../README.ko.md)

## 무엇을 하시겠어요?

| 목적 | 시작 문서 | 다음에 읽을 문서 |
| --- | --- | --- |
| 서비스를 설치하고 실행하기 | [설치 가이드](install/README.ko.md) | [요구사항](install/00-requirements.ko.md) · [개인 PC](install/01-local.ko.md) · [팀 서비스](install/02-cluster.ko.md) |
| 파일로 첫 분석과 대시보드 만들기 | [사용자 가이드](product/user-guide.ko.md) | [데이터 탐색](product/data-exploration.ko.md) · [차트 빌더](product/charts.ko.md) · [대시보드](product/dashboards.ko.md) |
| 통계 검정이나 분석 모델 선택하기 | [질문에서 분석 찾기](product/analysis-guide.ko.md) | [분석 입력](product/statistics-input-guide.ko.md) · [결과와 시뮬레이션](product/analytics.ko.md) |
| 서비스를 운영하고 복원하기 | [운영 가이드](operations/README.ko.md) | [계정과 권한](product/accounts.ko.md) · [운영 인수](operations/production-readiness.md) |
| 코드를 변경하고 테스트하기 | [개발 가이드](development/README.ko.md) | [서비스 구조](architecture/service.ko.md) · [아키텍처 결정 기록](architecture/decisions/README.ko.md) |

## 기능별로 찾기

차트의 입력 조건이나 특정 모델의 설정값을 찾을 때는 [기능별 참고 목차](product/reference/README.ko.md)를 이용하세요.

| 분야 | 문서 |
| --- | --- |
| 데이터 등록과 준비 | [데이터 연결](product/data-connections.ko.md) · [전처리](product/data-preparation.ko.md) · [SQL 갱신](product/sql-refresh.ko.md) |
| 여러 데이터셋 함께 보기 | [관계 모델](product/dataset-relationships.ko.md) · [연결 분석](product/connected-analysis.ko.md) |
| 분석 결과 해석 | [분석별 표본 범위](product/analysis-scope.ko.md) · [결과 해석과 진단](product/diagnostics.ko.md) · [하이퍼파라미터](product/model-parameters.ko.md) |
| 공유와 자동화 | [보고서 예약](product/report-schedules.ko.md) · [AI 에이전트](product/agent-app-control.ko.md) |
| 사용자 환경 | [홈과 워크스페이스](product/workspaces.ko.md) · [언어와 시간대](product/localization.ko.md) |

재현 명령과 과거 버전의 측정값은 개발용 검증 기록에서 확인할 수 있습니다. [검증 기록](https://github.com/Shuhimer/prism/blob/master/docs/validation/README.md)
