# 36개 기능 재점검: 05 데이터 탐색·스칼라 메타데이터

12–16 담당자가 해당 영역20라운드를 종료한 후 데이터 담당자에게05를 인계받았다. 이전 점검 완료를 승계하지 않는다. 최대50라운드이며 개선 발견 시0으로 재설정, **전체 영역3라운드 연속 무개선**일 때 종료한다.

각 라운드에서 데이터 표의 가상화·다중 정렬·우클릭 필터·헤더 요약, 저장 메타데이터 재사용·검색, lazy 컬럼 분포·범위/상수/결측/이진 타입, 범주 더보기·키보드·오류 재조회, 양테마3폭, 타입보정·원본 유지, API 입력·workspace 경계와 문서를 함께 확인한다. 같은 smoke를 새 라운드로 반복 집계하지 않도록 추가 가설/계산은 별도로 기록한다. 스크립트 준비 오류의 재실행은 같은 라운드에 포함한다.

| 라운드 | 전체 점검·추가 가설 | 결과·연속 무개선 |
| --- | --- | --- |
| 1 | 2,400행·300컬럼 전여정 API/UI·Decimal·이진·null·표의 2중정렬/typed필터·500재시도·더보기50개·키보드·1600/780/390px 양테마·타입보정 원본불변. 추가 legacy nested dtype 판정을 확인. | **방어 개선 / 0**. 실제 중첩 업로드는 기존422로 차단되므로 사용자 업로드 실패를 주장하지 않는다. 그러나 engine이 BIGINT[]/INT64[3]/DOUBLE[] 등을 스칼라 수치로, TIMESTAMP[]를 시간으로 판정하고 프론트 stale numeric:true가 중첩을 numeric으로 표시하는 단위 실패를 재현. []를 스칼라 숫자/시간에서 제외하고 프론트 nested를other로 분류. 전5실패14통과→관련87통과, 프론트13통과, 추천/통계63통과. 정상 스칼라·등록동작 유지. |
| 2 | 전여정 반복 +100,001행의 기본 random10,000 UI와 random/first/last 실제10,000행 집계 보존. | **호환성 개선 / 0**. 추가 scalar ENUM 라벨 검토에서 새 방어가 `ENUM('a < b')`/`ENUM('[other]')`까지 제외하는 단위 회귀를 발견했다. 배열 접미사·컨테이너 접두사만 검사하도록 좁혀 정상 enum 텍스트를 유지한다. 전1실패→수정 후14프론트검사 통과. |
| 3 | 전여정 전체 +소규모 범주 분모·first/last 정확한 경계, 실제 헤더 click/역방향drag/키보드·범주OR·더보기·다크/모바일. | **UX 개선 / 0**. 실제 캡처의 조건 칩에19.833333333333332 긴꼬리 노출. 헤더 범위의 표시만6유효숫자·≈로 줄이고 정확한 요청값·title/aria 유지. 순수 경계8검사 통과. |
| 4 | 전여정 전체 +저장 메타데이터 재조회/legacy 누락시1회승급·버전/동시성 계약12검사, 실제 칩 tooltip/ARIA 원값·표시축약 검증. | 신규 개선 없음 / 1. 수정 전 완료한 UI 실행은 카운트하지 않고 최종 수정 후 전체 재수행. 실제 칩의 title·ARIA 원값과 ≈축약·서버필터 결과 일치. |
| 5 | 전여정 전체 +100,001행 random/head/tail10,000건, Unicode·HTML 문자열 범주 라벨의 실제 UI/분모·알림창/이미지노드 미생성 확인. | 신규 개선 없음 / 2. 실제 글자와 원래 범주 빈도 유지. |
| 6 | DuckDB 전여정·범주 분모/head/tail 재대조. 최초 binary 포함 Parquet 업로드422를 확인하고 최소3행으로 원인 확인. | **실제 결함 / 0**. engine.rows의bytes가 profile_json으로 그대로 유입. Polars와 같은hex표현으로 변환. 전DuckDB1실패·Polars1통과, 수정 후 DuckDB 전체여정·형변환·분포까지 성공, 관련101검사 통과. |
| 7 | Polars 전여정·binary/스칼라/메타 재사용, 300컬럼 lazy·503이 아닌 명시500재시도·workspace·모바일/키보드·문서 전체 재검토. | 신규 개선 없음 / 1. 타입/필터/원본불변 계약 유지. |
| 8 | DuckDB 전여정·100,001행의 실제 기본10,000표본/처음/마지막 분포·두엔진binary표현·실패/권한/모바일/문서 재검토. | 신규 개선 없음 / 2. 300컬럼전여정과세가지창10,000유효행 집계 유지. |
| 9 | Polars 전여정·5행 범주 분모/빈도·정확한head/tail2행, 수치칩/메타/중첩 방어·실패·workspace·키보드/모바일·문서 최종 재검토. | 신규 개선 없음 / 3. 종료. |

실행: `.venv/bin/python tools/audit36_exploration_browser.py --round N --output /tmp/audit36-exploration/rNN --dist /tmp/audit36-statistics-dist`. 외부 모델은 호출하지 않으며 독립 임시 카탈로그·loopback API·실제 Chromium을 사용한다. `exploration_review_browser.run`의 전체 흐름에 매라운드 추가 사례를 붙였다. 실제300컬럼중 전체컬럼을 eager 조회하지 않는 것, 보이는 테이블 셀500개 미만, 탭 기술통계에서 원천query/distribution 요청이 늘지 않는 것을 검사한다. 취소/cluster JWT 권한은 공통 인프라의 통합 인수에 연결한다.

문서는 [데이터 탐색](../product/data-exploration.md)의 nested 처리 안내·새 검증 링크를 보강한다. 기존 등록 nested 차단과 내부 classifier 방어를 혼동하지 않는다.


![05 R2 대형 데이터 기본 표본](../images/audit36-exploration/05-r02-15-large-default-sample.png)
![05 R3 긴 숫자 칩 발견](../images/audit36-exploration/05-r03-04-drag-range-result.png)
![05 R4 표시만 축약](../images/audit36-exploration/05-r04-04-drag-range-result.png)
![05 R4 모바일 분포](../images/audit36-exploration/05-r04-12-detail-dark-390.png)

각 라운드 JSON 및 유형 방어의 전후 테스트 로그는 `evidence/audit36-exploration/`에 보존한다. 성공한 테스트 묶음에는 중복이 있으므로 합산하지 않는다. 헤더 브러시의 추가 실제UI 검사는 라운드3·4의 보강 증거이며 별도 라운드로 세지 않는다.


최종 종료는 **05영역9라운드, 마지막 R7–R9 전체영역 연속3회 무개선**이다. R1스칼라 방어, R2ENUM호환, R3숫자칩 표시, R6DuckDB binary업로드 발견 때마다0으로 재설정했다. R4·R5의 무개선 누적은R6에서 폐기했다. 50회 최대치를 채웠다고 주장하지 않는다.

최종 근거: 101개 엔진/분포/메타 검사, 63개 추천·통계계약, 14개 프론트 분포, 8개 표 상태/표시 검사 통과. TypeScript·사설Vite 빌드·공백·문서 링크 검사 정상. 테스트 묶음을 합산하지 않는다. 로컬workspace404를 cluster JWT·운영pod 취소 검증으로 확대하지 않는다.

![05 R8 DuckDB 대형 표본](../images/audit36-exploration/05-r08-15-large-default-sample.png)
![05 R9 최종 모바일](../images/audit36-exploration/05-r09-12-detail-dark-390.png)
