# 업무 서비스와 차트 옵션 분리

기준: `7cfd599` 이후의 후속 리팩토링. [현재 구조·테스트 안내](../development.md)를 함께 참고한다.

## 적용한 경계

- `main.py`는 ASGI 앱 생성만 호출한다. `bootstrap/application.py`는 라우터·middleware·정적 UI를 조립하고 `bootstrap/lifecycle.py`는 시작·종료를 담당한다.
- 데이터셋 HTTP 요청은 `features/datasets/api.py`, 실제 데이터 등록·Join·Pivot·조회·차트·분석·내보내기는 `service.py`를 사용한다. durable worker도 같은 service를 호출한다.
- HTTP 작업 접수 응답은 `api/jobs.py`에 둔다. 커넥터와 전처리 endpoint가 앱 진입점을 역으로 import하지 않는다.
- 대시보드는 API, 요청 schema, 캔버스 검증 policy, 저장 service를 분리한다. 과거 버전 복구도 동일 저장 service를 사용해 검증을 유지한다.
- `chartOptions.ts`는 React·DOM·실행 중 locale 상태에 의존하지 않는다. `localizedChartOptions.ts`가 번역 라벨을 주입하고 `ChartView.tsx`는 렌더러·이벤트·선택·내보내기를 담당한다.
- 옵션 검사는 `.tsx` 소스의 특정 문자열 위치를 잘라 실행하던 방식에서 전체 순수 모듈을 로드하는 방식으로 변경했다.

## 유지한 계약

변경 전 소스의 앱과 새 factory 앱의 OpenAPI를 비교했다. 95개 경로, operation의 파라미터·요청·응답 및 component schema가 동일하다. 문서 분류용 route tags 추가는 비교에서 제외했다.

작업 종류·payload·202 응답·idempotency key·원본 파일 정리·workspace·버전 pin·worker 계정 재검사·결과 basis를 유지한다. admission, outbox, lease, fencing을 업무 서비스에 옮기거나 생략하지 않았다. 별도 브로커에 Python callable을 보내는 구조도 도입하지 않았다.

## 계산 효율

누적 막대는 group/category 쌍마다 원본을 `findIndex`하던 방식에서 group → category → 원본 index를 한 번 구성하는 방식으로 바꿨다. 중복 조합은 기존과 같이 첫 행을 사용하며, 없는 조합은 0과 선택 정보 없음으로 유지한다. 문자열 구분자로 키를 합치지 않아 category/group 내용에 따른 충돌을 피한다.

산점도·버블은 그룹마다 전체 행을 다시 탐색하던 방식에서 한 번의 순회로 그룹별 점을 만든다. 그룹·그룹 내부 순서, 원본 selection index, 버블 크기 계산을 유지한다. 최댓값은 큰 배열을 함수 인자로 펼치지 않고 reduce로 계산한다. 이는 옵션 구성의 반복 탐색을 줄인 것이며 전체 서비스의 처리량이나 GPU 성능 향상률을 새로 보장하지 않는다.

## 새 회귀 항목

- HTTP와 worker 조회의 행·열·정렬·총행 수·결과 근거 및 pin scope 비교.
- 접수 전 접근 거부 시 enqueue 금지와 idempotency key 전달 유지.
- worker에서 비활성 계정 거부 및 실패 후 pin scope 정리.
- 공개 dataset definition에서 내부 저장소 위치 제거.
- 별도 프로세스에서 demo worker 실행 시 `app.main`과 앱 factory가 import되지 않음.
- 누적 막대의 중복·결측 조합·문자열 키 충돌 방지·선택 정보 유지.
- 산점도 그룹 순서·선택 정보·버블 크기·번역 라벨 및 입력 불변성.

## 범위

이번 단계는 데이터셋·대시보드 업무 서비스와 차트 옵션 계산의 경계를 확립한다. 기존 SQLite/PostgreSQL 저장소나 Polars/DuckDB 연산을 재작성하지 않았다. 커넥터 provider별 adapter 분리, AI 도구 등록부, 프런트 전체 상태 모델, 버전·권한 기반 query cache, DAG 중간 결과 공유는 이 변경에 포함하지 않는다. 각 기능 계약을 별도로 검증하며 확장할 수 있는 출발점이다.

## 검증 기록

- Polars / DuckDB 각각 449 passed, 52 skipped. skip은 별도 인프라·조건을 요구하는 항목이며 통과로 계산하지 않았다.
- 데이터 모듈 단독 실행 124 passed, 4 skipped.
- 프런트 78개 검사, TypeScript/Vite 빌드, 12개 언어·1,967개 메시지 검사 통과.
- 실제 로컬 API와 결정적 시험 모델의 브라우저 검사 통과: 저장 AI 재열람 무호출, 결과→대시보드 배치, 예약 진입, 가로폭 맞춤, 표 필터·정렬.
- 6개 화면의 1440/780/390px, 라이트·다크, 설정 탭, 325열 조회, 키보드 포커스·대화상자 종료 검사 통과.
- 기존 UI 번들 크기 경고·라이브러리 deprecation 경고는 남아 있다. 실제 운영 배포와 상용 모델 품질 검증은 수행하지 않았다.
