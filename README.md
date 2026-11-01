# Prism · 데이터 분석 워크스페이스

React + TypeScript + Apache ECharts와 FastAPI + pandas + SciPy + scikit-learn으로 구현한 로컬 분석 서비스입니다. 파일 업로드 → 차트 구성 → 대시보드 → 통계·마이닝 분석 → 결과 내보내기를 제공합니다.

## 실행

Python 3.12와 Node.js 22 이상을 사용합니다. 프로젝트 루트에서:

```bash
make setup
```

두 터미널에서 각각 실행합니다.

```bash
make api
```

```bash
make web
```

웹: http://localhost:5173 · API 문서: http://127.0.0.1:8000/docs

Make가 없다면 다음과 같이 설치하고 실행하세요.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.lock
python -m pip install --no-deps -e ./backend
cd frontend
npm ci
```

API는 프로젝트 루트에서 `.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`, 웹은 `frontend`에서 `npm run dev`로 실행합니다. Windows는 `.venv\Scripts\Activate.ps1`로 활성화한 뒤 `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`을 사용합니다. Python 잠금 목록은 Linux 기준이므로 Windows에서는 `python -m pip install -e './backend[dev]'`로 의존성을 해결하세요.

Vite가 `/api` 요청을 FastAPI에 전달합니다. `npm run preview`는 빌드 결과 확인용이며 API 프록시는 제공하지 않습니다.

## 사용 흐름

1. 상단의 **샘플 데이터** 또는 좌측의 **데이터 불러오기**로 시작합니다.
2. **데이터 탐색**에서 미리보기, 자료형, 고유값, 결측값, 기초 통계를 확인합니다.
3. **차트 빌더**에서 유형·X/Y축·그룹·집계·필터·제목·색상을 설정합니다.
4. 저장할 대시보드를 선택하고 **대시보드에 추가**를 누릅니다.
5. **대시보드**에서 이름을 수정하고 차트를 편집·삭제하거나 위/아래 이동, 절반/전체 너비로 배치합니다. 여러 대시보드를 만들 수 있습니다.
6. **통계 분석 / 데이터 마이닝**에서 방법, 수치형 변수, 매개변수를 선택해 실행합니다.
7. 메인 화면의 **내보내기**에서 데이터·이미지·설정·결과를 다운로드합니다.

## 데이터 형식

| 형식 | 입력 | 출력 |
| --- | --- | --- |
| CSV | UTF-8 또는 UTF-8 BOM, 첫 행 헤더 | UTF-8 BOM CSV |
| JSON | 중첩 없는 레코드 객체 배열 | 레코드 객체 배열 |
| Parquet | 중첩 없는 일반 표 | Parquet |
| Excel | `.xlsx` / `.xls` 첫 번째 시트 | `.xlsx` |

파일은 최대 **20 MiB, 50,000행, 100열**입니다. Parquet는 압축 해제 크기가 128 MiB 이하인 파일만 허용합니다. 행·열 제한 초과 시 자동으로 일부만 가져오지 않고 오류를 표시합니다. JSON 객체/배열이 중첩된 셀은 지원하지 않습니다. 문자열을 담는 object 열은 저장 호환성을 위해 문자열 자료형으로 정규화합니다.

파일과 프로필은 서버의 `backend/.local/workspace.sqlite3`에 저장됩니다. `DATA_VIZ_DATA_DIR` 환경변수로 저장 디렉터리를 지정할 수 있습니다. 데이터 디렉터리는 Git에서 제외됩니다. 대시보드 이름·차트 설정·배치는 현재 브라우저의 localStorage에 자동 저장되며, 데이터셋은 ID로 참조합니다. 같은 데이터 서버와 같은 브라우저를 사용하면 새로고침 후 복원됩니다. 브라우저 저장소 삭제나 다른 브라우저 간 동기화는 지원하지 않습니다.

## 차트 16종

막대, 선, 영역, 가로 막대, 누적 막대, 산점도(scatter), 버블, 히스토그램, 상자그림(box), 원형, 도넛, 상관 히트맵, 레이더, 퍼널, 트리맵, 폭포 차트를 지원합니다.

- X/Y축과 그룹, 버블 크기, 히스토그램 구간 수, 차트 색상을 선택할 수 있습니다.
- 집계는 합계·평균·유효 수치 개수·중앙값·최소·최대를 지원합니다.
- 필터는 문자열 포함·일치·숫자 초과·숫자 미만을 지원합니다.
- 필터와 집계는 **전체 데이터**를 사용합니다. 표 미리보기는 처음 100행입니다.
- 일반 차트는 분류 이름순 최대 200개 조합, 산점도·버블은 최대 5,000개 재현 가능한 표본, 상자그림은 최대 60그룹과 그룹별 이상치 최대 50개를 표시합니다. 제한이 적용되면 화면에 안내합니다.
- 레이더는 앞의 최대 20개 분류, 상관 히트맵은 앞의 최대 20개 수치형 열을 사용합니다.
- 상자그림은 1.5×IQR Tukey 수염입니다. 파이·도넛·퍼널·트리맵·레이더는 음수 집계 결과를 거부합니다.

## 통계·마이닝

| 방법 | 동작 |
| --- | --- |
| 기술 통계 | count, mean, 표본 std, 사분위수, 최솟값·최댓값, 결측값, 왜도 |
| 상관 분석 | Pearson / Spearman, 열 쌍별 유효값, 최소 3개 관측 |
| Welch t 검정 | 정확히 2개 독립 집단, 첫 번째 선택 변수 |
| 일원 ANOVA | 2~20개 집단, 첫 번째 선택 변수 |
| 선형 회귀 | 다중 설명 변수, 회귀 계수, R²·RMSE, 실제값/예측값 산점도 |
| K-Means | 표준화, 군집 수 설정, inertia·silhouette, 행별 군집 |
| DBSCAN | 표준화, eps·min_samples, 군집·노이즈, 최대 10,000행 |
| PCA | 표준화, 2개 주성분, 설명 분산 비율·변수 가중치 |
| Isolation Forest | 표준화, 이상치 비율 설정, 행별 정상/이상치 판정 |

모델은 선택 변수에 결측값·무한대가 있는 행을 제외하고 사용/제외 행 수를 표시합니다. 회귀는 20행 이상일 때 재현 가능한 25% 홀드아웃으로 평가하며, 그 미만은 학습 데이터 평가임을 명시합니다. 마이닝은 `StandardScaler`를 적용합니다. 검정의 표본 추출·독립성·분포 가정과 모델 해석은 사용자가 검토해야 하며 인과관계를 보장하지 않습니다.

결과 표는 최대 1,000행, 결과 산점도는 최대 5,000행입니다. 모델 계산은 유효한 전체 행을 사용합니다. 분석 JSON에는 방법, 실행 매개변수, 사용 행 수, 표, 지표, 해석 주의사항을 포함합니다. 한 번에 최대 30개 변수를 선택할 수 있습니다.

## 내보내기

- 데이터: 전체 행의 CSV, JSON, Parquet, Excel.
- 현재 차트: PNG(2배 해상도), SVG, 설정 JSON.
- 대시보드: PNG(현재 배치), 인쇄/PDF, 설정 JSON.
- 분석: 전체 결과 JSON, 선택한 결과 테이블 CSV.

대시보드 JSON은 데이터 ID와 차트 설정만 포함합니다. 데이터 파일을 함께 보관하려면 별도로 내보내세요. 설정 JSON 재가져오기는 아직 제공하지 않습니다. CSV/Excel 출력에서는 업로드된 문자열이 스프레드시트 수식으로 실행되지 않도록 처리합니다.

## API

| 경로 | 기능 |
| --- | --- |
| `GET /api/health` | 상태 확인 |
| `GET /api/datasets` | 데이터 목록 |
| `POST /api/datasets` | multipart `file` 업로드 |
| `GET /api/datasets/{id}` | 데이터 프로필·미리보기 |
| `POST /api/datasets/{id}/chart` | 전체 데이터 기반 차트 계산 |
| `POST /api/datasets/{id}/analysis` | 통계·마이닝 실행 |
| `GET /api/datasets/{id}/export?format=csv` | csv / json / parquet / xlsx 다운로드 |
| `POST /api/demo` | 240행의 재현 가능한 비즈니스 샘플 생성 |
| `POST /api/analyze` | 초기 예제 호환 프로필 API, 파일 최대 5 MiB |

요청 스키마와 매개변수는 API 문서에서 확인할 수 있습니다.

## 검증·구조

```bash
make check
.venv/bin/python -m pip check
```

GitHub Actions는 main 푸시와 Pull Request에서 Python 3.12 API 테스트와 Node.js 22 TypeScript 검사·빌드를 실행합니다. 현재 GitHub 연결 권한 문제로 원격 푸시·CI 실행은 보류되어 있습니다.

```text
backend/app/ingestion.py  파일 읽기·검증·프로필
backend/app/storage.py    SQLite 데이터셋 저장
backend/app/charts.py     필터·집계·16종 차트 데이터 계산
backend/app/analysis.py   통계·마이닝 알고리즘
backend/app/main.py       HTTP API·데이터 내보내기
backend/tests/            기존 API·파일 형식·차트·모델·export 검증
frontend/src/Builder.tsx  차트 구성 패널
frontend/src/Dashboard.tsx  대시보드 배치·편집
frontend/src/Analysis.tsx 분석 설정·결과
frontend/src/ChartView.tsx ECharts 렌더링·PNG/SVG 출력
frontend/src/main.tsx     메뉴·데이터 선택·저장·내보내기
```

개인 로컬 개발용입니다. 공개 배포·다중 사용자 인증·접근 권한·서버 간 동기화는 아직 포함하지 않습니다. 서비스 운영 시 인증, 프록시 업로드 제한, 작업 큐, 데이터 보존·삭제 정책과 모니터링 구성이 필요합니다.
