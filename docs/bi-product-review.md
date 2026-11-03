# BI 제품 완성도와 SQL 준실시간 아키텍처 검토

> **시점 기록:** 아래 검토·설계·측정 수치와 당시 미구현 항목은 작성 시점의 근거를 보존한다. 현재 기능·운영 계약은 [현행 문서 목록](README.md)을 기준으로 확인한다.


기준: `88c6c90` · 2026-11-02. 제품/UX, 데이터 아키텍처, 운영/보안, 분석 신뢰성, 성능/비용의 **GPT-6.1-Sol Medium 에이전트 5명**이 **5라운드**에 걸쳐 독립 실사 → 교차 반론 → 아키텍처 협상 → 장애 반증 → 최종 표결을 진행했다. 이 변경은 평가·설계 문서이며 제안된 준실시간 기능의 구현 완료를 뜻하지 않는다.

## 결론

현재 서비스는 **기능이 풍부한 협업형 데이터 분석 워크스페이스**다. 가상 테이블, 16종 차트, Join/Pivot, 통계·ML, 자유 배치 보고 캔버스, 공유, AI 도구 실행, cluster 작업 복구 기반은 실제 구현되어 있다. 그러나 **데이터가 지속적으로 갱신되고, 조직이 동일한 지표를 신뢰하며, 정해진 지연·비용·권한 범위에서 소비하는 기업 BI 제품**으로는 핵심 연결 고리가 부족하다.

**5라운드 최종 표결은 5명 모두 개선 아키텍처에 조건부 승인**이다. 운영 출시 승인이 아니며 아래 P0 게이트와 실제 소스 인수검사를 충족해야 한다. 기업 BI 전체의 최종 성숙도 판단은 약 2/5이며, 일부 스냅샷/작업복구 기능은 제한된 통합 검증 단계에 도달했다.

기능 수를 늘리기보다 **데이터 수명주기 → 정책과 지표 계약 → 최신성·조회모드 → 검증된 운영 품질**을 우선한다. 현재 전체 평가는 공통 척도의 대략 **2단계(구현됨)~3단계(제한된 통합 검증)**다. 백분율 완성도나 운영 SLA를 의미하지 않는다.

가장 중요한 사실: **SQL 커넥터는 현재 전체 테이블을 불변 Parquet으로 가져오는 방식이다. 결과 캐시 TTL 60초, 쿼리 timeout 60초, 작업 상태 polling은 SQL 원본이 60초 내 갱신된다는 뜻이 아니다.**

## 구현 근거와 미충족 항목

| 관점 | 확인한 기반 | 중요한 공백 | 판단 |
| --- | --- | --- | --- |
| 분석·보고 UX | 데이터 탐색, 검색 가능한 피쳐 선택, 차트/분석 결과 전송, 캔버스·보고 보기·내보내기 | 갱신 상태/최신성, 저장된 업무 조회조건, drill-through, 반복 구독·배포 | 셀프서비스 기반은 강함, 반복 BI 소비는 부족 |
| 데이터 연결 | SQL·객체·레이크·서비스 연결, bounded snapshot 가져오기 | 원본 바인딩과 안정적 논리 ID, 예약 갱신, 증분/삭제, Direct Query | 연결 종류와 지속 갱신 능력은 구분 필요 |
| 분석 신뢰성 | Join cardinality 검사, 표본/근사 표시, 분석·모델 실행 보관 | 공통 지표·달력·단위·정밀도, 데이터셋 간 의미 필터, 시계열/그룹 평가 | 조직 공통 KPI의 의미 보증 부족 |
| 권한·거버넌스 | JWT workspace 격리, 보드 ACL, 외부 공유 전용 경로, 모델 키 암호화 | subject별 dataset ACL·RLS/CLS, 지속 품질 규칙, 독립 감사·키 회전 | 보드 viewer를 원본 제한 사용자로 해석하면 안 됨 |
| 운영·성능 | outbox, lease/fencing, 공정 배차, cache singleflight, HPA/KEDA 설정 | 원본별 총 부하 제한, representative concurrent load, 실제 운영 HA/SLO 인수 | 설계/시험 환경 증거와 운영 증거를 분리 |
| AI | 텍스트 도구, 검증된 제안, 실제 분석 실행, 필터 반응 인사이트 | 데이터 시점·지표 버전 evidence, 일별 비용/사용량 예산 | 기능 확대보다 근거·비용·정책 일관성 우선 |

