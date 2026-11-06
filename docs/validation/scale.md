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

## 2026-11-05 현행 구현 재검증

이번에는 **100,000,000행·4컬럼**의 동일 계열 합성 데이터로 재검증했다. 범용 성능 보장이 아니라 해당 데이터와 쿼리의 실측이다.

- 첫 실행은 결과 정확성은 만족했지만 최대 RSS **4,170.42 MiB**로 기존 **2 GiB** 기준에 실패했다. [실패 기록](benchmarks/polars-100m-before-profile-fix-20261105.json)을 보존한다.
- 프로파일의 유한 수치 집계와 `is_in([0,1])`을 함께 실행하면 Polars가 전체 컬럼을 메모리에 올리는 것을 독립 프로세스별로 확인했다. 동등한 스칼라 비교로 변경했고, 결측·NaN·무한대·부호 있는 0의 결과 동등성을 테스트했다. [진단 기록](benchmarks/profile-memory-diagnosis-20261105.json).
- **스레드·배치·샘플·RSS 합격 기준을 변경하지 않은 재실행**에서 최대 RSS **1,025.98 MiB**, 8천만 필터 행, 합계 **4,040,000,000**, 피벗의 revenue/cost 각 **2,020,000,000** 검증을 통과했다. [통과 기록과 단계별 RSS](benchmarks/polars-100m-profile-fixed-20261105.json).
- 별도 프로세스에서 4개 사용자 흐름을 2개 작업 프로세스로 실행했다. 차트·표 총 8개 작업이 **7.498초**에 완료됐고 프로세스별 최대 RSS는 **315.05~317.62 MiB**였다. 직접 서비스 함수 호출이며 HTTP·테넌트 격리·broker admission 부하 시험은 아니다. [동시 조회 기록](benchmarks/polars-100m-concurrent-20261105.json).
- 완전한 좌표 컬럼의 표본 추출은 전체 우선순위 정렬 대신 표본 수에 비례하는 Floyd 인덱스 샘플을 사용한다. 같은 필터 모집단에서 5,000개 중복 없는 점을 얻는다. 8천만 필터 행의 최초 실행은 기존 **1.5257초**, 인덱스 방식 **1.5069초**로, 이 단일 측정만으로 의미 있는 속도 향상을 주장하지 않는다. 필터·필수 컬럼 스캔 비용은 남는다. [표본 측정](benchmarks/point-sampling-100m-20261105.json).

실제 S3+PostgreSQL 테스트에서는 두 엔진의 등록·프로파일·게시·중앙값과 좁은 열 조회가 전체 파일 staging 없이 통과했다. 3.8 MB 테스트 객체에 로컬 전체 파일 캐시 예산을 **1바이트**로 설정하고 staging 호출을 금지했으며, 좁은 조회의 전송량은 전체 객체의 1/3 미만이었다. 잘못된 ETag 조건도 실제 서버에서 거부됐다. 이 전송 비율을 모든 Parquet 압축·row group·선택 열 조합에 일반화하지 않는다.

최종 통합 회귀는 데이터·분석·대시보드 **1,029 passed / 9 skipped**, 실제 클러스터 **66 passed / 8 skipped**였다. 클러스터의 별도 opt-in으로 실제 Chromium software-WebGL과 S3 범위 읽기 **4개**를 추가 실행해 모두 통과했다. 점 선택→다른 차트 필터, 범위 선택→초기화, hover의 부분 버퍼 갱신, context loss의 Canvas 전환, PNG/SVG 내보내기를 확인했다. 소프트웨어 WebGL이므로 실제 GPU 프레임 처리량 벤치마크로 해석하지 않는다. 프런트엔드 테스트 **28개**와 TypeScript/Vite 빌드도 통과했다.

로컬 Kubernetes 인수 시도는 중첩 overlay mount 제약, native snapshotter 재시도에서는 `/dev/kmsg` 부재에 따른 kubelet 종료로 진행하지 못했다. 메모리 OOM 이벤트는 없었다. 임시 클러스터와 별도 검증용 PostgreSQL/RabbitMQ/S3 및 생성 자격증명은 제거했다. 실제 대상 Kubernetes/CNI 실행만 환경 의존 검증으로 남긴다.

## 2026-11-06 넓은 데이터 HTTP 기준선

1억 행·4컬럼 직접 함수 시험과 별도로 [30,000행·300컬럼 HTTP 기준선](http-wide-baseline.md)을 추가했다. 실제 localhost API로 4/16개 동시 client의 차트·표·비동기 기술통계 120개를 실행했다. 정확성은 통과했지만 16client에서 로컬 큐의 503 접수 거절 55회를 벤치마크가 제한적으로 재시도했다. 최소 설치의 포화 동작을 드러낸 측정이며, 현재 UI의 무오류 동작이나 운영 SLA를 보장하지 않는다.
