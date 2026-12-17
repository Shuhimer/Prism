# 개발 검증 기록과 재현

[English](README.md) · 한국어

[실제 모델 및 오프라인 에이전트 품질 평가](agent-quality.ko.md)

> 이 디렉터리는 날짜·기준 커밋이 있는 개발 검증 기록과 재현 절차를 보관합니다. 여기에 나온 테스트 수, 측정값, 캡처는 각 기록 시점의 근거이며 현재 빌드나 운영 상태를 나타내지 않습니다. 한국어 사용자 안내는 [Prism 사용자 가이드](../product/user-guide.ko.md), 설치 절차는 [설치 가이드](../install/README.ko.md)에서 확인하세요.

2026-11-17 통계 입문 흐름 검토: [목적·설계 중심 분석 길잡이와 결과 읽기](statistics-guidance-review-20261117.md). 실제 화면과 통계 자료를 바탕으로 기존 전문 카탈로그 앞에 안내 경로를 추가했습니다.

2026-11-16 UX·응답 속도 검토: [조회·분석·렌더링·화면 동작 30라운드](latency-ux-review-20261116.md). 3초 목표의 UI 피드백·첫 결과·장기 분석 완료를 나누고, 정확한 통계·권한·내보내기 계약을 유지합니다.

에이전트 분석 선택 검토 기록: [방법·컬럼·입력 검증과 실행](agent-analysis-selection-review.md).

[분석 방법 97개 입력·결과·추천 검토 기록](analysis-model-input-result-review.md): 해당 보고서에 기록된 모델별 최대 30라운드, 연속 3회 무수정 종료, 유효 라운드 291회.

2026-11-09 [컬럼 선택·추천·정규성 진단과 방법론 분류 검토](column-selection-methodology-review.md): 최대 30라운드 중 27차 종료, 마지막 3회 추가 개선 없음.

## 검증 산출물 보관 정책

Git에는 테스트 코드·재현 명령·검토 설명을 유지합니다. 반복 촬영한 PNG, 브라우저/벤치마크 JSON, 로그, HTML 결과와 토론 원시 기록은 커밋하지 않습니다. 아래 문서는 작성 당시의 검토 설명이며, 원시 산출물은 2026-11-09 저장소 정리에서 제거했습니다. 필요한 검증은 해당 도구를 다시 실행해 로컬 `.tools/` 또는 `/tmp/`, CI artifact에 저장하세요. 과거 산출물이 필요하면 정리 전 커밋의 Git 이력에서 확인할 수 있습니다.

