# Prism 문서

처음 사용하는 분은 [제품 소개](../README.md)와 [설치 가이드](install/README.md)부터 시작하세요. 명령은 별도 표기가 없으면 저장소 루트에서 실행합니다.

| 목적 | 문서 |
| --- | --- |
| 전체 메뉴·작업 이동·AI 맥락 | [작업 흐름과 메뉴](product/navigation.md) |
| 컬럼 분포 비교·차트 편집·모바일 보고 | [화면별 사용 방법](product/exploration-reporting.md) |
| 표·분포·컬럼 정보·자료형 보정 | [데이터 탐색 가이드](product/data-exploration.md) |
| 데이터 탐색·차트·보고서 작성 | [화면으로 따라 하는 사용자 가이드](product/user-guide.md) |
| 대시보드 배치·연동·초안 복구·PNG | [대시보드 가이드](product/dashboards.md) |
| 확장 차트·분석 사용 방법 | [새 기능 가이드](product/chart-analysis-expansion.md) |
| 차트 종류·입력·시간 집계 | [차트 가이드](product/charts.md) |
| 목적에서 분석 선택·실행·결과 확인 | [목적별 분석 가이드](product/analysis-guide.md) |
| 통계·분류·예측과 대시보드 연결 | [분석·시뮬레이션 화면 가이드](product/analytics.md), [통계·예측 입력 가이드](product/statistics-input-guide.md) |
| 분석별 자동 표본·최근 구간 처리 | [입력 범위와 결과 해석](product/analysis-scope.md) |
| 모델 설정 변경·실험 | [하이퍼파라미터 화면 가이드](product/model-parameters.md) |
| 시계열 구간 변화와 알고리즘 선택 | [다중 변화점 탐지 (ruptures)](product/change-points.md) |
| 워크스페이스 관계 추천·다단계 분석 | [연결 분석](product/connected-analysis.md) |
| 다중 소스·GUI·Python 준비 | [전처리 워크플로우](product/data-preparation.md) |
| 연결 지원과 최신성 | [커넥터 보장 범위](product/connector-guarantees.md), [SQL 스냅샷 갱신](product/sql-refresh.md) |
| 결과 근거·조건 비교·저장 AI | [결과 계약](product/result-contracts.md) |
| 계정·개인 설정 | [계정 관리](product/accounts.md), [언어·시간대](product/localization.md) |
| 개인용 설치와 팀 서비스 중 선택 | [설치 방식별 요구사항](install/00-requirements.md#다중-사용자-설치-여부), [단계별 설치](install/README.md) |
| 운영·복구·업그레이드 | [운영 절차](operations/README.md), [운영 인수](operations/production-readiness.md) |
| 이력·삭제·복구·예약 메일 | [보존·보고 정책](operations/retention-reporting.md) |
| AI 모델 설정 | [AI 운영](operations/ai-agent.md) |
| 구조·권한·처리 방식 | [전체 서비스 경계](architecture/service.md), [클러스터](architecture/cluster.md), [AI 설계](architecture/ai-agent.md), [결정 기록](architecture/decisions/README.md) |
| 개발·모듈별 테스트 | [개발 안내](development/README.md), [데이터 처리·API 참고](development/data-reference.md), [분석·연결 참고자료](development/references/README.md) |
| 기능별 반복 점검 | [완료 현황과 다음 순서](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/feature-audit-progress.md) |
| 성능과 검증 한계 | [검증 안내](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/README.md), [대용량 검증](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/scale.md) |

## 문서 유지 규칙

기능 변경 시 소스와 해당 기능 안내·테스트를 함께 수정합니다. 설정에는 기본값·허용 범위·Secret 여부·적용 프로세스·재시작 조건을 기록합니다. 측정 결과는 실행 환경과 해당 시점의 증거이며 이후 커밋이나 운영 SLA로 자동 승계하지 않습니다.

개발 중 토론·투표 원문과 일회성 완료 보고는 현재 배포 트리에 포함하지 않습니다. 필요한 결정과 기능 계약은 위 문서에 유지하며, 원문은 Git 이력에서 조회할 수 있습니다. 문서 이동 시 내부 링크·도구·CI 경로도 함께 갱신합니다.

설치 상세: [요구사항](install/00-requirements.md) · [이미지 빌드](install/07-images.md) · [전체 기능 활성화](install/08-full-service.md)

최신 개선 검토는 [10개 역할·10라운드 서비스 검토](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/service-review-dc83ecc.md)에 정리했습니다. 기준 버전의 구현 상태와 향후 추진·조건부·보류 항목을 구분하며, 검토가 개선 구현 완료를 뜻하지 않습니다.

- [데이터 품질·모델 진단](product/diagnostics.md): 공동 결측, PACF, 신뢰구간·변수별 기준과 같은 실행의 진단 보기.

- [차트·분석 재선정 사용자 안내](product/chart-analysis-reassessment.md): 입력된 구간, Welch 대비, 양성 클래스, 생존·1차원 결과와 선택 기준. [검증 기록](https://github.com/Shuhimer/data-viz-service/blob/main/docs/validation/chart-analysis-reassessment.md).

GitHub Download ZIP은 [설치용 소스 범위](install/README.md#github-zip과-개발용-checkout)만 포함합니다. 테스트와 원시 검증 자료는 Git checkout에서 확인합니다. 사용자 가이드에 연결된 화면 이미지는 ZIP에도 유지합니다.
