# 통계 안내의 근거와 설계 원칙

이 문서는 초보자 분석 안내에 사용한 외부 근거와 적용 범위를 기록합니다. 현재 앱의 실행 가능 방법·입력 검증 계약은 제품 문서와 코드가 기준이며, 아래 출처가 새로운 방법이나 앱 동작을 의미하지는 않습니다.

## 출처

- **UCLA Statistical Consulting Group, “Choosing the Correct Statistical Test in SAS, Stata, SPSS and R.”**
  https://stats.oarc.ucla.edu/other/mult-pkg/whatstat/
  페이지는 표의 후보들을 “general guidelines”라 하고 “hard and fast rules”가 아니라고 명시합니다. 결과 변수 유형과 독립 집단·대응 집단 구조를 함께 살펴 후보를 정리합니다. 이 사이트 표는 개괄 자료이므로 개별 분석의 모든 조건을 대체하지 않습니다.
- **NIST/SEMATECH Engineering Statistics Handbook, “What assumptions are typically made?”**
  https://www.itl.nist.gov/div898/handbook/prc/section1/prc12.htm
  해당 장의 절차에 정규성·시간상 비상관 가정을 열거하고 histogram/normal probability plot과 작은 정규성 이탈에 대한 강건성을 언급합니다. 이 장의 설명을 모든 통계 모형에 일반화하지 않습니다.
- **American Statistical Association, “Statement on Statistical Significance and P-Values.”**
  https://www.amstat.org/asa/files/pdfs/P-ValueStatement.pdf
  여섯 원칙 중 p-value는 효과 크기·결과 중요도를 측정하지 않고 과학적 결론을 threshold 통과 여부만으로 내리지 않아야 한다고 설명합니다. 불확실성 구간 등 추정 중심 방법도 함께 다룹니다.
- **Shmueli, Galit (2010), “To Explain or to Predict?”, Statistical Science 25(3), 289–310.**
  https://doi.org/10.1214/10-STS330
  설명·예측·기술 목적을 구분하고 설명력이 예측력을 자동으로 보장하지 않는다는 점을 분석 목표 선택에 반영합니다. 이 논문은 제품 분석모델의 인과 타당성을 인증하는 출처가 아닙니다.
- **GraphPad Prism 11 Statistics Guide, “Interpreting results: Mann-Whitney test.”**
  https://www.graphpad.com/guides/prism/latest/statistics/how_the_mann-whitney_test_works.htm
  Mann–Whitney는 순위 분포를 비교하며 두 분포의 모양이 같다는 조건 아래서만 중앙값 비교로 볼 수 있다고 설명합니다. Prism에 적합한 해석 문구 확인에 사용했습니다.
- **StatPearls / NCBI Bookshelf, “McNemar and Mann-Whitney U Tests.”**
  https://www.ncbi.nlm.nih.gov/books/NBK560699/
  대응 이진 결과와 독립 표본 순위 검정을 구분하고 Mann–Whitney를 중앙값 검정으로 해석하기 위한 유사 모양 조건 및 효과·불확실성과 함께 결과를 해석할 원칙을 제시합니다.

## 제품 안내로 옮긴 원칙

1. 질문/목적, 결과값 유형, 대상의 대응·반복·시간 구조가 분석 이름보다 먼저다.
2. 독립 집단 검정과 같은 대상의 전후 검정을 섞지 않는다. 행 개수가 같아도 짝이 성립하지 않는다.
3. 평균을 목표로 하는 분석과 순위 분포를 목표로 하는 분석은 서로 자동 대체되지 않는다. Mann–Whitney를 일반적인 중앙값 비교로 단정하지 않는다.
4. Shapiro–Wilk 등 단일 정규성 검정 결과를 보편적인 parametric/nonparametric 자동 전환 게이트로 쓰지 않는다. 절차마다 가정이 다르며 자료 시각화, 잔차, 표본 크기, 목표 추정량을 고려한다.
5. 효과 추정치와 단위, 불확실성 구간, 표본 크기, 설계와 제한을 p-value와 함께 설명한다. p-value 단독으로 실무 중요성·무효·인과성을 선언하지 않는다.
6. 설명/추론과 새 관측 예측은 다른 목적이다. 예측 주장은 학습과 분리된 평가 근거가 필요하고, 시간 자료는 시간 순서를 보존해야 한다.
7. 목적과 설계가 불확실하면 탐색을 시작점으로 안내하고 전문 검토가 필요한 상황을 명시한다. 추천은 자동 실행이나 설계 인증이 아니다.

외부 출처 검색·열람 기록(2026-11-17): 위 UCLA, NIST, ASA, GraphPad, NCBI 페이지를 열어 관련 내용을 확인했습니다. Shmueli 논문은 DOI·검색 결과와 공개 논문 사본에서 제목·저자·초록을 확인했습니다. Penn State STAT 500 Lesson 07은 직접 열람 시 timeout되어 이 문서의 근거로 사용하지 않았습니다.