주요 코드 근거:

- [SQL 가져오기](../backend/app/connectors.py): `SELECT *` → 배치 Parquet → 신규 데이터셋. PostgreSQL 단일 커서의 MVCC와 다중 테이블 공통 시점 보장은 다르다. SQLAlchemy/JDBC의 원본 제약도 동일하지 않다.
- [저장](../backend/app/storage.py), [관계 모델](../backend/app/relational.py): 현재 불변 원본 ID에 대한 Join/Pivot이므로 합리적이지만, 갱신에는 별도 논리 ID·버전·전이적 lineage가 필요하다.
- [캐시](../backend/app/cluster/cache.py), [스케줄링](../backend/app/cluster/scheduling.py): 결과 재사용과 작업 공정 배차이며 주기적 데이터 갱신 기능이 아니다.
- [데이터 접근](../backend/app/cluster/repository.py), [보드 공유](../backend/app/cluster/sharing.py), [외부 공유](../backend/app/cluster/shared_boards.py): workspace 데이터 접근과 보드 접근의 경계를 구분해야 한다.
- [분석 provenance](../backend/app/sql_analysis.py), [모델](../backend/app/models.py): 고정 원본에서의 재현성은 강점이며 live 원본에 `snapshot=True`를 그대로 확대하면 안 된다.
- [규모 검증](scale-validation.md), [동시 조회 측정](benchmarks/release-load.json), [운영 인수](production-readiness.md): 1억+1행 검증은 반복 패턴이 많은 약 108MB, 4개 열의 합성 데이터다. 12 동시 요청 검증은 1,000행·3개로 단일화된 작업이다. 넓은 고카디널리티 데이터에 서로 다른 필터를 적용하는 다중 사용자 SLA 증거가 아니다.

SQL `NUMERIC/Decimal → float64` 변환은 특히 금융 정밀도 검토 대상으로 확인됐다. 금액 정확성을 지원 범위에 포함한다면 입력부터 저장·집계·표시·내보내기까지 Decimal 계약이 출시 조건이다.

## SQL 준실시간: 하나의 방식 대신 명시적 모드

| 모드 | 선택 조건 | 제공할 계약 | 주요 비용·제약 |
| --- | --- | --- | --- |
| 수동/예약 Extract | 전체 가져오기·프로파일·검증이 목표 지연과 원본 예산 내 완료 | 불변 버전, 원자적 승격, last-success, 실패 시 이전 버전 보존 | 전체 복제 비용; 큰 테이블에 짧은 주기 강제 금지 |
| 제한 Direct Query | 승인된 view/읽기 복제본/warehouse에서 집계 계획과 source budget 검증 | typed query의 projection/filter/aggregation pushdown, 반환량·동시성·deadline, 조회 evidence | 원본 부하·장애가 응답에 영향; replica lag와 원본 시점 미확인 가능 |
| Incremental Extract | PK, change ordering, 변경/삭제 처리 계약과 재검증 경로가 있음 | upsert/delete, checkpoint, 중복 제거, reconciliation, 버전 승격 | 단순 updated_at/ID는 커밋 순서가 아니므로 누락 가능 |
| CDC 기반 Serving | 수정·삭제 포착과 짧은 지연이 중요하고 운영 가능한 수집 계층이 있음 | 외부 CDC → durable staging → 일관 serving 버전 | 수집·재처리·스키마·보존·운영 비용; 범용 기본값으로 도입하지 않음 |

기존 Polars 기본 경로와 불변 extract는 유지한다. 현재 단일 벤치마크만으로 DuckDB 전체 전환을 결정하지 않는다. SQL Direct Query와 Polars/DuckDB의 Parquet pushdown은 서로 다른 기능이다.

