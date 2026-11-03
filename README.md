# Prism · 데이터 분석 워크스페이스

**문서:** [현행 문서와 과거 검토 기록](docs/README.md) · [소스 구조·모듈별 테스트](docs/development.md)

**설치 시작:** [최소 설치부터 Kubernetes·데이터 연결·선택 기능·운영 복구까지](docs/install/README.md). 로컬 실행과 다중 사용자 운영에 필요한 구성요소를 구분하고 설정 예제를 제공합니다.

등록한 데이터는 **데이터 모델링 → 전처리**에서 여러 소스를 연결하고 Join·Concat·GUI 변환·격리 Python 노드를 DAG로 구성해 여러 결과 데이터셋으로 저장할 수 있습니다. [사용 방법과 Python 실행 환경 설정](docs/data-preparation.md)을 참고하세요.

React·TypeScript·ECharts 프런트엔드와 FastAPI 백엔드로 구성한 데이터 분석 서비스입니다. 로컬 개발 모드와 다중 사용자 cluster 모드를 제공합니다. **Parquet의 기본 조회·필터·집계는 Polars LazyFrame의 streaming 엔진**을 사용합니다. 디스크 spill이 필요한 관계 검증·고카디널리티 처리와 일부 통계/학습 배치는 DuckDB가 보조합니다.

멀티 데이터셋 Join → 필터 기반 가상 Pivot → 16종 차트 → 연동 대시보드 → 통계·마이닝 → 스트리밍 내보내기를 제공합니다. 원본 전체를 브라우저나 pandas DataFrame으로 보내지 않습니다.

SQL 준실시간 조회와 기업 BI 완성도에 대한 5개 관점·5라운드 검토, 합의한 아키텍처와 개선 순서는 [BI 제품 검토](docs/bi-product-review.md)에 정리했습니다. 첫 구현으로 [관리형 SQL 스냅샷 갱신](docs/managed-sql-refresh.md)을 추가했습니다. 같은 데이터셋 ID를 유지하는 수동·예약 전체 갱신을 선택할 수 있으며, 스키마 검증 실패 시 이전 버전을 유지합니다. Direct Query·증분 갱신·CDC는 후속 과제입니다.

## AI 분석 에이전트

상단 **AI 에이전트**에서 자연어로 차트·대시보드 생성/수정, 연동 필터 적용, 통계·마이닝 분석을 요청할 수 있습니다. 차트의 질문 버튼은 해당 차트의 설정과 필터를 대화 맥락으로 사용합니다. 변경 제안은 적용 버튼으로 반영하며, 분석은 실제 서버 작업으로 실행되어 결과를 대시보드에 보낼 수 있습니다. **AI 인사이트** 캔버스 객체에서는 현재 필터를 바탕으로 설명 생성을 요청하고 결과를 저장할 수 있습니다.

모든 내부 기능은 OpenAI 호환 function tools를 지원하는 **텍스트 모델만으로 동작**합니다. 모델 관리에서 개인/공용 모델, timeout(기본 60초), 용도 태그·우선순위를 설정하고 자동 또는 직접 선택합니다. 멀티모달 모델도 텍스트 질의에 사용할 수 있으며, 이미지 첨부 시에는 지원 검사에 통과한 모델만 사용합니다. 화면 맥락은 텍스트로 전달합니다.

모델 키는 서버에서 암호화해 저장합니다. 등록부 사용 전 서버의 `PRISM_AI_ENCRYPTION_KEY`와 cluster 관리자 subject 설정 및 DB migration이 필요합니다. 외부 공유 대시보드는 저장된 AI 인사이트만 조회하며 개인 모델 자격증명을 사용하지 않습니다. 자세한 설정은 [AI 운영 안내](docs/ai-agent-operations.md), 도구·권한 구조와 의사코드는 [AI 아키텍처](docs/ai-agent-architecture.md)를 참고하세요.

## Kubernetes·다중 사용자

**Celery + RabbitMQ / PostgreSQL / S3** 기반으로 API·대화형 worker·배치 worker·outbox dispatcher를 분리했습니다. JWT workspace 격리, 서버 대시보드 저장과 revision 충돌 검사, lease·fencing 기반 장애 복구를 제공합니다. API HPA와 선택적 worker KEDA 설정을 담은 Helm chart는 `deploy/helm/prism`에 있습니다. [구성·배포·테스트 안내](docs/cluster.md)를 참고하세요.

## 로컬 개발 시작

Python 3.12와 Node.js 22 이상을 사용합니다. 프로젝트 루트에서 설치하고, 두 터미널에서 API와 웹을 각각 실행합니다.

```bash
make setup
make api
```

```bash
make web
```

웹: http://localhost:5173 · API 문서: http://127.0.0.1:8000/docs

