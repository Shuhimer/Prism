# 데이터 입력·조인·조회 엔진

[데이터 처리·분석 구현 참고](data-reference.md)

## 데이터 입력과 저장

| 형식 | 입력 방식 | 내보내기 |
| --- | --- | --- |
| CSV | UTF-8, 헤더 포함, 스트리밍 Parquet 변환 | UTF-8 BOM CSV |
| JSON | 중첩 없는 객체 배열, 백엔드 스트리밍 변환 | 객체 배열, 10,000행 배치 |
| JSONL/NDJSON | 한 줄당 객체, Polars scan | JSON / 기타 형식 |
| Parquet | 업로드 또는 서버 파일/분할 디렉터리 | Parquet streaming sink |
| Excel | `.xlsx` / `.xls` 첫 시트, bounded 2-pass 자료형 탐색 | `.xlsx`, write-only 행 스트림 |

기존 50,000행 제한은 일반 데이터 경로에서 제거했습니다. 브라우저 업로드 기본 한도는 **5 GiB**이며, 더 큰 파일은 서버 가져오기를 사용하세요. 업로드의 고정 256열 제한은 없으며, 포맷 자체의 열 한도와 서버 자원 제한은 적용됩니다. Excel 자체의 시트 한도(헤더 포함 1,048,576행)는 그대로 적용됩니다. 중첩 list/struct/map 열은 지원하지 않습니다. CSV/JSONL은 최대 초기 20,480행(넓은 표는 약 200,000셀 예산에 맞춰 축소)으로 자료형을 추론하므로 이후 값의 형식이 달라지면 오류를 반환합니다.

업로드는 1 MiB씩 디스크에 기록하고 백그라운드 작업으로 처리합니다. 브라우저에는 스키마, 프로필, 처음 100행만 전달합니다. `POST /query`도 요청당 최대 1,000행입니다. pandas는 제한된 분석·모델 경로와 사용자가 작성하는 격리 Python 전처리에서도 사용합니다.

local 모드의 SQLite는 데이터 원본 BLOB 저장소가 아니라 **메타데이터·정의·작업 상태 저장소**입니다. 업로드 데이터는 `backend/.local/files/`의 Parquet로 보관합니다. 기존 BLOB 카탈로그는 원래 데이터셋 ID를 유지하며 파일 저장으로 자동 마이그레이션합니다.

### 서버의 대용량 Parquet 가져오기

```bash
mkdir -p data/inbox
# 대용량 파일 또는 partitioned/region=A/*.parquet 등을 data/inbox 아래에 배치
```

**데이터 연결·준비 → 서버 가져오기**에서 `facts.parquet` 또는 `partitioned` 같은 상대 경로를 지정합니다. `DATA_VIZ_IMPORT_ROOT`로 허용된 가져오기 디렉터리를 바꿀 수 있습니다.

서버 Parquet는 복사·재인코딩 없이 **파일 스냅샷 참조**로 등록합니다. 분할 디렉터리는 Hive 파티션 열을 읽습니다. 등록 후 원본 파일의 크기·mtime이 달라지거나 파일이 사라지면 `409`로 알려주며, 변경된 데이터를 과거 모델에 조용히 반영하지 않습니다. 이 경우 다시 가져와 새 데이터셋을 사용하세요. 디렉터리 밖 경로와 symlink 탈출은 차단합니다. CSV/JSON/Excel은 정규화된 Parquet로 복사합니다.

## 데이터 연결·준비: Join과 가상 Pivot

### 멀티 데이터셋 Join

**데이터 → 데이터 전처리**의 결합(Join) 노드에서 두 데이터셋, 1~8개 연결 키, join 종류와 키 관계를 선택합니다.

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

## 엔진과 자원 설정

| 환경변수 | 기본값 | 의미 |
| --- | --- | --- |
| `DATA_VIZ_DATA_DIR` | `backend/.local` | 카탈로그·업로드 Parquet·작업 상태 |
| `DATA_VIZ_IMPORT_ROOT` | `data/inbox` | 서버 파일 가져오기 허용 디렉터리 |
| `DATA_VIZ_EXECUTION_ENGINE` | `polars` | 기본 조회/차트 엔진. `duckdb`로 비교 가능 |
| `DATA_VIZ_QUERY_THREADS` | 직접 실행 2, 공식 실행기 자동 산정 | DuckDB 세션은 최대 4스레드. 실행기는 CPU·메모리 예산과 명시한 상한을 함께 적용 |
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