**첫 구현은 한 소스·한 업무의 수직 파일럿**으로 시작한다. 작은 승인 테이블은 예약 extract가 유리할 수 있고, 큰 테이블의 제한된 KPI는 Direct Query가 유리할 수 있다. 두 경로를 동시에 완성할 필요는 없다. 현재 지원하는 DB들을 삭제하는 것이 아니라 DB별 `snapshot / refresh / incremental / direct / cancel / consistency` capability를 따로 공개한다. 최초 pilot DB는 실제 사용 비중과 시험 가능한 환경으로 정하며 한 DB의 결과를 Oracle·MySQL 등 다른 드라이버의 보증으로 확대하지 않는다.

60초/5분/1시간은 요구 수집과 실험의 **예시 시나리오**다. 사용자와 확정한 최신성 SLA가 아니다. 쿼리 실행 timeout과 데이터 freshness 목표는 별도 설정이다.

## 공통 아키텍처

```mermaid
flowchart TD
  UI[보드·차트·테이블·AI·내보내기] --> Contract[권한 + 지표 + 필터 + 실행 세대]
  Contract --> Session[조회 세션 / dependency manifest]
  Session --> Cache[정책·지표·데이터 버전별 결과 캐시]
  Cache --> Planner[소스 capability / query planner]
  Planner --> Extract[버전 고정 Parquet · Polars/DuckDB]
  Planner --> Admission[원본 단위 admission · deadline · 취소]
  Admission --> SQL[승인 SQL view / replica / warehouse]
  Refresh[갱신 스케줄러] --> Admission
  Admission --> Stage[추출·변경 staging / 품질검사]
  CDC[외부 CDC] --> Stage
  Stage --> Publish[fence + expected-parent CAS · 원자적 승격]
  Publish --> Extract
  SQL --> Evidence[bounded 결과 + 시점/근거]
  Extract --> Evidence
  Evidence --> UI
```

최소 저장 계약:

- `SourceBinding`: 원본 resource ID, 승인 view/테이블, credential reference, capability, 권한 scope, 동시 실행·부하 예산. 같은 DB를 가리키는 alias들이 별도 예산으로 제한을 우회하지 않게 한다.
- `LogicalDataset`: 사용자가 선택하는 안정 ID, 원본 바인딩/정의, 갱신 정책, current published version.
- `DatasetVersion`: 불변 파일/manifest, schema·metric revision, 부모 버전 closure, 추출 구간·source token, 품질 결과. 새 버전 완성 전 기존 pointer를 바꾸지 않는다.
- `RefreshRun`: 예정/시작/완료, lease/fence, 이전/대상 버전, checkpoint, 원본 부하, 실패·재시도·다음 실행. 겹친 예약은 합치고 backlog를 무제한 누적하지 않는다.
- `QueryEvidence`: dataset versions 또는 live read token/관측 구간, metric/policy revision, 필터, board/config generation, bounded 결과와 근사 정보. live evidence ID를 원본 전체 snapshot ID라고 부르지 않는다.
- `Freshness`: source-as-of가 확인되는지, 마지막 성공 반영·조회 시각, 목표 지연, 다음 갱신, stale/error/unknown. source-as-of가 없으면 source lag도 unknown이다.

캐시·차트·표·AI·export는 같은 실행 계약을 사용한다. 전이적 부모 버전과 현재 effective policy를 캐시 키에 포함하며 반환 직전에도 현재 권한을 확인한다. 권한 회수된 결과는 last-good으로도 반환하지 않는다. 이미 사용자에게 전달된 파일이나 외부 모델에 전송된 바이트를 되돌릴 수 있다고 보증하지 않는다.

대시보드 manifest 고정은 **우리가 어느 결과들을 함께 보여줬는지**를 고정한다. 서로 다른 원천의 글로벌 동일 시점 트랜잭션을 자동 보장하지 않는다. 이를 요구하는 업무에는 원천 공통 snapshot 또는 별도 정합성 경계가 필요하다.

보고서의 결과 재표시와 원본 쿼리 재실행의 재현성도 다르다. 고정 보고·AI 설명은 보관된 aggregate evidence로 충분한 경우가 있으나, 학습을 재현하려면 입력 snapshot까지 보관해야 한다.

