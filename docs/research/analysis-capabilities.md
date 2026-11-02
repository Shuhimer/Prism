# 시각·통계·마이닝 분석 조사와 기능 개선

조사일: 2026-11-02. 공식 문서 6건을 직접 조회했다. URL·제목·응답 크기·SHA-256은 [sources.json](sources.json)에 기록했다. NIST 요청은 HTTP 오류로 실패했으며 이번 구현의 확인된 근거로 사용하지 않았다. 최신 온라인 문서 버전과 설치 버전은 다를 수 있으므로 실제 설치된 SciPy/scikit-learn 결과도 시험했다.

| 분야 | 확인한 근거 | 기존 공백 | 이번 구현 |
|---|---|---|---|
| 분포 시각화 | [SciPy ECDF](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html): 관측값마다 누적확률 증가, 동률 빈도 합산 | 히스토그램·상자그림만으로 구간 폭에 의존하지 않는 누적 분포를 보기 어려움 | 우연속 계단 ECDF, 고유값 최대 5,000개, 실제 수치 X축 |
| 분포 진단 | [SciPy probability plot](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.probplot.html): Filliben 위치로 이론 분위수 계산 | 정규 이론 분포와 관측값의 꼬리·비대칭 비교 없음 | 정규 확률/Q-Q 그림, 전체 분석 범위에서 분위수 계산 후 그림만 최대 5,000점 |
| 정규성 | [Shapiro–Wilk](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.shapiro.html): N>5,000에서 p-value 정확도 한계 | 평균 비교에 앞서 분포를 검토할 도구 부족 | W·p-value, 유효 관측 3~5,000개, 상수 데이터 거절 |
| 두 독립 집단 | [Mann–Whitney U](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html): 독립 표본, 동률·연속성 보정 | Welch t 검정 외 순위 대안 없음 | 양측 점근 검정, 집단별 중앙값·표본수, A가 B를 초과할 확률에 동률 절반을 더한 효과 지표 |
| 여러 독립 집단 | [Kruskal–Wallis](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html): 카이제곱 근사, 통상 집단당 5개 이상 | ANOVA 외 순위 대안 없음 | 동률 보정 H·p-value, 집단당 최소 5개, 2~20집단 |
| 국소 이상치 | [scikit-learn 이상치 탐지](https://scikit-learn.org/stable/modules/outlier_detection.html): novelty와 현재 표본 이상치 탐지 구분 | Isolation Forest 외 주변 밀도 기준 없음 | 표준화 LOF, 이웃 min(20,n−1), 점수·라벨·그림 |

## 해석과 실행 계약

- p-value는 효과의 크기나 실무 중요성, 귀무가설의 참일 확률이 아니다. 정규성 기각 실패도 정규성의 증명이 아니다.
- 독립 집단 검정은 대응·반복측정 자료에 적용하지 않는다. 순위 검정을 추가 가정 없이 중앙값 차이 검정이라고 해석하지 않는다. Kruskal 유의 결과는 특정 집단 쌍의 차이를 식별하지 않는다. 사후 다중비교 보정은 이번 범위에 포함하지 않았다.
- ECDF는 검열되지 않은 관측의 경험적 누적분포이며 생존분석/Kaplan–Meier 구현이 아니다. 정규 확률 그림은 적합선에서 벗어나는 패턴을 확인하는 도구이며 정규성 검정 자체가 아니다.
- 이번 여섯 방법은 기존 백엔드 분석 경로의 전체 100,000행 제한과 명시적 reservoir 표본 정책을 사용한다. 1억 행을 pandas로 수집하지 않는다. Shapiro 유효값 5,000개, LOF 완전한 행 10,000개, ECDF 고유값 5,000개를 초과하면 표본을 명시적으로 줄이도록 요청한다. 조용한 자동 표본화는 하지 않는다.
- 결측·무한대 제외 행수를 보고한다. 단변량 진단/검정은 첫 번째 변수만 사용한다. LOF는 선택한 모든 변수로 표준화 후 계산하며 그림만 첫 두 변수다.
- 기존 저장된 분석 실행, 요약·그림·테이블 대시보드 위젯, JSON/CSV 및 이미지 export 경로를 재사용한다. 저장된 분석 위젯은 실행 스냅샷이며 대시보드 필터 변경 시 자동 재분석하지 않는다. LOF 신규 데이터 추론 모델 저장은 제공하지 않는다.
- 앱의 해당 방법 설정에 이론 설명과 공식 문서 링크를 제공한다.

## 남은 개선 우선순위

| 우선순위 | 후보 | 필요한 설계/검증 |
|---|---|---|
| 높음 | 평균 차이 신뢰구간·효과크기, 다중비교 보정 | 전체/표본 경로 동일한 정의, 가족별 가설 범위 |
| 높음 | 범주형 교차표·카이제곱·Cramér V | 수치변수 없이 실행하는 별도 요청 모델, 희소 기대도수 검증 |
| 높음 | 시계열 리샘플링·결측 구간·자기상관 | 시간대·버킷 경계·빈 구간 및 대용량 집계 계약 |
| 중간 | 분류·트리·교차검증·특성 중요도 | 시간/그룹 분리, 데이터 누출 방지, 클래스 불균형 지표, 안전한 모델 직렬화 |
| 중간 | 연관규칙·빈발 패턴 | 트랜잭션 스키마, support/confidence/lift와 폭증 제한 |
| 중간 | 대규모 분포 스케치·공간 집계 | 정확/근사 구분, 오차 표기, ECDF/hexbin 래스터 서버 집계 |

후보 목록은 완료 주장에 포함하지 않는다. 현재 구현의 통계 가정·메모리·직렬화 경로를 유지하면서 다음 작업 범위를 정하기 위한 조사 결과다.
