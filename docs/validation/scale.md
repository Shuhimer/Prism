# Parquet 1억+ 행 검증

> **시점 기록:** 아래 검토·설계·측정 수치와 당시 미구현 항목은 작성 시점의 근거를 보존한다. 현재 기능·운영 계약은 [현행 문서 목록](../README.md)을 기준으로 확인한다.


2026-11-02 로컬 관리 환경에서 실제 Parquet 파일을 생성해 검증했다. 기능 테스트와 규모 테스트는 별개다. 아래 값은 각 경로의 단일 실행 측정이며 보편적 성능 순위나 서비스 SLA를 뜻하지 않는다.

## 데이터·환경

- 행 수: **100,000,001**. Parquet footer의 실제 행 수를 확인한다.
- fact: `id`, `customer_id`, `metric`, `value`의 4개 열.
- dimension: 고객 1,000명, 10개 segment. many-to-one LEFT join.
- 원본 파일: 약 107.6MB. 반복 패턴이 많아 압축이 잘 되는 합성 데이터다. 임의의 넓은·비압축성 운영 데이터의 대표성은 보장하지 않는다.
- 환경: CPU quota 4 vCPU, RAM 16GiB. 쿼리 스레드는 두 엔진 모두 2개.
- DuckDB 1.5.6, Polars 1.44.2. DuckDB memory limit 256MB. Polars에는 같은 hard cap을 적용했다고 주장하지 않으며 실제 프로세스 RSS를 검사한다.
- 파일 생성 직후 측정하므로 OS 파일 캐시는 따로 비우지 않았다. 처리 시간에 네트워크 업로드는 포함하지 않는다.

## 정확성 검증

1. 실제 Parquet row count가 100,000,001인지 확인한다.
2. 고객 dimension join 후 행 수가 유지되는지 검사한다.
3. 고객 ID 100~899 필터 후 **80,000,000행**을 집계한다.
4. 전체 `value` 합이 **4,040,000,000**인지 독립적인 Python 계산식과 비교한다.
5. virtual pivot의 revenue/cost 합이 각각 **2,020,000,000**인지 확인한다.
6. pivot 차트와 제한된 query 결과가 일치하는지 확인한다.
7. 원본 preview는 100행이며 RSS peak가 2GiB 미만인지 검사한다.
8. 쿼리 계획에서 Parquet scan, projection/filter pushdown과 join을 확인한다.

## 측정 결과

| 작업 | DuckDB 재검증 | Polars native streaming |
| --- | ---: | ---: |
| 등록·프로필 | 8.396초 | 3.475초 |
| 가상 join 생성·프로필 | 13.801초 | 8.701초 |
| 필터·join 차트 전체 집계 | 2.834초 | 2.385초 |
| 가상 pivot 생성·프로필 | 6.400초 | 8.356초 |
| 제한된 pivot 결과 조회 | 2.427초 | 3.142초 |
| pivot 차트 | 2.119초 | 2.591초 |
| 프로세스 최대 RSS | 230.35MiB | 963.35MiB |

이 workload에서는 Polars의 프로필·일반 집계가 빨랐지만 pivot은 DuckDB가 빨랐고 메모리도 더 적게 사용했다. 따라서 기본 경로는 Polars LazyFrame/streaming으로 두고 큰 build side·고카디널리티 집계 등에는 DuckDB spill 경로를 유지했다.

## 실패를 검출한 메모리 회귀 테스트

첫 Polars 구현에서 `collect(engine='streaming', background=True)`를 사용하면 내부적으로 concurrent collect 경로로 들어가 streaming 실행을 우회하는 것을 확인했다. 해당 구현은 약 **8,775MiB RSS**로 2GiB 기준을 실패했다. `background=False`의 실제 native streaming 수집으로 바꾸고, 비동기 처리는 애플리케이션 작업 큐에서 수행한 뒤 **963.35MiB**로 통과했다. 기준을 완화해서 통과시킨 것이 아니다.

## 재현과 한계

```bash
.venv/bin/python backend/benchmarks/large_scale.py --engine polars --rows 100000001 --report /tmp/polars.json
.venv/bin/python backend/benchmarks/large_scale.py --engine duckdb --rows 100000001 --report /tmp/duckdb.json
```

모든 raw timings, row counts, 합계, 버전, peak RSS와 query plan을 JSON에 기록하고 assertion 실패 시 비정상 종료한다. 성공·Python 예외·assertion 실패 시 보고서를 남긴다. 생성한 테스트 파일은 기본적으로 삭제한다.

이 검증은 low-cardinality 집계와 작은 dimension join의 정확성·bounded materialization을 입증한다. 1억×1억 다대다 join, 무제한 고유 키 group-by, 임의의 넓은 문자열 열, 모든 mining 알고리즘의 전체 학습이 항상 가능하다는 검증은 아니다. 모델별 streaming/sample 정책과 query/resource 제한을 별도로 적용한다.

재검증 JSON: [Polars](benchmarks/polars-100000001.json), [DuckDB](benchmarks/duckdb-100000001.json).