## 구현 순서와 출시 게이트

| 순서 | 작업 묶음 | 종료 조건 | 규모/위험 |
| --- | --- | --- | --- |
| P0-A | 지원 범위·권한 경계·최소 지표·freshness·source admission·감사 | 동일 지표/필터/scope 계약, unknown 표기, 예산 초과 admission 거절, 접근/공유/회수/export 감사 | M~L / 높음 |
| P0-B | 논리 ID·버전·조회 evidence·갱신 상태·안전한 승격/캐시 | crash/재시도에도 partial publish 없음, 이전 정상 버전 복구, 파생/보드 버전 혼합 검출 | L / 높음 |
| P0-C | 실제 소스의 한 가지 refresh 또는 direct 경로 | 정확성·최신성·원본 부하·동시성·장애 시험을 모두 만족 | M~L / 소스 의존 |
| P1 | 검증된 증분, 스키마/품질/lineage, 공통 지표·업무 달력·차원 필터 | 삭제/늦은 변경 보완, 금융·시간 정밀도, KPI 계약 시험, 승인된 차원 매핑 | L / 높음 |
| P1 | 저장 뷰·drill-through·데이터 카탈로그·그룹/권한 관리·AI 예산 | 반복 소비와 원인 탐색 가능, 사용자가 동료·소유자·근거를 찾을 수 있음 | M~L / 중간 |
| P2 | 보고 구독·지표 경보·페이지 보고·게시 버전/배포 흐름 | 성공 갱신 기반 발송, 시간대·권한 회수·중복/재시도 처리, 고정 manifest | M~L / 중간 |
| P2 | 고급 semantic·모델 평가·CDC 확대·운영 자동화 | 필요 업무와 대표 부하의 증거에 따라 확장 | L / 높음 |

Direct Query만을 선택한 첫 파일럿에는 예약 extract 스케줄러가 필수 선행 조건이 아니다. 해당 모드의 execution/evidence·권한·원본 예산 계약을 먼저 완성한다. 지원하는 지표의 schema·정밀도·timezone·단위·grain·Join/Pivot assertion은 P0 검증에 포함하고, 범용 drift 감지·자동 복구만 후순위로 둔다. 기본 감사와 실행 상한 역시 P0이며 P1의 예산/관리 항목은 관리 기능 확장을 뜻한다.

M/L은 상대적 작업 규모이며 일정 약속이 아니다. 금융 precision, 사용자별 행·열 분리 등 실제 업무의 필수조건은 P1에 있어도 해당 파일럿의 P0 출시 게이트로 승격한다.

제한 파일럿은 동질 권한 workspace와 승인 source view/최소권한 계정으로 가능하다. 서로 다른 사용자가 같은 workspace에서 다른 행·열을 볼 필요가 있다면 **dataset ACL + RLS/CLS 또는 동등한 물리 격리**가 선행한다. 이를 제품 설명에서 감추거나 보드 ACL로 대체하지 않는다.

## 필수 인수 시나리오

