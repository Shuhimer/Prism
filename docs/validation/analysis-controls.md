# 분석 입력 선택·모델 설정 검증

2026-11-06, `06993e3` 이후 변경분을 포함한 로컬 Python 3.12·Node·Chromium 환경에서 검증했습니다. [처리 범위 가이드](../product/analysis-scope.md)와 [모델 설정 가이드](../product/model-parameters.md)에 실제 화면·사용 절차를 제공합니다. 촬영 JSON에는 기준 커밋, 실제 소스 해시, 이미지 해시와 합성 데이터의 실행 결과를 기록합니다.

## 실행한 검사

| 검사 | 결과·범위 |
| --- | --- |
| analytics·ai·dashboard·cluster·contracts | 1,311 passed, 69 skipped. 배포용 PostgreSQL 등 선택 통합환경이 필요한 검사는 해당 환경 없이 건너뛰었습니다. |
| 최종 변경 후 analytics 핵심 회귀 검사 | 119 passed. 입력 선택·하이퍼파라미터·보관 모델·시뮬레이션을 다시 검증했습니다. 위 결과와 중복이므로 합산하지 않습니다. |
| 프런트 단위 검사 | 37개 테스트 파일 통과. 숫자 편집의 미완성 값·NaN/Infinity·nullable 자동값 구별 포함. |
| 타입 검사·프로덕션 빌드 | 통과. 기존 큰 번들에 대한 Vite 경고는 남아 있습니다. |
| 언어·계약·의존성 | 12개 언어 카탈로그, 플레이스홀더, Agent 생성 계약, 의존성 lock 일치 확인. |
| 자동 범위 UI | 100,200행 합성 데이터. 엄격 모드 차단 → 자동 ECDF 5,000개, 정규성 컬럼별 10,000/10,000/50개, Kruskal 층화 50,000개(희소 그룹 5개 보존), 복합 순서 CUSUM 최근 50,000개. 브라우저 오류 없음. |
| 모델 설정 UI | 400행 합성 데이터. 키보드로 `150`, `0.17`, 음수 입력; 미완성 입력 시 실행 차단. 부스팅 반복·학습률·리프·L2, SVR 커널/Gamma/차수/상수, PCA 3성분을 실제 실행과 대조. 브라우저 오류 없음. |

## 계약상 확인한 내용

- 42개 중 별도 창 정책을 쓰는 ruptures를 제외한 41개 방법의 자동 선택 정책을 검사합니다. 행 제한을 임의로 없애지 않고 알고리즘별 입력 예산을 적용합니다. SQL·DataFrame 경로와 실행 전 검사에서 같은 정책을 사용합니다.
- 결측을 먼저 제외하고 관측 단위로 추출합니다. Spearman은 쌍별 결측 관측을 유지하며, 생존 모델은 기간·사건·설명변수의 관측 단위를 함께 보존합니다. 선언된 시간/집단 의존성을 무시하는 무작위 추출은 거부합니다.
- 정규성 등의 독립 컬럼 분석은 각 컬럼의 입력 범위를 따로 표시합니다. 서로 다른 컬럼에서 사용한 행 수를 합쳐 모집단 행 수처럼 표시하지 않습니다.
- Random Forest·Boosting·KMeans·DBSCAN·LOF·Isolation Forest 옵션을 실제 SDK 추정기와 대조합니다. Isolation Forest의 피처 비율·bootstrap과 안전한 저장 예측의 점수 일치를 검사합니다.
- SVR의 네 커널을 안전한 데이터 기반 시뮬레이션과 대조합니다. 기존 RBF 상태도 읽으며 임의 pickle을 실행하지 않습니다.
- PCA 3성분의 적합·보관·재조회·전체 행 `analysis_PC3` 출력을 검사합니다. 대형 PCA/KMeans는 100,001행과 사용자 배치 설정·학습 횟수를 사용하고 마지막 배치를 버리지 않습니다.
- 교차검증 선택 후 실제 최종 파라미터를 기록합니다. 공유 보드에는 스칼라 표시 값과 입력 선택 명세만 전달합니다.

## 재현

저장소 루트에서 개발 의존성과 프런트 의존성을 설치한 뒤 실행합니다. 브라우저 도구는 자체 임시 API·데이터를 생성하고 종료 시 정리하며 운영 서버에 연결하지 않습니다.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/analytics backend/tests/ai backend/tests/dashboard backend/tests/cluster backend/tests/contracts -q
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/analytics/test_adaptive_scope.py backend/tests/analytics/test_parameter_controls.py backend/tests/analytics/test_models.py -q
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python tools/adaptive_scope_browser.py --output /tmp/prism-adaptive-ui
.venv/bin/python tools/model_parameters_browser.py --output /tmp/prism-model-parameters-ui
PYTHONPATH=backend .venv/bin/python tools/generate_agent_contract.py --check
node scripts/extract-i18n.mjs --check
node scripts/check-locales.mjs
.venv/bin/python tools/check_dependency_locks.py
.venv/bin/python tools/check_docs.py
```

로컬 Chromium/Playwright와 루프백 포트가 필요합니다. 결과 JSON·API 로그·이미지는 지정한 출력 디렉터리에 생성합니다. [범위 촬영 근거](../images/analysis-controls/scope-capture.json)·[설정 촬영 근거](../images/analysis-controls/parameters-capture.json)와 대조할 수 있습니다.

이 검사는 운영 Kubernetes 부하·실제 외부 AI 모델의 도구 선택 품질·1억 행 전체 모델 학습 성능의 증거가 아닙니다. 표본 분석의 과학적 타당성, 데이터 대표성, 모델 수렴·실제 예측 성능은 별도로 확인해야 합니다.