기본적으로 생성한 대용량 테스트 파일을 삭제하며 JSON 보고서는 남깁니다. `--keep-data`와 `--directory`로 보관할 수 있습니다. 실측과 측정 범위는 [대용량 검증 기록](https://github.com/Shuhimer/prism/blob/master/docs/validation/scale.md)을 참고하세요. CI는 두 엔진으로 기능 테스트를 수행하며, `Parquet scale benchmark` workflow는 필요할 때 수동 실행합니다. 원격 CI는 `.github/workflows/ci.yml`에서 두 엔진·프런트엔드·실제 cluster 경로를 검사합니다. 최신 실행 결과는 GitHub Actions에서 해당 커밋 기준으로 확인하세요.

## 넓은 표와 화면 영역 조회

업로드/import의 고정 256열 제한은 제거했습니다. 데이터셋 schema와 열 통계는 전체 열을 유지하고, 프로필 집계는 32열씩 나누어 실행합니다. 초기 `preview`는 최대 100열·100행·10,000셀이며 `preview_columns`, `total_columns`, `preview_truncated_columns`가 범위를 설명합니다. Excel 변환과 모델 결과 배치는 열이 많을수록 행 batch를 줄입니다.

모든 표는 가로·세로 양축 가상화를 사용하여 화면과 overscan 영역만 DOM에 둡니다. 데이터 탐색·차트 빌더·모델링 원본 표는 그 영역의 행과 열만 서버에서 가져옵니다. 분석 결과 CSV와 원본 내보내기는 화면에 렌더링된 셀만 내보내지 않고 기존 전체 결과 범위를 유지합니다. 브라우저 scroll-height 제한은 물리적 높이 cap과 논리 행 위치 매핑으로 처리합니다.

`POST /api/datasets/{id}/query`는 명시 `columns` projection 또는 `column_offset`/`column_limit`(기본100, 최대1000)을 받습니다. 행 `offset`의 기존100만행 상한은 없으며 `limit`은 최대1000행, 응답은 최대10,000셀 예산으로 실제 행 수를 줄입니다. 실제 `limit`, `requested_limit`, `total_rows`, `total_columns`, `has_more_columns`를 확인하세요. 한 번에10,000열보다 많은 projection은 여러 column window로 나눠 요청합니다. 입력 데이터 자체의 열 수를 제한하는 규칙은 아닙니다.

고정 열 제한 제거가 모든 폭과 데이터 크기에 대한 무제한 처리 보장은 아닙니다. schema/summary 전송은 O(열수), 프로필은 전체 데이터를 열 batch별로 읽으며, 큰 문자열 한 셀의 바이트 수는 cell budget으로 제한되지 않습니다. 큰 offset 탐색에는 scan 비용이 들고, Join/Pivot의 수평 페이지 정합성을 위한 전체 열 정렬에는 메모리·spill·시간이 필요합니다. 입력 포맷 자체의 한도, 기존 파일 크기·worker 메모리·timeout 및 ML feature/pivot category 목적상한은 유지합니다.


초기 예제 호환 `/api/analyze`는 여전히 5MiB·50,000행의 빠른 분석 경로이며, 열 수 단독 제한 대신 파싱 후 2,000,000셀·128MiB 예산으로 과도한 압축 입력 확장을 거절합니다. 큰 표는 일반 `/api/datasets` 업로드/import를 사용하세요.

## 관계 편집용 스키마 조회

`GET /api/datasets/{identifier}/schema`는 기존 데이터셋 조회와 같은 서비스 접근 검사를 거쳐 `id`, `name`, `rows`, 전체 `columns` 메타만 반환한다. `preview`와 `summary`를 전송하지 않는다. 없는 데이터셋은 404이며 기존 `GET /api/datasets/{identifier}` 응답은 그대로 유지한다. 관계 편집기는 이 응답을 버전별로 재사용하고 노드별 실패를 독립 복구한다.

CSV 업로드는 먼저 문자열을 임시 Parquet에 기록하고 전체 유효값에서 컬럼별 자료형을 정합니다. 1,024열 이상이면 자료형 검사와 형변환을 좁은 열 묶음으로 나눕니다. 원본 바이트 수와 전체 셀 수가 모두 작은 경우에는 한 번 읽어 메모리에서 변환하고, 큰 경우에는 행 배치 단위로 최종 Parquet를 작성합니다. 늦게 등장한 값, 앞자리 0이 있는 식별자, 날짜 형식도 동일한 추론 규칙을 따릅니다.