1. **갱신 정확성:** 장기 트랜잭션·동일 timestamp·순서 역전·hard delete를 넣고 기준 DB와 대조. 시간 overlap만으로 완전성을 보장하지 않는다. 지원하지 않는 패턴은 거부하거나 full reconciliation으로 보완한다.
2. **publish 복구:** checkpoint 전후·파일 저장 후·pointer 전환 전후 워커 종료. 오래된 fence가 승격하지 못하며 데이터/serving checkpoint가 함께 반영되고 재처리가 중복을 만들지 않는다. CDC 수신 위치와 serving 적용 위치는 분리한다.
3. **보드·권한 경합:** 10개 위젯 중 일부 완료 시 refresh, 필터 변경, 권한 회수. 캐시·AI·내보내기가 타세대·타scope 결과를 반환하지 않는다. 상태 저장소 오류도 민감 결과의 허용으로 처리하지 않는다.
4. **정밀도·의미:** 큰 Decimal 금액, DST/업무 시간대, fanout, 신규 pivot 값, NULL 의미 변경. 호환성 검사 실패 시 자동 승격을 보류한다.
5. **최신성:** timeout·복제 지연 미확인·실패 시 last-good을 현재 값으로 포장하지 않는다. 현재 scope/metric/filter가 일치하는 결과만 stale 표시로 허용하고 마감 업무는 정책에 따라 차단한다.
6. **부하·비용:** 실제 폭·카디널리티·압축률·고유 필터 workload의 cold/warm cache와 1/10/50 사용자 실험. 전체 보드 완료 p95, 실패율, 큐 대기, 읽은 바이트·원본 QPS·연결·CPU·비용을 측정한다. 숫자는 실험 크기이지 지원 사용자 약속이 아니다.
7. **클라이언트·AI:** 숨은 탭 갱신 중지, debounce/coalescing, 전송 실패 backoff+jitter, 긴 brush 조작의 AI 누적 호출. 비용 상한은 동시성·토큰 예약 등 사전 강제 수단과 사후 추정 비용을 구분한다.

## 실제로 바뀐 의견과 남긴 조건

| 쟁점 | 초기 입장 | 최종 합의 |
| --- | --- | --- |
| 첫 SQL 갱신 경로 | 제품·데이터: 예약 전체 extract 먼저 / 성능: 제한 direct 고려 | 업무·원본 예산으로 한 수직 경로 선택. 보편적 순서 강제하지 않음 |
| 엔진 기본값 | 성능: DuckDB를 비용 예측 후보로 검토 | 기존 Polars 기본 유지. 대표 부하·정확성 비교 없이 교체하지 않음 |
| 기업 권한 게이트 | 운영: dataset RLS/CLS 공백을 P0로 지적 | 동질 권한의 제한 파일럿 가능. 차등 행·열 요구에는 RLS/CLS 또는 동등 격리 선행 |
| live AI·고정 보고 | 분석: extract 고정을 넓게 요구 | 보관된 bounded aggregate evidence로 보고 재표시 가능. 학습 재현은 입력 snapshot 필요 |
| 동일 시점 | manifest 고정으로 일관성 표현 | 버전 선택의 고정과 원천 글로벌 동시 snapshot을 명확히 구분 |
| 예산 | 비용·스캔 예산으로 source 보호 | 동시성/연결 등 하드 제어와 강제 상한이 없는 CPU/scan/과금의 소프트 예산 구분 |

잔여 정보 부족은 첫 파일럿 모드·실제 SLO·대표 부하·금융/권한 지원 범위다. 후보 아키텍처의 방향에는 추가 반대가 없으나, 이 입력과 P0 조건 없이 운영 완성으로 평가하는 데에는 동의하지 않았다.

## 토론 기록과 검증 범위

- [R1 독립 실사](reviews/bi-product-2026-11-02/round-1.md)
- [R2 교차 반론](reviews/bi-product-2026-11-02/round-2.md)
- [R3 아키텍처 협상](reviews/bi-product-2026-11-02/round-3.md)
- [R4 장애 반증](reviews/bi-product-2026-11-02/round-4.md)
- [R5 최종 표결](reviews/bi-product-2026-11-02/round-5.md)

이번 검토는 코드·테스트 소스·기존 검증 보고서 기반이다. 일부 관점의 제한 sandbox 테스트 시도는 정체되어 종료했으며 새 통과 증거로 사용하지 않았다. 이전 구현 작업의 backend 366 passed/35 skipped, frontend 12개 파일 통과를 현재 운영 적합성이나 원격 SQL 준실시간 검증으로 확대하지 않는다. 이번에는 실제 원격 SQL 변화·운영 Kubernetes 부하·상용 모델 품질을 새로 검증하지 않았다.

미확정 입력은 실제 사용 DB/버전, read replica 여부, 변경량·삭제 패턴, 목표 freshness, 동시 사용자/위젯, 원본 부하 예산, 사용자별 데이터 분리, 금융 정밀도, 보고 재현성/보존 요구다. 이 정보에 따라 첫 수직 파일럿의 모드와 인수 수치를 정해야 한다.
