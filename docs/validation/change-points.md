# ruptures 변화점 분석 검증

이 문서는 변화점 탐지의 회귀 검사·화면 확인을 재현하는 절차입니다. 알고리즘의 실행 범위와 해석은 [사용자 가이드](../product/change-points.md)에 정의합니다. 운영 성능·탐지 정확도의 보장을 의미하지 않습니다.

## 실행

저장소 루트에서 [개발 환경](../development/README.md)에 따라 의존성을 설치합니다. `ruptures==1.1.10`은 기본 런타임 lock에 포함됩니다.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/analytics -q
npm test --prefix frontend
npm run build --prefix frontend
.venv/bin/python tools/change_points_browser.py --output /tmp/prism-change-points-ui
.venv/bin/python tools/check_dependency_locks.py
.venv/bin/python tools/generate_agent_contract.py --check
node scripts/extract-i18n.mjs --check
.venv/bin/python tools/check_docs.py
```

브라우저 검사는 Chromium과 Playwright가 필요합니다. 별도 임시 디렉터리·임시 포트의 API 서버와 합성 데이터를 사용하고, 서버를 종료한 후 임시 데이터는 정리합니다. 운영 데이터나 외부 모델 서버는 사용하지 않습니다.

## 회귀 검사 범위

- `test_change_points.py`: 6개 실제 알고리즘, 4개 비용 함수, 3개 커널, 둘째 측정 변수에만 변화가 있는 다변량 신호, 복합 순서 정렬, 끝 행을 변화점에서 제외, 구간 통계와 경계 전후 키 확인.
- 잘못된 순서·중복·결측·무한대·상수 신호, 불가능한 구간 길이·윈도우·후보 간격, 샘플링·예측 모델 보관 요청, 실행 한도 초과를 검사합니다. 전체 분석 정책의 한도 초과는 행 스캔·데이터프레임 분석 전에 거절합니다. 기본 최근 구간 정책은 원본의 시간·복합 순서를 검증하고 `ORDER BY ... DESC LIMIT N`으로 서버에서 선택합니다.
- 5,001행 신호에서 탐지는 전 행을 사용하고 차트 표시만 축약하는지, 각 변화점의 양쪽 관측이 유지되는지 검사합니다.
- Polars·DuckDB 경로, Agent의 타입 지정 작업 제출과 실제 분석 실행, 원래 순서 키를 노출하지 않는 집계 결과 요약, 메타데이터 기반 완전한 측정 컬럼 추천을 검사합니다.
- 전체 분석 카탈로그의 입력 검증·실행과 API 실행→이력 복원→대시보드의 요약·표·그림 저장 계약에 새 방법을 포함합니다.
- `chartAxes.test.mjs`: 관측 순서와 두 경계의 위치·SVG 내보내기를 확인합니다. `chartRuntime.test.mjs`는 **프로덕션의 실제 ECharts 등록 목록**을 사용하여 두 경계선이 SVG 경로로 렌더링되는지 확인합니다. 전체 `echarts`를 가져와 누락된 컴포넌트를 가리는 검사는 사용하지 않습니다.

최근 구간 검사는 20,100행(기존 20,000행 한도 초과)을 섞어 저장하고 Polars·DuckDB 각각에서 원래 시간 순서의 마지막 60행과 같은 분석 결과가 나오는지 비교합니다. 이전 구간의 측정 결측은 허용하지만 선택 구간의 결측·경계에 걸친 중복 정렬 키·순서 결측은 거절합니다. 기본 한도, 사용자 지정 N, 비용·알고리즘 변경에 따른 N 상한도 검사합니다. Agent 요약은 구간 정책·행 수를 제공하고 실제 시작/끝 순서 키는 제외합니다.

## 화면 흐름과 개선 근거

촬영 조건·해시는 로컬 API·프로덕션 프런트엔드 빌드의 실제 실행을 기록합니다.

1. **설정 — 통과.** [설정 화면](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/change-points/01-configuration.png). 변화점 탐지와 개별 이상치 탐지의 목적을 구분합니다. 알고리즘에 맞게 페널티/분할 수, 커널/비용 함수, 윈도우 설정을 바꾸며 고급 탐색 설정은 접어 둡니다. 각 입력은 연결된 label을 사용하고 복합 순서는 기존 검색·추가·이동 컨트롤을 재사용합니다.
2. **실행 결과 — 통과.** [결과 화면](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/change-points/02-result.png). 20,100행의 원본에서 최근 240행을 선택한 실제 PELT 실행으로 구간 내 80/160 경계를 탐지합니다. 원본 전체 요구 시 실행 중단과 최근 구간 정책 복귀도 검사합니다. 브라우저 점검에서 발견한 MarkLineComponent 등록 누락을 수정하여 경계를 점선으로 표시합니다. 구간 통계 표 헤더와 관측 축은 한국어로 표시하며 CSV의 원래 필드 키는 유지합니다.
3. **대시보드 연결 — 통과.** [라이트](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/change-points/03-dashboard.png)·[다크](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/change-points/04-dashboard-dark.png). 같은 실행의 그림·요약·6행 구간 통계를 실제 저장하고 새로고침 후 표시합니다. 위젯 제목의 표 이름·지표도 번역합니다. 일반 런타임에서 경계선 컴포넌트 누락 경고와 JavaScript 페이지 오류가 없는지 확인합니다.

화면 캡처만으로 키보드·스크린리더의 모든 조합, 색상 대비 전체 규격 준수, 모바일 전체 흐름을 보장하지 않습니다. 좁은 표는 공통 가상 테이블의 가로 스크롤로 나머지 컬럼을 조회합니다. 사용자는 위젯 크기를 늘릴 수 있습니다. 차트는 첫 측정 컬럼만 표시하고 모든 컬럼의 값은 구간 통계에서 확인합니다.

## 실행 결과와 한계

2026-11-06, Python 3.12 환경에서 분석 모듈 **742개 테스트**, 프런트엔드 **36개 테스트 파일**, 프로덕션 빌드 및 위 브라우저 흐름을 통과했습니다. 변화점 전용 테스트는 53개입니다. 정확한 촬영 소스는 capture.json의 파일·해시를 기준으로 합니다.

합성 데이터의 알려진 경계를 찾은 것은 실제 운영 데이터에서의 정답률을 의미하지 않습니다. 일부 근사 알고리즘의 경계는 최적 분할과 다를 수 있습니다. 대규모 성능·동시 접속 부하와 실제 GLM/DeepSeek 등 외부 모델의 도구 선택 성공률은 이 검사에 포함하지 않습니다. API와 Agent 도구 계약을 검사했으며 운영 배포는 수행하지 않습니다.
