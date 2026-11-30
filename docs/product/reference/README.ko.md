# 기능별 상세 참고

[English](README.md) · 한국어

처음 사용하는 경우 [예제 데이터로 첫 대시보드 만들기](../guide/first-dashboard.ko.md)에서 시작하세요. 아래 표에서는 작업 중 필요한 입력 조건, 계산 방식, 권한과 복구 절차를 찾을 수 있습니다.

## 데이터

| 하려는 일 | 안내 |
| --- | --- |
| 파일·클립보드에서 등록하거나 기존 연결에서 가져오기 | [데이터 등록](../guide/add-data.ko.md) · [SQL 테스트와 등록·날짜 매개변수](../query-datasets.ko.md) |
| 연결 등록·교체, 드라이버와 권한 확인 | [관리자 데이터 연결 설정](../data-connections.ko.md) · [유형별 연결 테스트 범위](../connector-guarantees.ko.md) |
| 자동 갱신 일정·증분 기준·보관 한도 설정 | [SQL 데이터셋 갱신](../sql-refresh.ko.md) · [갱신 API와 장애 복구](../sql-refresh-reference.ko.md) |
| 분포·결측과 실제 값을 비교하며 표 좁히기 | [데이터 탐색](../data-exploration.ko.md) · [셀 필터·헤더 분포·다중 정렬](../exploration-reporting.ko.md) |
| 조인·계산 열·자료형 변환으로 새 데이터셋 만들기 | [GUI 워크플로우](../data-preparation.ko.md) · [Python 노드](../preparation-python.ko.md) · [Python 실행 환경](../preparation-runtime.ko.md) |
| 독립된 데이터셋을 연결해 함께 분석하기 | [관계 모델과 필터 방향](../dataset-relationships.ko.md) · [연결 분석과 키 검증](../connected-analysis.ko.md) |

## 시각화와 분석

| 하려는 일 | 안내 |
| --- | --- |
| 데이터에 맞는 차트와 축 선택 | [목적별 입력 컬럼](chart-inputs.ko.md) · [차트 빌더와 시간축](../charts.ko.md) · [분포·시간·관계 차트와 확장 분석](../chart-analysis-expansion.ko.md) |
| 연구 질문에 맞는 방법 선택 | [분석 길잡이](../analysis-guide.ko.md) · [분야별 방법 목록](../analysis-methodology.ko.md) |
| 입력 컬럼·표본 크기·모델 설정 정하기 | [방법별 컬럼과 유효 후보](analysis-input-selection.ko.md) · [분석별 처리 범위](../analysis-scope.ko.md) · [하이퍼파라미터](../model-parameters.ko.md) |
| 검정 결과·오차·신뢰구간 해석 | [분석 실행과 결과](../analytics.ko.md) · [통계 방법별 입력과 해석](../statistics-input-guide.ko.md) · [추정치·구간 비교](../chart-analysis-reassessment.ko.md) |
| 모델 평가·진단·예측값 비교 | [평가 방법](analysis-evaluation.ko.md) · [진단 그림](../diagnostics.ko.md) · [예측 시뮬레이션](prediction-simulation.ko.md) · [결과의 계산·표시 범위](../result-contracts.ko.md) |
| 시계열에서 변화점 찾기 | [변화점 모델과 ruptures 설정](../change-points.ko.md) |

## 대시보드와 워크스페이스

| 하려는 일 | 안내 |
| --- | --- |
| 위젯을 배치하고 선택한 값으로 다른 위젯 좁히기 | [대시보드 편집·필터·보고 보기](../dashboards.ko.md) |
| 보고서를 주기적으로 메일로 받거나 담당자 변경 | [보고서 예약](../report-schedules.ko.md) · [결과 갱신과 담당자 이전](../reusable-results.ko.md) |
| 현재 화면에서 AI 에이전트에 작업 요청 | [사용할 모델 선택·질문·작업 적용](../agent-app-control.ko.md) |
| 공간·메뉴·언어·시간대·권한 설정 | [워크스페이스](../workspaces.ko.md) · [메뉴와 목록](../navigation.ko.md) · [언어와 시간대](../localization.ko.md) · [계정·권한](../accounts.ko.md) |
| 진행 중인 작업 확인·복구 | [운영 상태](../operations.ko.md) · [자산 복구](../guide/recover-assets.ko.md) |
| 마우스·키보드로 작업하기 | [화면별 조작](../ui-actions.ko.md) |

[사용자 가이드 목차](../user-guide.ko.md) · [설치 가이드](../../install/README.ko.md)
