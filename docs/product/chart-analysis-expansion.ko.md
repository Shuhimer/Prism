# 차트와 분석 방법 찾기

[English](chart-analysis-expansion.md) · **한국어**

[사용 가이드](user-guide.ko.md) · [차트 빌더](charts.ko.md) · [분석 실행과 결과 읽기](analytics.ko.md)

차트 빌더에서는 원본 데이터에 필터를 적용하며 분포나 관계를 탐색합니다. 통계 검정이나 모형 적합은 **분석** 메뉴에서 실행합니다. 아래 표에서 질문과 자료 구조가 맞는 항목을 선택하세요.

| 확인하려는 내용 | 사용할 방법 |
| --- | --- |
| 측정값이 기준 이하인 비율, 정규분포에서 벗어나는 꼬리 | [누적분포와 정규 Q–Q 차트](reference/distribution-charts.ko.md#누적분포-ecdf) |
| 두 측정값의 평균 차이, 같은 대상에서 두 측정 방법의 일치도 | [전후 값 비교와 Bland–Altman 차트](reference/distribution-charts.ko.md#전후-값-비교-dumbbell) |
| 두 범주를 동시에 만족하는 관측의 비율 | [모자이크 차트](reference/distribution-charts.ko.md#모자이크-구성) |
| 시가·고가·저가·종가, 집단 순위 또는 작업 기간 | [캔들·순위 변화·작업 구간 차트](reference/time-and-relationship-charts.ko.md) |
| 출발지와 도착지의 연결, 양방향 또는 순환 관계 | [방향 네트워크](reference/time-and-relationship-charts.ko.md#방향-네트워크) |
| 일정한 간격의 시계열에서 반복되는 패턴 | [자기상관 차트와 계절분해 분석](reference/time-and-relationship-charts.ko.md#자기상관-acf) |
| 두 범주형 변수의 관련성, 같은 대상의 이진 상태 변화 | [카이제곱·Fisher·McNemar 검정](reference/group-tests.ko.md) |
| 독립 집단 사이의 평균·분포 차이, 한 표본 평균의 불확실성 | [Welch·두 표본 KS·부트스트랩 신뢰구간](reference/group-tests.ko.md#welch-일원-분산분석) |
| 정답 범주 없이 비슷한 관측을 묶는 방법 | [가우시안 혼합·계층 군집·HDBSCAN](reference/clustering-models.ko.md) |

차트를 대시보드에 배치하면 연결된 필터로 표시 범위를 바꿀 수 있습니다. 검정이나 군집 결과를 배치하면 저장한 실행의 요약·표·그림을 보여줍니다. 다른 조건의 분석 결과가 필요할 때는 입력을 바꿔 다시 실행하세요. [대시보드 작성](dashboards.ko.md)