Make가 없다면:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.lock
python -m pip install --no-deps -e ./backend
cd frontend
npm ci
npm run dev
```

별도 터미널의 프로젝트 루트에서 `.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000`으로 API를 시작합니다. Windows는 `.venv\Scripts\Activate.ps1`로 활성화 후 `python -m uvicorn ...`을 사용하세요. Python 잠금 목록은 Linux 기준이므로 Windows에서는 `python -m pip install -e './backend[dev]'`로 의존성을 해결할 수 있습니다.

Vite가 `/api`를 FastAPI로 전달합니다. `npm run preview`에는 API 프록시가 없습니다.

## 데이터 입력과 저장

| 형식 | 입력 방식 | 내보내기 |
| --- | --- | --- |
| CSV | UTF-8, 헤더 포함, 스트리밍 Parquet 변환 | UTF-8 BOM CSV |
| JSON | 중첩 없는 객체 배열, 백엔드 스트리밍 변환 | 객체 배열, 10,000행 배치 |
| JSONL/NDJSON | 한 줄당 객체, Polars scan | JSON / 기타 형식 |
| Parquet | 업로드 또는 서버 파일/분할 디렉터리 | Parquet streaming sink |
| Excel | `.xlsx` / `.xls` 첫 시트, bounded 2-pass 자료형 탐색 | `.xlsx`, write-only 행 스트림 |

기존 50,000행 제한은 일반 데이터 경로에서 제거했습니다. 브라우저 업로드 기본 한도는 **5 GiB**이며, 더 큰 파일은 서버 가져오기를 사용하세요. 업로드의 고정 256열 제한은 없으며, 포맷 자체의 열 한도와 서버 자원 제한은 적용됩니다. Excel 자체의 시트 한도(헤더 포함 1,048,576행)는 그대로 적용됩니다. 중첩 list/struct/map 열은 지원하지 않습니다. CSV/JSONL은 최대 초기 20,480행(넓은 표는 약 200,000셀 예산에 맞춰 축소)으로 자료형을 추론하므로 이후 값의 형식이 달라지면 오류를 반환합니다.

업로드는 1 MiB씩 디스크에 기록하고 백그라운드 작업으로 처리합니다. 브라우저에는 스키마, 프로필, 처음 100행만 전달합니다. `POST /query`도 요청당 최대 1,000행입니다. pandas는 작은 데모 생성과 명시적으로 제한된 모델 학습 경로에서만 사용합니다.

local 모드의 SQLite는 데이터 원본 BLOB 저장소가 아니라 **메타데이터·정의·작업 상태 저장소**입니다. 업로드 데이터는 `backend/.local/files/`의 Parquet로 보관합니다. 기존 BLOB 카탈로그는 원래 데이터셋 ID를 유지하며 파일 저장으로 자동 마이그레이션합니다.

### 서버의 대용량 Parquet 가져오기

```bash
mkdir -p data/inbox
# 대용량 파일 또는 partitioned/region=A/*.parquet 등을 data/inbox 아래에 배치
```

**데이터 모델링 → 서버 가져오기**에서 `facts.parquet` 또는 `partitioned` 같은 상대 경로를 지정합니다. `DATA_VIZ_IMPORT_ROOT`로 허용된 가져오기 디렉터리를 바꿀 수 있습니다.

서버 Parquet는 복사·재인코딩 없이 **파일 스냅샷 참조**로 등록합니다. 분할 디렉터리는 Hive 파티션 열을 읽습니다. 등록 후 원본 파일의 크기·mtime이 달라지거나 파일이 사라지면 `409`로 알려주며, 변경된 데이터를 과거 모델에 조용히 반영하지 않습니다. 이 경우 다시 가져와 새 데이터셋을 사용하세요. 디렉터리 밖 경로와 symlink 탈출은 차단합니다. CSV/JSON/Excel은 정규화된 Parquet로 복사합니다.

## 데이터 모델링: Join과 가상 Pivot

### 멀티 데이터셋 Join

**데이터 모델링 → Join**에서 두 데이터셋, 1~8개 연결 키, join 종류와 키 관계를 선택합니다.

- `LEFT`, `INNER`, `RIGHT`, `FULL` 지원. 기존 join 결과를 다시 연결해 여러 데이터셋을 조합할 수 있습니다.
- 기본은 `many_to_one`: 오른쪽 키가 중복되면 행 증가를 막기 위해 거부합니다.
- `one_to_one`은 양쪽, `one_to_many`는 왼쪽 키의 유일성을 검사합니다.
- 다대다 확장은 `many_to_many`를 사용자가 명시해야 합니다. 결과 크기는 입력 행 수보다 훨씬 커질 수 있습니다.
- NULL 키끼리는 연결하지 않습니다. 이름이 겹치는 오른쪽 열에는 충돌이 없어질 때까지 `right__`를 붙입니다.
- 클라이언트 raw SQL을 받지 않습니다. 열 이름과 조건 값은 검증·인용합니다.

Join은 결과 행 전체를 저장하지 않는 선언형 데이터셋입니다. 스키마·행 수·프로필을 계산해 캐시하고, 차트 요청 시 projection/predicate pushdown이 가능한 lazy plan을 실행합니다. 최초 프로필 생성에도 실제 계산 시간이 필요합니다.

### Long / unpivot 데이터의 가상 Pivot

예를 들어 `day, metric, value, region` 형태의 데이터를 입력한 뒤:

1. **행 기준**: `day`
2. **피벗 열**: `metric`
3. **집계 값**: `value`, 집계 `sum`
4. **선택 값**: 한 줄에 `sales`, `cost` (비우면 최대 50개 자동 탐색)
5. **집계 전 필터**: `region IN ['R1']`, 수치 범위 등

결과는 `day, sales, cost` 스키마의 가상 데이터셋입니다. 필터를 먼저 적용한 뒤 집계하며, 같은 day/metric의 중복 값도 집계합니다. 값이 없는 조합은 sum/mean 등에서 NULL, count에서 0입니다. 행 차원 최대 8개, 피벗 값 최대 50개를 지원합니다.

합계·평균·count·중앙값·최소·최대와 여러 IN/수치 범위 필터를 지원합니다. 한 IN 안의 값은 OR, 서로 다른 조건은 AND입니다. 생성 결과를 차트 빌더에서 열고 일반 데이터셋처럼 대시보드에 저장·연동할 수 있습니다.

## 차트와 대시보드

막대, 선, 영역, 가로 막대, 누적 막대, scatter, bubble, histogram, box, 원형, donut, 상관 heatmap, radar, funnel, treemap, waterfall의 16종입니다. 축·그룹·크기·집계·제목·색상·필터를 설정할 수 있습니다.

데이터 필터와 집계는 백엔드에서 전체 데이터에 적용합니다. 시각화 결과는 일반 차트 200개 조합, radar 20개, scatter/bubble 최대 5,000개 결정적 표본, box 최대 60그룹·그룹별 이상치 50개로 제한합니다. 100,000행 초과 box는 전체 행을 사용한 t-digest **근사 분위수**임을 표시합니다. 원형 계열에는 음수 집계를 허용하지 않습니다.

대시보드는 여러 개 생성할 수 있고 차트 순서·너비·이름·설정을 편집할 수 있습니다. local 모드는 대시보드 정의와 변경 이력을 백엔드 SQLite에, cluster 모드는 PostgreSQL에 저장합니다. 기존 브라우저 localStorage 대시보드는 비어 있는 로컬 서버 저장소로 한 번 가져옵니다. 데이터와 관계 정의는 백엔드에 저장합니다.

**차트 연동 ON**에서 항목 클릭은 같은 데이터셋 ID의 다른 차트를 다시 필터링합니다. Scatter/bubble의 범위 선택은 X/Y 범위에 해당하는 전체 원본 행을 사용하며, 화면에 그린 표본으로 계산하지 않습니다. Histogram은 실제 구간 경계를 사용합니다. 같은 항목 재클릭, 조건 칩 ×, 전체 초기화, 연동 OFF로 해제할 수 있습니다.

선택을 시작한 차트는 자기 선택 조건을 제외한 다른 조건을 적용해 맥락을 유지합니다. 서로 다른 원본 데이터셋을 자동으로 연결하지는 않으며, 함께 연동할 차트는 **동일한 join/pivot 결과 데이터셋**을 사용하세요. 연동 상태는 일시적이며 저장된 정의와 원본은 바꾸지 않습니다. Heatmap은 연동 필터를 수신해 계수를 재계산하며 셀 클릭으로 행 필터를 만들지는 않습니다. Radar는 항목 선택 드롭다운을 사용합니다.

## 통계·마이닝과 대용량 처리 범위

| 방법 | 대용량 실행 방식 |
| --- | --- |
| 기술 통계 | 서버 충분통계 집계. 100,000행 초과 사분위수는 t-digest 근사라고 표시 |
| Pearson | 전체 유효 열 쌍을 서버 집계, 쌍별 최소 3개 관측 |
| Welch t 검정 / ANOVA | 집단별 count·mean·std 충분통계로 계산. 2~20집단 |
| 선형 회귀 | 전체 유효 행의 평균·공분산으로 OLS, hash 기반 홀드아웃 평가 |
| K-Means | 100,000행 이하는 기존 KMeans. 그 이상은 8,192행 배치 MiniBatchKMeans |
| PCA | 100,000행 이하는 기존 PCA. 그 이상은 8,192행 배치 IncrementalPCA |
| DBSCAN / Isolation Forest / Spearman | 전체 학습은 100,000행 이하. 그 이상은 **명시적 표본 모드** 필요 |

DBSCAN은 모델 특성상 전체/표본 입력 모두 최대 10,000개 유효 행입니다. 표본 모드는 전체 결과인 것처럼 표시하지 않으며 원본 행 수·표본 행 수·표본 내 결측 제외 수를 별도로 반환합니다. MiniBatchKMeans와 IncrementalPCA도 원래의 전체 Lloyd/SVD 알고리즘과 동일하다고 주장하지 않습니다.

통계 및 모델 batch reader는 DuckDB/Arrow를 보조로 사용하고 수치 학습은 SciPy/scikit-learn에서 수행합니다. Python으로 변환하는 행은 작은 모델에서 최대 100,000행, 대용량 모델에서는 배치당 8,192행입니다. 마지막 1행짜리 배치도 버리지 않는 회귀 테스트를 포함합니다. 결과 표 최대 1,000행, 결과 그림 최대 5,000행이며 사용/제외 행 수·매개변수·실행 방법을 기록합니다.

## 내보내기와 백그라운드 작업

- 데이터: 전체 행의 CSV/JSON/Parquet/Excel. 파일 sink 또는 10,000행 배치로 디스크에 쓰고 FileResponse로 전송합니다.
- 차트: PNG/SVG/설정 JSON.
- 대시보드: 현재 연동 상태의 PNG/PDF, 설정 JSON. 설정 JSON에는 원본 데이터가 포함되지 않습니다.
- 분석: 전체 결과 JSON, 선택 테이블 CSV.

Excel 한도를 넘는 데이터는 오류를 표시하고 CSV/Parquet 사용을 안내합니다. CSV/Excel의 업로드 문자열이 수식으로 실행되지 않도록 처리합니다. `backend/.local/exports/`의 전송용 파일은 정상 전송 완료 후 삭제합니다.

업로드·서버 가져오기·Join·Pivot·분석에는 작업 API를 사용합니다. 상태는 queued/running/succeeded/failed이며 화면을 이동해도 백엔드 작업은 계속됩니다. **최근 서버 작업**에서 결과 데이터셋을 다시 열 수 있습니다. 로컬 큐는 동시 2개, 대기 포함 최대 8개이며 단일 API 프로세스를 기준으로 합니다. 작업 상태는 SQLite에 보관하지만 프로세스 재시작 후 계산을 재개하지는 않고 중단 상태로 표시합니다. 이 단일 프로세스 큐는 local 모드에만 사용합니다. cluster 모드에서는 차트·query·export까지 Celery 작업으로 처리하고 PostgreSQL에 상태를 보관합니다.

## 엔진과 자원 설정

| 환경변수 | 기본값 | 의미 |
| --- | --- | --- |
| `DATA_VIZ_DATA_DIR` | `backend/.local` | 카탈로그·업로드 Parquet·작업 상태 |
| `DATA_VIZ_IMPORT_ROOT` | `data/inbox` | 서버 파일 가져오기 허용 디렉터리 |
| `DATA_VIZ_EXECUTION_ENGINE` | `polars` | 기본 조회/차트 엔진. `duckdb`로 비교 가능 |
| `DATA_VIZ_QUERY_THREADS` | `2` | DuckDB/기본 Polars 스레드 수 |
| `POLARS_MAX_THREADS` | 위 값 | Polars import 전 설정 필요 |
| `DATA_VIZ_QUERY_MEMORY` | `256MB` | **DuckDB에 적용되는** 메모리 한도 |
| `DATA_VIZ_QUERY_TIMEOUT` | `120` | DuckDB native query timeout |
| `DATA_VIZ_MAX_UPLOAD_BYTES` | `5368709120` | 업로드 크기 한도 |

모든 엔진의 수집/쿼리는 공유 gate로 동시 2개를 제한합니다. DuckDB는 쿼리별 임시 디렉터리와 최대 8GiB spill 공간을 사용합니다. Polars는 native streaming으로 실행하며 DuckDB와 같은 hard memory limit/즉시 취소 API를 제공하는 것으로 취급하지 않습니다. Polars의 background collect는 streaming을 우회하므로 사용하지 않습니다. 백그라운드 작업은 애플리케이션 큐에서 실행합니다.

큰 join build side, 큰 pivot group state, 200,000개 초과 추정 그룹, 대용량 box/중앙값은 spill 가능한 DuckDB 경로를 보조로 선택하고 응답에 실제 `engine`과 `fallback_reason`을 기록합니다. 자원이 모자라면 무한히 메모리를 늘리는 대신 오류를 반환합니다. 데이터 분포·열 수·다대다 확장·동시 사용자 수에 무관하게 모든 1억 행 쿼리가 성공하거나 같은 지연 시간을 낸다는 보장은 아닙니다.

## 테스트와 실제 1억+ 행 검증

```bash
make check
DATA_VIZ_EXECUTION_ENGINE=duckdb .venv/bin/python -m pytest backend/tests -q
.venv/bin/python -m pip check
```

테스트에는 두 엔진의 join/pivot 결과, 복합 키·NULL·중복 키·join 종류, 필터→집계 순서, SQL 형태 문자열, partitioned Parquet, 외부 파일 변경 감지, 기존 BLOB 마이그레이션, 미리보기 제한, 배치 학습 마지막 행, 명시적 샘플링, 파일 입출력과 차트 연동을 포함합니다.

실제 Parquet **100,000,001행**을 생성해 count·필터·join·가상 pivot·차트 합계를 독립적인 계산식과 비교하고 프로세스 RSS peak를 2GiB 미만으로 검증하는 스크립트입니다. 전체 1억 행 pandas DataFrame이나 range 쿼리만으로 대체한 테스트가 아닙니다.

```bash
.venv/bin/python backend/benchmarks/large_scale.py --engine polars --rows 100000001 --report /tmp/prism-polars.json
.venv/bin/python backend/benchmarks/large_scale.py --engine duckdb --rows 100000001 --report /tmp/prism-duckdb.json
```

기본적으로 생성한 대용량 테스트 파일을 삭제하며 JSON 보고서는 남깁니다. `--keep-data`와 `--directory`로 보관할 수 있습니다. 실측과 측정 범위는 [대용량 검증 기록](docs/scale-validation.md)을 참고하세요. CI는 두 엔진으로 기능 테스트를 수행하며, `Parquet scale benchmark` workflow는 필요할 때 수동 실행합니다. 원격 CI는 `.github/workflows/ci.yml`에서 두 엔진·프런트엔드·실제 cluster 경로를 검사합니다. 최신 실행 결과는 GitHub Actions에서 해당 커밋 기준으로 확인하세요.

## 주요 API

- `POST /api/datasets?background=true`: multipart 파일 업로드 → job.
- `POST /api/imports`: 관리된 서버 상대 경로 → job.
- `POST /api/datasets/join?background=true`: 연결 키·종류·관계 지정.
- `POST /api/datasets/{id}/pivot?background=true`: 행 차원·열·값·집계·필터.
- `POST /api/datasets/{id}/query`: projection·filters·limit(최대 1,000)·offset(최대 1,000,000).
- `GET /api/datasets/{id}/definition`: 파일 경로를 제외한 모델 정의.
- `GET /api/jobs`, `GET /api/jobs/{id}`: 최근 작업 및 결과.
- 기존 health/dataset/chart/analysis/export API도 제공합니다. `POST /api/analyze`만 초기 예제 호환을 위해 5MiB·50,000행 제한을 유지합니다.

local 모드는 개인 개발용이며 인증 없이 동작합니다. 다중 사용자 배포에는 cluster 모드와 OIDC 인증 프록시를 사용하세요. 실제 운영 Kubernetes에는 아직 배포하지 않았습니다.


## 서비스 검토 후 개선 (2026-11-02)

통계·ML 결과 화면의 **저장된 분석 실행**에서 완료 결과를 다시 열고, 지표/요약·그림·선택 테이블을 현재 대시보드에 추가할 수 있습니다. 위젯은 실행 ID를 참조하는 스냅샷이며 차트 연동 필터로 재학습하지 않습니다. 실행 결과에는 데이터셋 ID, 정의 fingerprint, seed, DuckDB/NumPy/scikit-learn 버전을 기록합니다. cluster에서는 PostgreSQL, local에서는 기존 SQLite job 결과를 사용하므로 화면 이동·새로고침 뒤에도 복원할 수 있습니다. 모델 저장을 선택하면 전체 행 결과 데이터셋과 검증된 JSON 모델 artifact를 저장합니다. 데이터 모델링의 학습 모델 목록에서 새 데이터 추론을 실행하고 결과를 차트·대시보드로 연결할 수 있습니다. 회귀/KMeans/PCA/IsolationForest를 지원하며 DBSCAN은 exact 10,000행 이하 결과 저장만 지원합니다. 결측 입력 행은 상태와 함께 보존합니다. row ID는 해당 immutable snapshot 내에서 안정적입니다.

새 cluster 대시보드는 소유자 전용으로 생성됩니다. **공유 설정**에서 같은 워크스페이스의 계정 ID(JWT subject)를 viewer/editor로 초대하거나 회수할 수 있습니다. `?board=<id>` 주소는 로그인과 보드 권한이 필요합니다. 기존 보드는 workspace 공동 편집을 유지하며 소유자가 초대 전용으로 전환할 수 있습니다. 데이터셋·분석 실행의 접근 범위는 기존 workspace 공유 정책입니다. 보드 viewer는 조회할 수 있고 편집은 UI와 서버 PUT 모두에서 차단됩니다.

대시보드는 이동·확대가 자유로운 캔버스로 구성됩니다. 차트의 편집 버튼을 누르면 화면 위 팝업에서 유형·축·집계·필터·색상을 바로 수정합니다. 객체 헤더를 드래그해 위치를 바꾸고 오른쪽 아래 모서리로 크기를 조절할 수 있습니다. 이동·크기 조절은 가까운 객체의 가장자리와 간격에 맞춰 붙으며, 레이어 앞/뒤 순서도 지정할 수 있습니다. 텍스트·Markdown·이미지·배경 이미지 객체를 추가하고 공유할 수 있습니다. 이미지는 HTTPS 주소 또는 512 KiB 이하 PNG·JPEG·WebP·GIF 파일을 사용합니다. 외부 이미지의 PNG 내보내기에는 원본 서버의 CORS 허용이 필요합니다. 전체 캔버스 PNG 내보내기는 최대 8192×8192 픽셀 범위입니다. [캔버스 화면 예시](docs/images/dashboard-canvas.png).

차트 빌더의 **대시보드로 보내기**, 통계·마이닝 결과의 **대시보드로 보내기**, 대시보드의 테이블·텍스트·이미지 추가는 객체를 먼저 미배치 목록에 보관합니다. 객체 목록은 썸네일·배치 상태를 보여주고 상태·유형·이름 필터와 최근 추가/이름/유형 정렬을 제공합니다. **배치**를 누르거나 썸네일을 캔버스로 끌어 위치를 정할 수 있으며, 이미 배치한 객체도 다시 끌어 재배치하거나 미배치로 돌릴 수 있습니다. 공유 대시보드에는 배치된 위젯만 보입니다.

테이블 위젯은 데이터셋에서 표시할 열을 최대 12개 고릅니다. 화면에 보이는 행·열만 서버에서 조회하고 셀을 클릭하면 같은 데이터셋의 다른 차트·테이블에 값 필터가 적용됩니다. Ctrl/⌘ 클릭은 같은 열의 여러 값을 선택합니다. 공유 대상은 소유자가 표에 선택한 열의 **모든 행**을 페이지로 조회할 수 있으므로, 공유 전에 열 선택을 확인해야 합니다.

[미배치 위젯 목록과 테이블 교차 필터 화면](docs/images/dashboard-table.png)

공유 범위가 workspace일 때는 미초대 멤버의 기본 편집 권한이 있으므로 완전한 회수는 초대 전용 범위에서 사용하세요.

자동 저장은 일시 오류를 최대 3회 재시도합니다. 충돌 시 초안을 유지하고 **초안 보존 후 서버본 불러오기**로 서버 버전과 별도의 복구 초안을 함께 보관합니다. 통계 분석 화면과 데이터 모델링의 최근 서버 작업 목록에서 cluster 작업을 취소할 수 있습니다. 화면에서 사라진 차트/query 요청은 브라우저 대기열에서 제거하며 이미 접수된 작업도 best-effort 취소합니다. 탭당 interactive 작업은 최대 4개, 상태 polling은 0.7~3초로 조절됩니다.

취소는 DB 상태와 fencing을 먼저 적용하므로 취소된 작업이 결과를 공개할 수 없습니다. 실행 중 Celery prefork child는 heartbeat 확인 시 최대 약 5초 내 중단을 시도합니다(저장소 장애 시 lease 예산 적용). 물리적 중단에는 임시파일/미참조 S3 객체가 남을 수 있어 운영 GC가 필요합니다. 완료와 취소가 경합해 이미 완료된 경우에는 완료 결과를 유지합니다.

업로드는 multipart 파싱 이전 총 수신 byte와 Content-Length를 제한하며 chunked 요청에도 적용합니다. `/api/datasets`는 파일 제한+1MiB multipart envelope, legacy `/api/analyze`는 5MiB+1MiB입니다. 실제 파일 한도는 기존 ingest 단계에서도 검사합니다. 기타 요청은 `PRISM_MAX_REQUEST_BYTES`(기본16MiB), 전체 활성 큐는 `PRISM_GLOBAL_MAX_JOBS`(기본1000), workspace 활성 큐는 기존20개입니다. Helm의 `runtime.maxRequestBytes`, `runtime.maxGlobalJobs`로 조절합니다. HTTP 수신 idle timeout은 기본 30초, 전체 timeout은 3,600초입니다. cluster direct S3 multipart는 `PRISM_DIRECT_UPLOAD_ENABLED=true`로 활성화하고 브라우저 PUT CORS를 설정합니다. 서버가 part/전체 크기와 세션 소유권을 검증합니다. ingress 제한은 운영 환경에서도 설정하세요.

회귀는 표준화 공분산으로 계산하여 설명변수 단위 차이로 계수가 사라지는 문제를 수정했습니다. 차트 범주 NULL과 실제 문자열 `(결측)`도 분리합니다. cross-filter `values`는 문자열 또는 JSON null을 받으며 `null`만 결측값을 선택합니다. NULL이 표시되는 차트에서는 문자열 라벨을 따옴표로 구분합니다.

배포 전에 `python -m app.cluster.db` 또는 Helm migration hook을 실행해야 합니다. 순서형 migration은 작업·보드 ACL·공유·캐시·스케줄링·모델·계정·보존 정책·의미 메타데이터·AI 사용량 등 현재 릴리스의 테이블을 준비하고 적용 ledger를 기록합니다. 새 위젯을 이해하지 못하는 이전 프런트로 롤백하면 분석 위젯을 표시할 수 없으므로 API/worker/frontend를 함께 배포하세요.

```bash
.venv/bin/python -m pytest backend/tests -q
cd frontend
npm test
npm run build
```

실제 cluster 검증은 기존 절차에 `PRISM_BROWSER_TESTS=1`을 추가하면 설치된 Chromium/Playwright로 분석 위젯 복원과 공유 UI까지 검사합니다. [서비스 검토와 잔여 개선 상태](docs/service-review.md)를 참고하세요. 최신 완료 기준과 검증 증거는 [GOAL](docs/GOAL.md), 운영 GC·관측·격리 복원은 [운영 절차](docs/operations.md)를 참고하세요.


외부 workspace 사용자는 공유 설정에서 workspace와 계정 subject를 지정해 viewer로 초대합니다. `?shared=<grant>` 링크는 인증된 수신자만 열며 보드에 저장된 차트/분석만 조회합니다. 원본 dataset·export·job·모델 접근권한은 부여하지 않습니다. 회수와 보드 revision 변경은 진행 중 공유 조회에도 적용됩니다.

cluster interactive 결과는 workspace·snapshot·계산 조건·공유 범위별 TTL 캐시(기본 60초)와 single-flight를 사용합니다. workspace별 interactive/batch 실행 한도는 각각 기본 1이며 round-robin dispatch로 한 workspace의 연속 점유를 줄입니다. 공유 실행은 다른 구독자 보호를 위해 개별 취소를 거절하며 interactive hard timeout은 기본 120초입니다. 이는 production SLA 보장이 아닙니다.

cluster API와 모든 worker에 동일한 **`PRISM_MODEL_SIGNING_KEY`(32바이트 이상)** Secret이 필요합니다. 누락 시 시작을 거절합니다. Helm `runtime.existingSecret`에 다른 cluster credentials와 함께 넣고 Git에 저장하지 마세요. 로컬 모드는 데이터 디렉터리에 권한 0600의 키를 원자적으로 생성합니다. 백업은 키를 포함하지 않으므로 별도 보관·동일 키 복원이 필요합니다.


운영 대상 연결 전에는 [운영 배포 준비](docs/production-readiness.md)의 production values 예제와 `tools/production_preflight.py`를 사용하세요. 기본은 네트워크를 사용하지 않는 offline 점검이며, `--live`는 Secret 값을 출력하지 않고 TLS/JWKS·인증 경계·S3 설정·PostgreSQL을 읽기 전용으로 확인합니다. 실제 운영 계정/클러스터 인수는 배포 환경에서 별도로 수행해야 합니다.

## 넓은 표와 화면 영역 조회

업로드/import의 고정 256열 제한은 제거했습니다. 데이터셋 schema와 열 통계는 전체 열을 유지하고, 프로필 집계는 32열씩 나누어 실행합니다. 초기 `preview`는 최대 100열·100행·10,000셀이며 `preview_columns`, `total_columns`, `preview_truncated_columns`가 범위를 설명합니다. Excel 변환과 모델 결과 배치는 열이 많을수록 행 batch를 줄입니다.

모든 표는 가로·세로 양축 가상화를 사용하여 화면과 overscan 영역만 DOM에 둡니다. 데이터 탐색·차트 빌더·모델링 원본 표는 그 영역의 행과 열만 서버에서 가져옵니다. 분석 결과 CSV와 원본 내보내기는 화면에 렌더링된 셀만 내보내지 않고 기존 전체 결과 범위를 유지합니다. 브라우저 scroll-height 제한은 물리적 높이 cap과 논리 행 위치 매핑으로 처리합니다.

`POST /api/datasets/{id}/query`는 명시 `columns` projection 또는 `column_offset`/`column_limit`(기본100, 최대1000)을 받습니다. 행 `offset`의 기존100만행 상한은 없으며 `limit`은 최대1000행, 응답은 최대10,000셀 예산으로 실제 행 수를 줄입니다. 실제 `limit`, `requested_limit`, `total_rows`, `total_columns`, `has_more_columns`를 확인하세요. 한 번에10,000열보다 많은 projection은 여러 column window로 나눠 요청합니다. 입력 데이터 자체의 열 수를 제한하는 규칙은 아닙니다.

고정 열 제한 제거가 모든 폭과 데이터 크기에 대한 무제한 처리 보장은 아닙니다. schema/summary 전송은 O(열수), 프로필은 전체 데이터를 열 batch별로 읽으며, 큰 문자열 한 셀의 바이트 수는 cell budget으로 제한되지 않습니다. 큰 offset 탐색에는 scan 비용이 들고, Join/Pivot의 수평 페이지 정합성을 위한 전체 열 정렬에는 메모리·spill·시간이 필요합니다. 입력 포맷 자체의 한도, 기존 파일 크기·worker 메모리·timeout 및 ML feature/pivot category 목적상한은 유지합니다.


초기 예제 호환 `/api/analyze`는 여전히 5MiB·50,000행의 빠른 분석 경로이며, 열 수 단독 제한 대신 파싱 후 2,000,000셀·128MiB 예산으로 과도한 압축 입력 확장을 거절합니다. 큰 표는 일반 `/api/datasets` 업로드/import를 사용하세요.

## 라이트·다크 테마

오른쪽 위 해/달 버튼으로 라이트·다크 테마를 전환합니다. 선택은 워크스페이스의 개인 프로필에 저장되며, 브라우저에도 캐시되어 새로고침 뒤 유지됩니다. 옆의 모니터 버튼은 저장된 선택을 해제하고 운영체제의 테마를 따릅니다. 첫 방문도 시스템 설정을 사용하며 초기 화면이 그려지기 전에 적용합니다. 버튼은 Tab으로 이동하고 Enter/Space로 사용할 수 있습니다.

텍스트·보조글자·입력 경계·포커스·상태·표·모달과 차트 축/범례/tooltip을 함께 변경합니다. 사용자가 지정한 차트 데이터 색은 유지하며 PNG/SVG와 대시보드 PNG 배경은 현재 테마를 따릅니다. 핵심 semantic token 조합은 일반 텍스트4.5:1·UI 경계/포커스3:1 이상의 대비를 자동 검사합니다. 임의의 사용자 데이터 색 전체에 대한 접근성 인증을 의미하지는 않습니다.

UUID 생성은 `crypto.randomUUID()`를 우선 사용하고, 해당 API가 없는 HTTP 환경에서는 `crypto.getRandomValues()`로 UUID v4를 생성합니다. 보드·위젯·모델링 필터가 같은 helper를 사용하며 `Math.random()`으로 대체하지 않습니다. 보안 난수 API 자체를 제공하지 않는 브라우저는 명시적으로 오류를 반환합니다.

## 큰 산점도·버블의 WebGL 렌더링

산점도·버블 차트의 **차트 렌더러**에서 자동/WebGL/Canvas를 선택할 수 있습니다. 자동은1,000점 이상에서 WebGL을 검토하고, SwiftShader·llvmpipe 등 소프트웨어 구현으로 확인되면 Canvas를 사용합니다. 명시 WebGL은 작은 산점도에도 적용할 수 있습니다. 다른 차트 유형은 기존 Canvas를 사용합니다. 실제 활성 렌더러를 선택 옆에 표시하며 선호 설정은 브라우저에 저장됩니다.

WebGL은 점을 그리고 ECharts는 축·tooltip·hit-testing을 유지합니다. 선택 강조·범위 브러시 중에는 Canvas로 전환하고 해제 후 다시 선택한 경로를 사용합니다. 지원되지 않거나 컨텍스트를 잃으면 Canvas로 복원합니다. hover 때 전체 GPU buffer를 재생성하지 않고 두 점의 크기만 갱신합니다. PNG/SVG는 원본 옵션을 별도 Canvas/SVG renderer로 그려 모든 표시 대상 점과 현재 테마 배경을 보존합니다. 서버는 여전히 최대5,000점의 결정적 표본을 반환하며 원본 전체를 브라우저로 보내지 않습니다.

[동일 조건 초기 렌더 측정](docs/benchmarks/chart-render.json)은 실제 Chromium **SwiftShader**에서 각각 새chart/context를5회 생성했습니다(900×500,DPR1,animation off; process/shader cache는 남을 수 있음).

| 점 수 | Canvas median / p95 | WebGL median / p95 |
| --- | --- | --- |
| 100 | 6.9 / 63.0ms | 19.6 / 29.8ms |
| 5,000 | 195.9 / 211.5ms | 232.0 / 248.9ms |

이 환경에서는 WebGL 속도 향상을 입증하지 못했으며 자동 모드는 실제 Canvas를 선택했습니다. WebGL 렌더 경로와 정확 동작을 구현·검증한 것이며 물리 GPU의 성능 향상은 미검증입니다. 작은 표본의 p95는5회 중 최댓값이고 사용자 응답 SLA가 아닙니다. 실제 대상 기기에서 비교 후 선택하세요. Chromium/Playwright가 설치된 개발 환경에서는 `node tools/chart_render_benchmark.mjs --report /tmp/prism-chart-render.json`으로 재현할 수 있습니다.

관리자 등록 데이터 연결은 PostgreSQL·MySQL·MariaDB·Oracle·SQL Server·SQLite·DuckDB·ClickHouse·Trino·Snowflake **10종 SQL DB**, 외부 S3/GCS/Azure Blob/HTTPS/SFTP, 커스텀 JDBC, Iceberg·Delta Lake·BigQuery·Athena·REST JSON API를 지원합니다. 사용자는 모델러의 **데이터 연결** 탭에서 연결 유형과 허용된 테이블·객체를 고르고 요청별 제한 시간(기본 60초)을 설정합니다. 자격증명·JDBC 드라이버 등록, 원격 서비스별 검증 범위는 [연결 방식 문서](docs/research/connectors.md)에 정리했습니다.

### 보고서 작성과 보고 보기

왼쪽 메뉴는 **데이터 준비 → 분석 → 보고** 순서로 구성됩니다. 차트 빌더에서는 제목·축·집계를 먼저 설정하고, 필요할 때 **고급 설정 · 필터와 스타일**을 펼치세요. 차트와 분석 결과를 **대시보드로 보내기** 하면 미배치 위젯에 모입니다. 대시보드의 썸네일을 끌거나 **배치**를 눌러 캔버스에 놓고 위치·크기·레이어를 조정합니다. **위젯 목록 접기**로 작성 공간을 넓힐 수 있습니다.

**보고 보기**는 사이드바·격자·편집 도구를 숨기고 보고서 제목과 배치된 위젯를 보여줍니다. 진입하면 음수 좌표를 포함한 전체 위젯가 화면에 맞춰집니다. 글씨가 작으면 확대 후 빈 공간을 드래그하거나 캔버스에 포커스를 두고 방향키로 이동하세요. **전체 위젯 맞춤**으로 원래 전체 보기로 돌아갑니다. **Esc** 또는 **돌아가기**로 작성 화면에 복귀하며 선택 필터는 유지됩니다. 조회 권한 사용자는 보고 화면에서도 차트·테이블 교차 필터를 사용할 수 있습니다.

PNG는 전체 캔버스와 보고서 제목을 출력하며 작업용 격자를 제외합니다. 인쇄/PDF는 위젯 경계를 출력 폭에 맞춥니다. 가상 테이블 출력은 현재 조회 영역 기준이며 전체 행은 데이터 파일로 내보내세요. UX 검토와 수용 기준은 [보고 UX 검토](docs/ux-reporting-review.md)를 참고하세요.

## 계정과 개인 설정

상단 설정 또는 왼쪽 프로필에서 표시 이름·언어·테마·시간대·시작 화면·AI 자동 추천을 설정합니다. 관리자는 같은 설정 창에서 워크스페이스 계정 등록, 역할 변경, 이용 중지/재개, 변경 기록 및 연결·실행 환경을 확인할 수 있습니다. 초기 관리자 지정과 외부 인증의 경계는 [UI·계정 검토 및 운영 설정](docs/ui-ux-account-review.md)을 참고하세요.

운영 기능(최종 접속·수행 이력, 로그 보존, 자산 휴지통·최근 N건 복구, SQL 빌드 상태, SMTP·예약 보고서)은 [운영·보존·예약 보고서 가이드](docs/operations-retention-reporting.md)를 참고하세요.

12개 언어를 지원하며 언어·시간대의 초기 기본값은 사용자 기기의 시스템 설정입니다. 관리자 기본값과 개인 설정을 제공하고, 번역 누락은 영어로 표시합니다. 우선순위·보고서 예약·배포 설정은 [언어 및 시간대 가이드](docs/localization.md)를 참고하세요.
