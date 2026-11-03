# R1 · ml · 재현성과 실제 예측 품질

**확인됨 — 알고리즘 수와 사용 가능한 흐름은 다르다.** `backend/app/advanced_analysis.py::REGRESSIONS/regression`의 추가 회귀 9종은 학습 구간에서만 표준화한 seed=42 무작위 75/25 홀드아웃, R²·RMSE·MAE와 수렴 경고를 제공한다. 그러나 실행 결과만 저장한다. `backend/app/models.py::KINDS/train/infer`의 보관 대상은 선형회귀·KMeans·PCA·IsolationForest·DBSCAN 5종이며, 새 데이터 추론 가능 대상은 앞의 4종이다. DBSCAN은 명시적으로 추론을 거부한다. `frontend/src/ModelLibrary.tsx`에서 결과 데이터셋 열기와 새 입력 추론까지 연결되어 있어 단순 알고리즘 데모 수준은 넘는다.

**확인됨 — 재현성 기반은 실재한다.** `models.py::snapshot/train`은 고정 입력 스냅샷, 행 ID, 요청 설정·seed·라이브러리 버전·원본 정의 해시를 남긴다. `save_artifact/get/checked_artifact`는 허용 JSON 매개변수와 HMAC 검증을 사용하며 Python 객체 역직렬화를 피한다. `write_output`은 결측·무한값 행을 삭제하지 않고 `invalid_features`로 보존한다. 다만 `predict`의 입력 계약은 동일 이름의 수치형 열까지이며 단위·업무 의미·허용 범위는 검사하지 않는다. `preparation.py::register_output`의 버전 고정 레시피는 존재하지만 추론 시 모델과 함께 전처리를 실행하는 계약은 없다.

**확인됨 — 평가를 동일 조건에서 비교하기 어렵다.** `sql_analysis.py::regression`은 설명변수와 목표값의 hash로 약 25%를 분할하고, 추가 회귀는 행 단위 무작위 분할을 쓴다. 같은 데이터·알고리즘 비교에도 평가 행이 달라질 수 있다. 시간·집단 분할, 교차검증, 공통 기준모델·비교표는 조사 경로에서 확인하지 못했다. `sql_analysis.py::run`은 저장 모델을 별도 전체 유효 행으로 재학습한다고 명시한다. 따라서 화면 평가와 보관 모델의 출력은 서로 다른 학습 범위임을 유지해야 한다. `advanced_analysis.py::change`의 CUSUM/Pettitt는 회고적 단일 변화 후보이며 모델 입력 drift·성능 감시가 아니다.

**추론/제안:** 알고리즘 추가보다 동일 입력 버전·분할 ID·특징 계약·평가 지표를 묶은 실행 기록과 비교 가능한 회귀 파일럿을 우선한다. 실제 예측 품질 향상 폭은 미검증이다. `backend/tests/analytics/test_models.py`에는 행 보존·변조 거부·sklearn 추론 동등성 테스트가 존재한다. 이번 라운드는 코드 읽기만 수행했고 테스트와 운영 재현은 실행하지 않았다.