2026-11-09 저장소 정리 당시 사용자 문서가 참조하던 이미지 211개를 유지했고, 그중 검증 결과 폴더의 32개를 `docs/images/guide/examples/`로 옮겨 링크를 갱신했습니다. 이 수치는 당시의 정리 기록입니다. 촬영 메타데이터 JSON은 설치/사용 안내에 필요하지 않아 제외했습니다. [개발 산출물 정책](../development/README.ko.md#검증-산출물과-가이드-이미지)을 참고하세요.

자동 검사는 특정 커밋·환경의 증거입니다. 운영 배포의 부하·인증·외부 연결·복구 검증은 [운영 인수](../operations/production-readiness.md)에서 별도로 기록합니다.

| 대상 | 실행·근거 |
| --- | --- |
| 차트·분석 재선정 | [각 5개 관점·최대 30라운드, 구현·제거 의견·실제 검증](chart-analysis-reassessment.md) |
| 차트·분석 확장 각10사이클 | [5개 관점×5라운드 토론·선정·구현·검증](chart-analysis-expansion.md) |
| 2026-11-08 기능 36영역 재점검·189회 기록 | [영역별 실제회차·마지막무개선3회·통합검증·설치인수제약](feature-audit-progress.md) |
| 남은 10개 기능 순차 점검 | [모델링·데이터 관리·홈·모델·권한·설정·예약·공유·운영·설치](remaining-features-review-20261108.md) |
| 최대 30라운드 후속 점검 — 5회 종료 | [복수 질문·관찰 실패·중단 제안 실행 차단·조기 종료 근거](agent-thirty-round-followup.md) |
| 에이전트 20라운드 후속 개선 | [실행·복원·취소·원천 버전·SQL 재사용·최종 검증](agent-twenty-round-improvements.md) |
| 에이전트 10라운드 개선 | [맥락·응답 적용·완료 안내·모바일·영수증 복구·당시 최종 캡처](agent-ten-round-improvements.md) |
| 에이전트 입력창·앱 제어 | [전체 메타 탐색·설정 저장·권한·메뉴 이동·기록 당시 UI](agent-app-control.md) |
| 에이전트 동작·UX 점검 (2026-11-08) | [화면별 새 캡처·검증 결과·우선 개선 8건](agent-ux-audit-2026-11.md) |
| AI 에이전트 실행·캡처 재검증 | [3만 행·300컬럼, 질문 복구, 실제 분석·8객체 저장, 오류·모델·모바일](agent-capture-review-20261107.md) |
| 설명 밀도와 문맥 도움말 | [SQL·차트·분석·설정 전후와 키보드·터치 검증](contextual-help-design.md) |
| 전체 UI 디자이너 상세 검토 | [작업별 판정·전후 화면·반응형·스크롤·설정 개선](designer-review-f09f6f3.md) |
| SQL 상대 날짜·증분 보관 | [시간식·워터마크·최대 행/기간·빈 버전·JDBC 검증](sql-temporal-retention.md) |
| 쿼리 데이터셋 최종 등록 | [실제 JDBC·테이블 목록·SQL 테스트·확정 등록·모바일](sql-registration.md) |
| 로컬 외부 서비스 통합 | [실제 DB·파일·SMTP·OIDC·분산 실행·환경 제약 및 재현](local-integrations.md) |
| PostgreSQL 실제 연결 | [임시 실제 DB·UI 등록·SQL·갱신·시간 초과·재현](postgres-connector.md) |
| 헤더 분포 선택·더보기 | [숫자 구간·문자 다중 선택·검색/페이지 팝업](header-brush.md) |
| 대형 표 헤더 요약 | [100만 행·300컬럼 캡처와 요약 지연 중 행 조회](header-summary-large.md) |
| 표 기능별 UI·UX와 헤더 요약 | [14단계 캡처·헤더 직접 정렬·필터 반영 분포](table-ux-audit-3b6ad5c.md) |
| 자료형별 표 조작·다중 정렬 | [셀 우클릭·헤더 필터·5순위 정렬·재사용 구조](table-interactions.md) |
| 데이터가 있는 화면의 후속 UX | [작업 이동·지표 정보·표 조건 요약](ui-ux-loaded-aaf01c5.md) |
| dc83ecc 이후 10개 관점·10라운드 서비스 검토 기록 | [24개 후보·추진 14건·조건부/보류/철회](service-review-dc83ecc.md) — 기준 dc83ecc, 구현 계획 |
| 남은 UX 후보 후속 구현 | [유형 필터·결측률·설정 이동·분석 안내 검증](ux-remaining-candidates.md) |
| UI 감사 후속 개선 | [지연 분포·편집창·모바일 보고 검증](exploration-reporting.md) |
| 전체 UI 기능별 상세 촬영 | [42개 분석·34개 차트·설정·팝업의 검토와 수정](ui-detail-audit.md) |
| 분석별 자동 처리·하이퍼파라미터 | [양 엔진·실제 모델·화면 입력 검증](analysis-controls.md) |
| ruptures 다중 변화점 | [알고리즘·입력·Agent·대시보드·테마 검증](change-points.md) |
| 전체 UI 상세 재점검 | [화면별 판단·개선·검증](ux-detail-followup.md) |
| 예측 시뮬레이션 사용성 | [화면 검토·개선·브라우저 검증](simulation-design-review.md) |
| 2026-11-06 서비스 재점검 기록 | [전체 테스트·다국어·브라우저 확인](service-recheck-20261106.md) |
| 조건부 과제 우선 구현 | [B01–B05 제공 범위와 검증](conditional-improvements-20261106.md) |
| 전체 서비스 개선 구현 | [A01–A16 구현·검증·남은 범위](service-improvements-20261106.md) |
| 전체 서비스 개선 계획 | [10개 관점·10라운드 검토](service-improvement-debate-20261105.md) — 구현 계획과 인수 기준 |
| 관리자 연결 설정·전반 UI/UX | [변경 및 실제 화면 검증](admin-connections-ux.md) |
| 모듈 단위·두 엔진·브라우저·클러스터 | [개발 안내](../development/README.ko.md), 해당 커밋의 GitHub Actions |
| 100,000,001행 Parquet | [측정 범위와 재현](scale.md), Polars, DuckDB |
| 30,000행·300컬럼 HTTP 동시 조회 | [해당 실행의 기준선과 접수 포화](http-wide-baseline.md) — 기록 당시 4/16 client, 실제 API, 운영 SLA 아님 |
| 로컬 대표 부하 | 기록된 과거 측정 |
| 개선 기능 합성 부하 | 기록된 과거 측정, `tools/improvement_benchmark.py` |
| 클러스터 실험 | 기록된 과거 측정, `tools/cluster_infra.py` |
| 차트 렌더링 | 기록된 과거 측정, 아래 재현 명령 |

보고서에 인용한 JSON 측정값은 해당 실행의 과거 실측 기록입니다. 새 실행은 별도 보고서로 저장해 기록 시점의 결과를 보존하세요. 소프트웨어 WebGL 측정은 물리 GPU 성능 향상의 증거가 아닙니다. 작은 표본의 p95나 합성 부하를 일반적인 사용자 SLA로 확대하지 않습니다.

## 차트 렌더링 재현

개발 의존성, frontend `npm ci`, 문서화된 전체 갱신 순서는 빌드 → 사용자 가이드 → 차트 화면 → 분석·시뮬레이션·메뉴 화면입니다. Python Playwright·Pillow와 Chromium이 필요합니다. 저장소 루트에서 실행합니다.

```bash
.venv/bin/python -m playwright install chromium
PRISM_BENCHMARK_PYTHON=.venv/bin/python node tools/chart_render_benchmark.mjs --report /tmp/prism-chart-render.json
```

시스템 Chromium/Chrome을 우선 탐색하며, `PRISM_CHROMIUM_PATH`로 실행 파일을 지정할 수도 있습니다. 없으면 Playwright 설치 브라우저를 사용합니다.

새 DOM/chart/context를 각 회차마다 생성하며 네트워크·서버 쿼리 시간을 포함하지 않습니다. 브라우저 프로세스·shader 캐시는 남을 수 있습니다. 요청한 렌더러와 실제 렌더러, driver, 개별 표본을 함께 기록합니다. WebGL 미지원 시 Canvas fallback도 결과에 기록하므로 요청 모드만 보고 GPU 측정으로 판단하지 마세요.

## 문서와 배포 트리

`python tools/check_docs.py`로 내부 파일 링크를 확인합니다. 신규 문서를 stage한 뒤 `git checkout-index --all --prefix=/tmp/prism-doc-check/`로 Git 추적 파일만 추출해 동일 검사를 수행하면 로컬 미추적 파일에 대한 의존도 확인할 수 있습니다. 이 작업은 의존성 신규 설치 검증과는 별개입니다.

## 개발자를 위한 사용자 가이드 화면 재생성

사용자 가이드의 `docs/images/guide/` 화면은 현재 앱 빌드와 임시 로컬 카탈로그에서 생성합니다. 운영 데이터·외부 모델·SMTP를 사용하지 않습니다.

```bash
.venv/bin/python tools/refresh_documentation.py
```

문서화된 전체 갱신 순서는 빌드 → 사용자 가이드 → 차트 화면 → 분석·시뮬레이션·메뉴 화면입니다. Python Playwright·Pillow와 Chromium이 필요합니다. `PRISM_CHROMIUM_PATH`로 브라우저 경로를 지정할 수 있습니다. 로컬 포트 18089를 비워 둡니다. 차트와 분석 검사는 기본적으로 임시 포트를 할당합니다. 실행기는 예제 CSV와 화면을 갱신하고 종료 시 임시 카탈로그·API를 정리합니다. 이미지의 파란 번호는 캡처 직전에 추가하는 문서용 DOM 표식입니다. `guide/capture.json`에 기준 커밋·화면 크기·언어·데이터 범위·브라우저 오류를 기록합니다. 전체 촬영 목록에는 촬영 시각, 기준 커밋, 실제 runtime 소스의 SHA-256, 이미지별 크기·해시를 기록합니다. 커밋 전 촬영도 소스 해시로 구분합니다.

화면 변경 시 가이드의 번호·버튼 이름·예제 결과도 함께 대조하세요. 작업 화면은 viewport 단위로 촬영하므로 긴 본문과 고정 사이드바를 한 장으로 늘리지 않습니다. 메뉴가 숨겨진 보고 화면은 전체 보고서로, 응답 표면은 해당 영역만 따로 촬영할 수 있습니다. 캡처는 로컬 관리자 화면이며 외부 공유 권한, 실제 DB 연결, AI 응답 또는 메일 발송의 검증 자료로 사용하지 않습니다.

전처리 그래프는 크기 측정 뒤 노드가 숨김 상태가 아닌지와 화면 안에 있는지 확인한 후 현재 viewport를 캡처합니다. 캡처 이미지의 각 노드 영역에서 색상 테두리가 실제로 그려졌는지도 검사합니다. DOM에는 있지만 PNG에서 빠지는 경우 짧게 재시도하며, 계속 실패하면 기존 가이드 이미지를 교체하지 않습니다. 연결선·텍스트·설명 일치는 최종 이미지에서 별도로 확인합니다.

## 분석과 대시보드 연결 재현

`PYTHONPATH=backend pytest backend/tests/analytics -q`는 실행 시점의 분석 카탈로그 전체 방법에 대해 실제 분석 API, 저장 실행 복원 및 가능한 표시 형식의 보드 저장·조회를 포함한다. 학습 데이터와 홀드아웃 분리, 안전한 JSON 예측기의 scikit-learn 동등성, 연관규칙·생존곡선의 수치 기준, 마이크로초 시계열도 검사한다.

`npm --prefix frontend run build` 후 `python tools/analytics_acceptance.py`는 임시 API와 Chromium에서 분류 설정·CV 실행·확률 시뮬레이션·대시보드 저장 및 재접속을 검사한다. 합성 400행과 9개 위젯으로 `.tools/acceptance/analytics/`에 검증 화면을 저장한다. 문서 갱신은 `--output docs/images/analytics`를 명시한다. 이는 실제 외부 인증·공유 인프라·대규모 성능 검증을 대신하지 않는다.

두 변수 표면 검사는 `backend/tests/analytics/test_response_surface.py`에 있다. 다변량 선형 기준값, 나머지 변수 고정, 이진·다중분류의 선택 확률, 외삽, 상수 출력, 최대 격자, 잘못된 축·범위·해상도 및 저장 설정을 검사한다. `python tools/analytics_acceptance.py --surface`는 실제 UI에서 클래스 선택·범위 변경·히트맵·3D 회전·보드 저장 후 새로고침을 검증하고 `surface-*.png` 화면 3장을 생성한다.

## 전체 작업 메뉴·AI 맥락 검증

`backend/tests/analytics/test_catalog.py`는 모든 실행 방법이 정확히 한 분야에 속하는지와 HTTP 카탈로그를 검사한다. AI 도구 루프는 동일 카탈로그와 화면 분야를 전달하고 원본 행을 포함하지 않는지 확인한다. 프런트엔드 테스트는 다른 화면으로 이동할 때 대시보드 필터·분석 설정이 agent 맥락에 남지 않는지 확인한다.

`python tools/analytics_acceptance.py --surface --navigation`은 목적별 방법 제한, 다른 화면에서 돌아왔을 때 분석 유지, 이력 복원과 분야 이동, agent 텍스트 맥락, 다크 테마, 모바일 메뉴, 표면 저장·복원을 실제 브라우저에서 검사한다. `python tools/improvement_acceptance.py`는 임시 서버와 모의 텍스트 모델을 사용해 여섯 화면의 1440/780/390px 배치·두 테마·전체 설정 탭·가상 표 필터·대시보드 작업을 검사한다. 외부 모델 제공자의 실제 서비스 검증을 의미하지 않는다.


## CI와 임시 산출물

CI는 두 엔진의 backend, frontend, 실제 cluster, 독립 browser 작업을 실행한다. browser는 `improvement_acceptance`, `charts_acceptance`, `analytics_acceptance --surface --navigation`을 실행하며 `.tools/acceptance/`를 7일 artifact로 보존한다. cluster는 `PRISM_RUN_CLUSTER_TESTS=1 PRISM_RUN_BACKUP_TESTS=1 PRISM_BROWSER_TESTS=1`을 사용한다. Chromium은 CI에서 설치하고 테스트의 Python 인터프리터를 자식 프로세스에도 유지한다.

`python tools/charts_acceptance.py`는 기본적으로 `.tools/acceptance/charts/`를 사용한다. 차트 가이드 갱신은 `python tools/charts_acceptance.py --output docs/images/charts`로 실행한다. `capture_user_guide.py`는 문서 전용 도구이므로 기존처럼 추적 문서·화면을 갱신한다. 일반 acceptance가 가이드 파일을 바꾸면 CI에서 실패한다. `python tools/capture_guide_screens.py --language ko`(또는 `en`)는 실습용 매출 CSV로 `docs/images/{ko,en}-guide/`의 핵심 가이드 화면를 다시 촬영한다. 먼저 프런트엔드를 빌드한다.

`cluster_infra.py up`은 상태 파일만 있고 실제 서비스가 없거나 중지된 경우 실패한다. `down`은 지정된 시험 컨테이너 제거에 성공한 뒤 해당 도구가 만든 자격증명·상태 파일만 제거한다. daemon 장애 때는 재시도에 필요한 상태를 보존한다.

## 긴 작업 화면과 전처리 노드 표시

`improvement_acceptance`는 1440/780/390px에서 주요 화면을 검사하며, 긴 본문을 스크롤해도 좌측 메뉴 위치가 유지되고 우측 설정의 실행 버튼에 접근할 수 있는지 확인한다. AI 패널은 데스크톱·모바일 700px 높이에서 닫기·보내기 버튼을 확인한다. 전처리 출력 이름 변경과 자동 정렬 후 노드가 숨김 상태로 남지 않는지도 검사한다.

2026-11-04 문서 갱신 기록에서는 프런트엔드 104개 테스트·빌드, 위 브라우저 검사, 당시 34종 차트, 분석·시뮬레이션 검사를 통과했다. 별도 임시 API에서 전처리 QA를 실행하여 두 소스·Join·Concat·분기·4개 출력(80/80/160/40행)과 노드 이동·모의 AI 설정 적용을 확인했다. 화면 30장은 해당 실행에 사용한 동일 빌드에서 재생성하고 이미지 해시를 검사했다.

## 표 스크롤 회귀 확인

`tools/improvement_acceptance.py`는 80행·325컬럼 표에서 실제 마지막 셀까지 가로·세로 이동하고, DOM 셀 수가 제한되는지 확인합니다. `tools/capture_user_guide.py`는 1,440행 대시보드 표를 작은 높이로 줄이고 데이터 기준을 펼친 경우에도 표 하단과 마지막 행·열에 접근할 수 있는지 확인합니다. 촬영용 Chromium의 기본 `--hide-scrollbars` 옵션을 해제했으므로 문서 이미지에도 실제 스크롤바가 표시됩니다. 데이터가 화면에 모두 들어오는 축에는 스크롤바가 필요하지 않습니다.

## UI/UX 상세 점검

설정·분석 메뉴·전처리·대시보드의 점검 항목, 수정 이유와 검증 경계는 [UI/UX 검토](ui-review.md)를 참고하세요.


## 분석 입력과 모델 검색 회귀

`backend/tests/analytics/test_all_methods_contract.py`는 실행 당시 카탈로그의 전체 방법을 Polars/DuckDB 메타데이터 경로와 정상/결측 데이터의 조합에서 사전 검증 후 실제 실행합니다. 모든 방법에 잘못된 자료형 입력도 주어 실행 전 오류가 나오는지 확인합니다. 별도로 업로드 5개 형식, 늦게 나타나는 값, DOUBLE 플래그 불일치, 날짜·시간대, 전부 결측인 Join 키를 검증합니다.

`tools/analysis_inputs_browser.py`는 빈칸이 섞인 숫자 CSV 업로드 → 대응 검정의 변수 수 오류 표시 → 수정 후 실제 분석까지 실행합니다. HTTP URI 유효성, 모델 목록 선택·직접 입력·선택적 토큰도 검사하며 목록 응답은 합성 응답을 사용합니다. `backend/tests/ai/test_model_discovery.py`는 실제 로컬 HTTP 서버에서 토큰 유무와 리다이렉트 차단을 확인합니다. 상용 모델의 추론 품질 검증은 아닙니다.

좌측 목록 검증(`tools/sidebar_library_browser.py`)은 합성 데이터셋 250개와 대시보드 200개로 가상 스크롤, 마지막 항목 접근, 검색·정렬, 목록 확대·복원, 키보드 탭 전환과 작은 화면 배치를 검사합니다. 합성 목록의 원본 데이터 조회 성능을 측정하는 검사는 아닙니다.

`tools/column_search_browser.py`는 351개 컬럼의 즉시 입력 검색, 한글 조합 중 Enter 보호, 방향키·Enter·Esc·Tab, 다중 컬럼 목록 검색 및 모바일 배치를 검증합니다. `tools/model_registration_browser.py`는 로컬 HTTP 제공자의 모델 조회부터 토큰 암호화 저장·재조회까지 실행하고, 암호화 키 누락 안내도 검증합니다. 실제 사내 모델 서버의 접속 성공을 의미하지 않습니다.

에이전트 현재 화면 적용은 `tools/agent_actions_browser.py`에서 실제 도구 검증 경로, 빌더 생성·수정, 새 대시보드·자동 배치, 서버 저장, 추천·오래된 화면 차단을 확인합니다. 제공자는 결정적 로컬 도구 응답이며 실제 LLM의 지시 준수율을 측정하지 않습니다. 산점도는 `test_point_sampling.py`에서 Polars/DuckDB 및 확장 경로의 전체/샘플/필터/결측/상한을 검증하며, `tools/scatter_scope_browser.py`에서 6,001점의 전체 표시와 대시보드 설정 저장을 검증합니다.


`python tools/improvement_acceptance.py --agent-only`로 에이전트 UI 적용만 독립 실행할 수 있습니다. 실제 차트 생성·수정, 기존 대시보드 제목/차트 수정, 연동 OFF에서 필터 적용, 수동 적용 중복 방지, 응답 대기 및 데이터셋 읽기 중 화면 이동 보호를 검사합니다. `backend/tests/ai/test_agent.py`와 `frontend/tests/ai/agentContext.test.mjs`는 후속 모델 호출 실패에 의한 적용 결과 유실 방지, 실제 적용 이력 전달, 자동 저장 버전 변경과 실제 내용 변경의 구분을 검증합니다. 클러스터 스냅샷 비교의 단위 테스트는 실제 클러스터 배포 검증을 대체하지 않습니다.


`python tools/improvement_acceptance.py --dataset-delete-only`는 일반 삭제 보호, 참조 연결 해제, src 하위 조인 영향·복구, 대시보드 객체 제거, 모바일 확인창을 실제 API/브라우저로 검증합니다. 에이전트 독립 검증은 “차트 구현해줘” 요청의 텍스트 답변→실행 재확인→실제 UI 적용, 모델 생성 추천의 화면별 갱신, Enter/Shift+Enter/Alt+Enter·IME·5줄 스크롤을 포함합니다. 응답 잘림 진단, 출력 토큰 설정과 `agent_prompts` worker 분기는 백엔드 AI 모듈 테스트로 검사합니다. 문서의 18/19 캡처는 이 독립 검증에서 생성하며, `refresh_documentation.py`에서도 재생성합니다.

### 자율 에이전트 보고서 회귀 검사

- `backend/tests/ai/test_agent_workflow.py`: 메타데이터/카탈로그 → 실제 기술통계 실행 → 부모 작업 반환 → 결과 조회 → 차트+분석 대시보드 명령. 미완료/다른 데이터셋/권한 없는 결과와 없는 표·플롯을 거부하고 분석 반복 한도를 검사한다.
- `frontend/tests/ai/agentWorkflow.test.mjs`: 실제 job ID 전달, 원래 목표 유지, 화면 변경 시 중단, 잘못된 ID 및 반복 제한. `agentContext.test.mjs`는 혼합 객체 배치를 검사한다.
- `/tmp/prism-clean-12/bin/python tools/improvement_acceptance.py --agent-only` 또는 의존성을 설치한 가상환경의 `python`: 실제 API·분석 엔진·브라우저로 한 번의 요청에서 차트 2개+분석 표 1개가 생성·저장됨을 검증한다. `/tmp/agent-autonomous-report.png`는 해당 실행의 UI 확인용 캡처다.

호환 API 응답은 결정적 테스트 provider로 공급한다. 이 검사는 서비스 도구 연결과 실제 UI 저장 경로의 검증이며, 내부망 GLM-5.3의 추론 품질·도구 선택 성공률을 측정한 결과는 아니다. 실제 모델 평가에서는 동일 요청으로 도구 추적, 분석 실행 ID, 결과 근거와 최종 저장 객체를 함께 확인해야 한다.


### 하위 트리 삭제와 우클릭 메뉴

`backend/tests/accounts/test_assets.py`에서 다중 입력의 상위 보존, 직접·간접 하위 삭제, 하위 객체 정리, 보관 이력의 전이 의존성, 확인 후 트리 변경 거절, 도중 실패 시 전체 롤백을 검사한다. `tools/improvement_acceptance.py --dataset-delete-only`는 실제 우클릭 삭제 진입과 경고 동의, 하위 데이터셋의 독립된 휴지통 상태 및 복구를 검사한다. `--agent-only`는 캔버스 객체 우클릭 메뉴의 키보드 이동·닫기, 미배치 이동 및 썸네일에서 재배치를 확인한다.

삭제 동의 회귀 검사: `--dataset-delete-only`는 미리보기 응답에 차단 상태를 주입하여 체크박스·레이블 클릭·Space 토글이 가능하고 삭제 버튼은 비활성화되는지 검사한다. 실제 미리보기로 다시 조회하면 기존 동의가 초기화되고, 재동의 후 정상 삭제할 수 있어야 한다.

체크박스 없는 삭제 차단 상태도 브라우저에서 검사한다. 차단 사유를 표시하고 재조회로 해소되면 체크박스 없이 삭제 버튼이 활성화되어야 한다. 백엔드는 관련 작업·무관한 작업·사용 범위를 알 수 없는 작업을 구분하는 회귀 테스트를 포함한다.

`--dataset-delete-only`는 대시보드 우클릭 삭제·취소, 화면 상단 삭제, 재접속 후 삭제 유지, 데이터셋 보존, 위젯 포함 복구와 샘플 생성 버튼 부재도 검사한다.

`python tools/improvement_acceptance.py --panels-only`는 목록 높이·숨김 상태 유지, 패널과 작업 영역의 비중첩, 추천 질문의 오버레이 표시, 플로팅/별도 창 전환 시 초안 유지, 별도 창에서 실제 차트 적용, 창 닫힘 복귀·팝업 차단·모바일 분할을 검사한다.

`python tools/improvement_acceptance.py --ux-only`는 1,200행 실제 데이터로 6개 화면, 전체 분석 분류·전처리 모드·설정 탭을 1440/780/390px에서 검사한다. 라이트/다크 캡처, 접힌 원본 표의 지연 조회, 객체 추가 메뉴, 325컬럼 가상 표의 양방향 스크롤·필터·정렬, 키보드 초점과 패널 범위를 확인한다.

### Context menus and chart interactions

`PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 python tools/improvement_acceptance.py --context-only` starts a disposable API and uses actual browser pointer/keyboard events to verify dataset navigation, server table filters/sorting, HTTP clipboard fallback, menu bounds/scroll/focus, widget duplication, categorical brushing and clicks, and bidirectional chart/table filters. Additional drag cases cover horizontal, temporal, scatter, parallel, scatter-matrix, geographic and matrix-heatmap axes, plus radar label clicks, PNG export and a simulated viewer-role UI restriction. Fixtures use synthetic data; no production resources are modified. `frontend/tests/charts/chartInteraction.test.mjs` verifies raw predicates, grouped categories, invalid ranges and non-contiguous buckets independently of the renderer.


### Preparation UX and AI inactivity

`python tools/improvement_acceptance.py --preparation-ux-only` verifies explorer automatic/manual type previews and new-dataset saves, source preservation, 14-digit timestamps, GUI constants, step duplication/collapse, node-menu disclosure and responsive widths. It also runs the existing date-conversion workflow regression. `backend/tests/data/test_preparation.py` includes one-step inference over 305 columns; `backend/tests/ai/test_stream_idle.py` exercises real local SSE streams and Celery routing/limit configuration. Production model and distributed-worker deployment are outside these fixture tests.

### Product Design 검토

[2026-11-04 UI 디자인 검토](product-design-audit.md)는 네 작업의 실제 전후 캡처, Color Picker 기반 색상 쌍 검증, 체크박스 및 모델 설정 레이아웃 수정 범위를 기록한다.

[아이콘·텍스트 디자인 검토](icon-design-review.md)는 7개 주요 작업 흐름과 공통 아이콘 버튼의 적용·검증 범위를 기록한다.

[홈·워크스페이스 검증](workspace-home.md)은 다중 공간 선택, 로컬 카탈로그 격리, 서명된 소속 검증, 대시보드 전용 조회와 두 탭의 독립성을 다룬다.

- [d854190 이후 20개 개선 구현·검증 범위](service-improvements-d854190.md)

- [6c7a47d 이후 UI/UX 검토·개선 및 당시 화면](ui-ux-review-6c7a47d.md)

- [차트·분석 추가5라운드](chart-analysis-followup.md): 개수 할당 없이 선정·구현·통과한 실제 관점별 교환과 수치/API/공유/화면 검증.
