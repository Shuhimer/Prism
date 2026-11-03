# BI 제품 검토 · 라운드 1

기준 커밋 `88c6c90`. GPT-6.1-Sol Medium 5개 관점의 실제 라운드 기록. 각 라운드는 이전 라운드의 모든 의견을 읽고 진행했다(1라운드는 독립 검토). 점수는 검토 의견이며 제품 성능 측정치가 아니다.


---

## product

# 제품/UX 관점 · 라운드 1 · 88c6c90

판정: **분석 워크스페이스로는 설득력이 있지만, 반복적으로 신뢰하고 소비하는 기업 BI 제품으로는 아직 전환 단계**다. 파일→탐색→차트/통계→미배치 객체→캔버스→보고 보기의 여정, 같은 데이터셋 교차 필터, 서버 저장/충돌 복구, 인증된 외부 공유는 구현되어 있다. 단순 차트 데모라고 평가하면 부정확하다. README, 실제 React 흐름, 연결 구현과 테스트 소스를 독립적으로 읽었다. 이번 라운드에서는 실행 시험을 하지 않았으므로 문서의 과거 통과 기록과 현재 직접 확인을 구분한다.

1. **P0 · “새로운 SQL 데이터가 언제 보고서에 반영되는가”라는 핵심 여정이 없다.** `backend/app/connectors.py:90,165`는 허용 테이블을 SELECT하여 Parquet 스냅샷을 만들고, `frontend/src/Modeler.tsx:116`도 “새 데이터셋 스냅샷”을 명시한다. `docs/research/connectors.md`는 변경 시 재가져오기와 새 ID를 요구하고 CDC 부재를 설명한다. 따라서 연결 종류가 많다는 사실은 최신성 보장이 아니다. 우선 source binding과 immutable snapshot을 분리하고, 사용자가 기존 보드의 정의를 유지한 채 새 스냅샷을 검증·승격·롤백하도록 만들자. 예약 전체 갱신부터 시작하고 성공 후 원자적 전환, 실패 시 이전 버전 보존을 수용 기준으로 삼는다. **노력 L, 위험 H:** 데이터셋 ID에 붙은 Join·차트·공유·캐시 참조를 동시에 설계해야 한다.

2. **P0 · 최신성 UX가 생성 시각과 혼동될 수 있다.** `frontend/src/types.ts:3`의 DatasetInfo에는 `created_at`만 있고 원본 기준 시각, 마지막 성공 동기화, 지연, 다음 갱신, 실패 상태가 없다. `main.tsx`와 `Dashboard.tsx`의 보고 흐름에도 이 계약을 발견하지 못했다. 반면 AI 설명은 `AgentWidget.tsx`에서 `generated_at`을 표시한다. 설명 생성 시각은 원본 최신 시각이 아니다. 보고서 상단에 “원본 기준 / 반영 완료 / 목표 지연 / 지연 또는 실패”를 분리하고, 여러 데이터셋이면 가장 오래된 기준과 상세 목록을 제공하자. **노력 M, 위험 M:** 실제로 측정하지 못한 source watermark를 최신이라고 표시하지 않아야 한다. 갱신 엔진 이전에도 기존 스냅샷의 나이와 수동 반영 상태를 명시하면 가치가 있다.

3. **P1 · 셀프서비스의 단위가 승인된 업무 지표보다 물리적 열에 머문다.** `types.ts`의 Column은 자료형·결측·고유값 중심이며 ChartConfig는 열과 집계 함수다. `Modeler.tsx`에는 Join/Pivot이 있고 모델 artifact lineage도 존재하지만, 코드/문서 검색에서 공통 지표 정의·업무 설명·인증·소유자·용어집 관리 기능을 확인하지 못했다. 매출의 중복 집계, 회계 기간, 분모 정의를 차트마다 재발명하게 된다. 최소한 재사용 지표와 차원에 단위·표시 형식·허용 집계·소유자·정의를 붙이고 빌더와 AI가 같은 정의를 사용하게 하자. **노력 L, 위험 H:** Join fanout과 필터 의미를 검증하지 않으면 “공통 지표”가 잘못된 신뢰를 만든다. 기존 cardinality 검사와 근사 표시가 좋은 출발점이다.

4. **P1 · 보고는 가능하지만 반복 배포와 장문 보고 소비는 부족하다.** `Dashboard.tsx`, `Sharing.tsx`에는 보고 보기·PNG/PDF·인증 공유가 실제 존재한다. 다만 구독/예약 발송/업무 지표 경보 기능은 검색에서 발견하지 못했고, `cluster/scheduling.py`는 workspace 작업 공정 배분이지 보고 배포 예약이 아니다. `docs/ux-reporting-review.md`도 페이지/슬라이드 구분과 표 전체 행 출력을 후속 설계로 남긴다. 우선 수신자가 로그인 후 동일한 필터·기준 시각으로 보는 저장 뷰와 구독을 만들고, 갱신 성공 이후에만 발송하자. **노력 M~L, 위험 M:** 권한 회수, 시간대, 중복 발송, 실패 재시도를 제품 계약에 포함해야 한다.

5. **P1 · 관리자 중심 연결/초대가 조직 확장을 제한한다.** 연결은 `PRISM_EXTERNAL_CONNECTORS` 배포 설정이고 공유는 `Sharing.tsx`에서 JWT subject와 workspace ID를 직접 입력한다. 허용 목록·비밀 비노출·외부 viewer 제한은 강점이나 현업 사용자가 동료를 찾거나 데이터 소유자를 파악하기 어렵다. 사용자/그룹 검색과 초대, 연결 요청·승인 상태, 데이터셋 소유자·업무 설명·사용 보드 목록을 우선 제공하자. **노력 M~L, 위험 M:** 디렉터리 연동과 정책 일관성이 필요하다. 보드 ACL이 데이터셋 전체 권한 모델을 대신한다고 설명해서도 안 된다.

**성숙도 2.5/5.** 기준은 0=시각화 데모, 1=개인 분석, 2=공유·서버 저장, 3=갱신 가능한 신뢰 지표·반복 소비, 4=기업 거버넌스·운영 SLA 검증, 5=대규모 고객 운영 증거다. 구현상 2단계를 충분히 넘지만 3의 핵심 계약이 부족하다. `test_connectors.py`는 실제 SQLite/DuckDB와 모의 SQL 경로, `test_lake_connectors.py`는 실제 로컬 Iceberg/Delta 및 모의 원격 경로를 다룬다. 원격 DB 대다수와 실제 운영 계정 인수는 문서상 미검증이므로 지원 수를 운영 성숙도로 환산하지 않는다.

**아키텍처 입장:** 기본은 extract를 유지하고 예약 전체 갱신→워터마크 기반 incremental 순으로 발전시킨다. 모든 SQL에 live query를 기본화하면 현재의 안정적 스냅샷·ML 재현성과 원본 부하 통제가 흔들린다. 초/분 단위 요구가 명확한 일부 소스에 한해 live query를 선택적으로 제공하고 캐시 나이·timeout·동시성 예산을 드러내자. 변경/삭제 포착과 낮은 지연이 필수인 업무는 CDC를 별도 수집 계층에서 담당하고, Prism은 일관된 serving snapshot을 소비하는 편이 현실적이다. 가장 먼저 합의할 것은 커넥터 수가 아니라 업무별 최대 허용 지연과 실패 시 보고 행동이다.


---

## data

# 데이터 아키텍트 R1 — 88c6c90 독립 실사

판정: 현재 제품은 외부 테이블을 복제한 불변 Parquet 분석기다. SQL 연결 종류의 폭과 실시간 BI 성숙도를 구분해야 한다. Polars lazy scan은 Parquet의 열 선택·필터 최적화이며 원격 SQL pushdown이라는 증거가 아니다. 코드 수정과 benchmark 실행은 하지 않았다.

점수 기준은 공통으로 0=없음, 1=설계/초기 코드, 2=제한된 구현·모의 검증, 3=실제 소스 통합·장애 검증, 4=운영 SLO·관측·복구 검증, 5=복수 고객 환경에서 장기 검증이다. 아래는 각 역량의 현재 점수이며, 전체 점수는 평균의 정밀도를 가장하지 않고 2/5로 평가한다.

1. **P0: SQL 최신성 계약과 갱신 모드 부재 — 1/5.** `backend/app/connectors.py:104,195,433`은 허용 테이블의 `SELECT *`를 Parquet으로 복제한다. `imports.py:123`, `storage.py:107`은 신규 ID와 프로파일을 등록한다. 실행 중 쿼리 필터/집계를 원격 DB에 전달하는 direct query 경로는 없다. `cluster/scheduling.py:1`은 워크스페이스 공정 배차이지 정기 데이터 갱신이 아니다. 기본은 수동 또는 예약 전체 스냅샷, 데이터 기준시각과 마지막 성공시각 표시가 현실적이다. 초기 예약 간격은 지원 소스의 실제 복제·프로파일 시간과 부하 실측 후 정한다. 전체 복제 기본 한도는 1억 행/5GiB이지만 이는 처리 SLA가 아니다. 비용 중간, 구현 없이 준실시간을 약속할 위험 높음.

2. **P0: 원본 스냅샷 일관성을 커넥터별로 정의해야 함 — 2/5.** PostgreSQL은 read-only transaction과 단일 named cursor를 사용한다(`connectors.py:99-117`). 한 테이블 SELECT의 MVCC 결과와 서로 다른 시점에 가져온 여러 테이블의 일관성을 혼동하면 안 된다. 범용 SQLAlchemy 경로는 격리수준·read-only를 명시하지 않으며, JDBC readOnly는 드라이버 의존적이다. 반면 Iceberg는 snapshot ID를 고정하고 BigQuery는 time travel 조회를 쓴다(`lake_connectors.py:75,95`). 소스 공통 기준시각·트랜잭션 토큰은 등록 정의에 남지 않는다. 지원 매트릭스에 단일 테이블 일관성과 다중 테이블 일관성을 별도로 표시해야 한다. 비용 중간, 재무 join 시점 불일치 위험 높음.

3. **P0: 증분·삭제·CDC 계약 없음 — 0/5.** 소스 정의에 PK, 커밋 위치, watermark, tombstone 처리, 재동기화 정책이 없다. 현재 재가져오기는 전체 복제이며 기존 dataset 갱신이 아니다. 첫 증분 범위는 명시적 PK와 신뢰 가능한 수정시각을 제공하는 PostgreSQL 한 종류로 제한하자. `(updated_at, PK)` 경계, overlap 재조회와 중복 제거, 성공 publish 후 checkpoint 전진, 늦은 변경과 삭제 보완이 필요하다. 수정시각이 없는 테이블은 전체 갱신, 엄격한 삭제/초단위 최신성은 별도 CDC 수집기로 분리해야 한다. append-only라고 검증된 소스만 단순 추가를 허용한다. 비용 높음, 조용한 누락과 중복 위험 매우 높음.

4. **P1: 안정적 논리 ID와 버전별 파생 lineage 필요 — 2/5.** 현재 join/pivot은 부모 ID를 참조하는 재사용 정의이며 관계 중복 검증과 최대 50개 pivot 열 제한이 있다(`relational.py:11-53`). 불변 부모에서는 합리적이다. 새 import ID로는 기존 보드가 최신 버전을 자동 추적하지 못한다. 논리 dataset ID, 불변 version, 원자적 current-version 전환을 도입하고 한 보드 실행에 dependency manifest를 고정하자. pivot 값 집합을 자동 확장할지 고정할지도 계약이 필요하다. 캐시는 현재 dataset 정의를 해시한다(`cluster/cache.py:50-54`); 향후 부모만 갱신하면 자식 정의가 같아질 수 있으므로 전이적 버전을 포함해야 한다. 비용 높음, 부분 갱신·오래된 캐시 위험 높음.

5. **P1: 스키마·정밀도·의미 모델은 별도 제품 역량 — 1/5.** SQL schema probe와 결과 열 이름 비교는 있지만 drift 호환 정책은 없다(`connectors.py:192-198`). PostgreSQL NUMERIC과 SQLAlchemy Numeric을 float64로 변환한다(`connectors.py:66,80,145`); 금액·큰 정수 정밀도 손실을 허용하는 계약은 없다. Decimal 보존, 시간대·단위·grain, 승인된 측정값과 합계 가산성 규칙이 필요하다. 최초 범위는 명시적인 측정값 정의와 schema fingerprint, 호환 변경만 publish하는 정책이다. 범용 의미 모델 전체를 먼저 만들 필요는 없다. 비용 중간, 잘못된 합계가 정상처럼 보일 위험 높음.

검증 범위: `test_connectors.py`는 PostgreSQL mock batch, SQLite/DuckDB 실제 복제, 드라이버 초기화, 객체 allowlist를 구분한다. 원격 DB별 동시 변경·취소·삭제·schema drift·장시간 부하 통합 검증은 이 파일에서 확인되지 않았다. `test_cache_scheduling.py`에는 cache scope/정의변경/공정 dispatch 사례가 있지만 live 데이터 갱신 검증은 아니다.

실행 확인: 이번 라운드의 `pytest backend/tests/data/test_connectors.py -q`는 80초 이상 결과를 내지 않아 중단했다. 통과를 주장하지 않으며 위 테스트 설명은 테스트 코드의 검증 범위다. 기존 미추적 `backend/benchmarks/browser_render_benchmark.py`는 수정하지 않았다.


---

## operations

# Round 1 — 기업 SRE·보안 관점 (88c6c90)

판정: 업로드·불변 스냅샷 분석 서비스의 운영 기반은 상당히 구현되어 있다. 그러나 SQL 근실시간 BI의 기업 운영 준비가 되었다고 평가할 증거는 부족하다. 아래에서 ‘없음’은 검토한 구현에서 기능을 찾지 못했다는 뜻이며, ‘미검증’은 운영 환경에서 입증하지 않았다는 뜻이다. 이번 검토에서는 코드를 수정하거나 벤치마크를 실행하지 않았다.

1. **P0: 데이터 권한을 보드 권한과 구분해야 한다 — 위험 매우 큼, 비용 큼.** `cluster/auth.py:verify`는 서명·issuer·audience·만료와 workspace claim을 검증하며 임의 헤더를 신뢰하지 않는다. `cluster/sharing.py`에는 owner/editor/viewer, restricted 기본값, 회수와 쓰기의 잠금 직렬화가 있고 외부 수신자는 `shared_boards.py`의 별도 경로를 이용한다. 이는 실제 강점이다. 반면 `cluster/repository.py:dataset_row`의 데이터셋 접근 조건은 workspace와 공개 상태이며 subject별 데이터셋 ACL, 행 필터, 열 마스킹 정책은 찾지 못했다. 메타데이터 DB의 PostgreSQL RLS도 `cluster/db.py`에 없다. 따라서 같은 workspace의 보드 viewer를 원본 데이터 제한 사용자로 해석하면 안 된다. 소스에서 제한된 view와 계정을 제공하면 일부 완화되지만, 개인별 소스 정책을 스냅샷으로 자동 계승한다는 증거는 없다.

2. **P0: ‘스케줄링’은 갱신 스케줄러가 아니다 — 위험 큼, 비용 큼.** `connectors.py`와 `lake_connectors.py`는 허용된 테이블·객체를 Parquet 불변 스냅샷으로 가져온다. `cluster/scheduling.py`는 작업 공정 배분과 실행 슬롯 예약이며, 주기적 SQL refresh·증분 watermark·CDC·지연 데이터 처리 기능은 아니다. `docs/GOAL.md:156`도 실시간 동기화·CDC 부재를 명시한다. `cluster/cache.py`의 60초 TTL은 기존 스냅샷 결과 재사용 기간이고 원본 신선도 약속이 아니다. BI 화면에는 source watermark, 마지막 성공 갱신, stale 상태, freshness 목표가 필요하다. 그렇지 않으면 쿼리가 빨라도 오래된 수치가 정상처럼 보인다.

3. **P1: 소스 보호는 workspace 제한만으로 충분하지 않다 — 위험 큼, 비용 중간.** 허용 workspace·테이블, 스트리밍·행/바이트 제한, PostgreSQL read-only transaction·statement timeout이 존재한다(`connectors.py`). 메타데이터 풀은 프로세스당 기본 4개이며 timeout도 있다(`cluster/db.py`). 그러나 범용 SQL 경로는 `NullPool`로 요청마다 새 연결을 열고 여러 workspace가 같은 소스를 사용하면 소스별 총 연결·동시 실행 예산을 통제하지 않는다. 다른 DB의 read-only 보장은 실제 최소권한 계정에 의존한다. BI 자동 갱신을 추가하기 전에 connection/source 단위 semaphore, deadline, backoff+jitter, circuit breaker와 우선순위를 둬야 한다. 비용은 대기 시간 증가와 중앙 admission 상태 관리다.

4. **P1: 복구 설계는 존재하지만 운영 HA는 미검증이다 — 위험 큼, 비용 중간~큼.** outbox·lease heartbeat·attempt fencing·원자적 데이터 공개·지수 재시도는 `cluster/repository.py`, 공정 배분은 `scheduling.py`에 있다. cluster 테스트는 singleflight/취소/만료와 강제 종료 복구를 다룬다. Helm은 비루트·읽기 전용 rootfs·리소스 제한·API readiness와 2개 dispatcher를 제공한다. 다만 worker readiness는 ready 파일 존재 확인이며 dispatcher probe와 zone 배치·NetworkPolicy는 템플릿에서 찾지 못했다. `docs/cluster-validation.json`은 Kubernetes 실제 배포가 false라고 명시하고, `production-readiness.md`는 zone/DB/broker 장애 및 p95·실패율을 blocked로 남긴다. 기존 수치로 운영 SLO를 주장하면 안 된다.

5. **P1: 감사·키 수명주기의 빈틈 — 위험 큼, 비용 중간.** 작업 actor/history와 보드 revision은 있지만 권한 변경·공유 회수·데이터 접근·AI 모델 변경의 독립적인 불변 감사 이벤트 저장소는 찾지 못했다. AI registry는 personal/workspace 범위, 관리자 제한, Fernet 암호화, SSRF 방어를 제공한다(`ai_models.py`). 그러나 암호화 키 단순 교체는 기존 자격증명 복호화를 깨뜨린다. 모델 서명 키도 다중 키 검증/자동 재서명이 없다고 `docs/operations.md:94`가 명시한다. 모든 역할에 동일 `runtime.existingSecret`을 주입하는 Helm 구성은 최소권한 분리를 약화시킨다. role별 Secret/IAM, key ID 기반 점진 교체, 외부 감사 sink가 필요하다.

점수 기준: 0=부재, 1=설계/문서, 2=부분 구현, 3=통합 검증, 4=운영 부하·장애 검증, 5=지속 운영 증거. tenant 인증/보드 공유 **3**, dataset RLS/CLS **0**, 작업 복구 **3**, 근실시간 신선도 **0**, 소스 보호 **2**, 감사/키 수명주기 **2**, 실제 배포 준비 **2**. 종합은 단순 평균보다 P0 충족 여부로 판단한다.

가장 강한 권고: **권한·source admission·refresh 상태를 한곳에서 판정하는 데이터 실행 경계를 먼저 만들고, SQL pushdown 또는 증분 materialization을 그 뒤에 연결하라.** 이 경계는 policy version·사용자 scope·source watermark를 캐시 키와 실행 기록에 포함해야 한다. 읽기 모델을 유지하면 소스 보호와 재현성은 좋지만 저장·갱신 비용과 지연이 생긴다. live SQL은 신선도를 개선하지만 소스 장애·부하와 권한 위임 문제를 사용자 응답시간에 직접 전파한다. 따라서 전면 live 전환보다 source별 freshness 계약에 따른 혼합 경로를 권한다.


---

## analytics

# R1 독립 의견 — 통계·BI 신뢰성 / 88c6c90

판정: **고정 데이터 탐색·분석 워크스페이스는 3/5, 조직 공통 BI 및 near-real-time 의미 일관성은 1.5/5**. 평점은 0=부재, 1=개별 기능, 2=제약 있는 반복 사용, 3=검증된 서비스 범위, 4=조직 공통 계약·운영 관측, 5=다중 원천/시간/권한/재현성까지 운영 검증으로 정의한다. 현재 전체 2.5/5. 빠른 SQL 연결만으로 조직 BI 수준이 올라간다고 보기 어렵다.

1. **P0 공통 지표·차원 계약이 없다.** `backend/app/charts.py:26`의 집계는 sum/mean/count/median/min/max뿐이며, `frontend/src/Modeler.tsx`와 `backend/app/relational.py`는 join/pivot 데이터셋 구성이다. 재사용 가능한 매출·고객·전환율 정의, 단위/통화, distinct-count, 가중평균·ratio-of-sums, 반가산 잔액의 시간 집계 정책을 표현하지 않는다. 따라서 같은 매출이라는 제목도 차트별 열/집계 선택에 따라 달라진다. 강점은 join cardinality를 검사해 다대다 행 폭증을 명시적으로 허용하게 하는 것. 첫 범위는 지표 ID/버전/설명/단위/허용 차원/집계법을 가진 작은 semantic registry와 합성 데이터 합계 계약시험이다. **규모 L, 해석 오류 위험 높음; 의미 모델 1/5**.

2. **P0 live 전환의 시점 계약을 먼저 정해야 한다.** 현재 `backend/app/storage.py`의 immutable Parquet, `backend/app/models.py`의 입력 materialization·안정 행 ID, `backend/app/analysis_runs.py`의 재계산 없는 실행 복원은 좋은 기반이다. 그러나 `backend/app/sql_analysis.py:35` provenance는 definition 해시와 seed·일부 라이브러리 버전, `snapshot=True`만 기록한다. 현 extract에는 타당하지만 이를 live provider에도 그대로 적용하면 잘못된 보증이다. source revision/read timestamp, 추출 시작·완료 시각, 파생 lineage closure, 실행 SQL/지표 버전, freshness/오류 상태가 필요하다. 대시보드 위젯별 요청은 원자적 동일 시점 읽기를 보장하지 않는다. **규모 M~L, 재현성 위험 높음; snapshot 3.5/5, live 0.5/5**.

3. **P1 교차 필터는 같은 dataset ID에서만 작동하며 시간은 UTC 좌표 수준이다.** `frontend/src/Dashboard.tsx:166`는 datasetId 일치로 필터를 전달하고 저장 분석은 필터와 독립적이라고 명시한다. 잘못된 이름 기반 전파를 하지 않는 강점이 있으나, 고객/지역/달력의 공통 차원 매핑이 없어 원천/파생 데이터셋 간 의미 연동은 없다. `backend/app/charts.py:55`와 `sql_charts.py`는 UTC epoch 및 원시 timestamp 그룹을 지원하지만 업무 timezone별 day/week/month/fiscal calendar, grain, DST, 빈 기간 채우기, 비교기간 정의는 없다. `backend/tests/dashboard/test_temporal_charts.py`는 시간대·submillisecond 선택 정확도를 검증하지만 달력 의미를 검증하지는 않는다. **규모 L, 기간별 KPI 왜곡 위험 높음; 필터 2.5/5, 달력 1/5**.

4. **P1 평가·불확실성은 탐색 수준이다.** `backend/app/sql_analysis.py`는 reservoir seed=42, 정확/근사 사분위수 표시, Welch 및 충분통계량 OLS를 구현한다. `advanced_analysis.py`는 train-only 표준화와 무작위 분할의 시계열/그룹 한계를 명시해 데이터 누출을 경계한다. 그러나 chronological/group holdout, 효과크기·신뢰구간·다중검정 조정·예측구간은 없다. OLS hash 분할과 다른 회귀의 random split 때문에 엔진/경로 간 R²도 직접 비교하면 안 된다. 먼저 평가 split 정책과 evaluation ID를 결과에 구조화하고 시계열·반복 고객 데이터에서 누출 검증을 추가해야 한다. **규모 M~L, 예측 신뢰 과장 위험 중~높음; 통계·ML 3/5**.

5. **P1 품질·근사·AI 주장의 운영 계약이 부족하다.** `storage.profile_source`는 결측/유일값/범위를 제공하지만 freshness SLA, 유한값 비율, 키 유일성·참조무결성 지속 검사, 분포 drift 경보는 없다. `sql_charts.py`는 표시 200조합·산점도 5,000표본·근사 분위수를 알리지만 결과별 생략 질량/유효쌍 수/오차 정보는 제한적이다. `backend/app/agent.py:375`의 실제 aggregate만 주장·인과/유의성 날조 금지·필터 유지와 허용 도구 제한은 강점이다. 다만 프롬프트 규칙은 통계 검증 보증이 아니므로 AI 설명에도 metric revision/as-of/sample/검정 scope를 구조적으로 전달해야 한다. **규모 M, 잘못된 의사결정 위험 중; 품질 운영 1.5/5, AI 근거 통제 3.5/5**.

권고 경계: live는 제한된 SQL 원천의 조회·명시적 최신 KPI/차트·페이지 테이블로 시작하고 as-of/freshness/실패 상태를 노출한다. ML 학습·추론, 통계 검정, AI 분석 증거, 공유 보고서·내보내기는 버전된 extract에 고정한다. live 선택에서 분석으로 넘어갈 때 명시적 snapshot을 생성하고 그 필터까지 보존한다. 원천 간 join은 동일 시점 snapshot을 기본으로 한다.

증거: 회귀 작은 단위 변수 보존, NULL과 실제 '(결측)' 구분, 저장 실행 복원, 모델 입력/출력 행 정합성 테스트를 정적으로 확인했다(`test_review_regressions.py`, `test_models.py`). focused pytest 결과는 별도 보고한다. 기존 전체 baseline이나 chart-render benchmark 수치를 새 실행 결과로 주장하지 않는다. 코드·벤치마크 변경 없음.

실행 상태: 요청한 focused pytest는 제한 sandbox에서 출력 없이 정체되어 root 지시에 따라 자기 PID 104407만 종료했다. 따라서 새 pass/fail 증거는 없으며 위 테스트 언급은 테스트 코드 확인에 한정한다.


---

## performance

# R1 — 비용·성능을 먼저 의심하는 최소주의자

검토 기준은 `88c6c90`이며 코드 변경이나 벤치마크 재실행은 하지 않았다. 결론은 **대용량 스냅샷 BI의 기반은 설득력 있지만, SQL 준실시간 BI와 동시 사용자 SLA는 아직 입증되지 않았다**이다. 평가 척도는 0=없음, 1=계획/문서, 2=제한적 구현, 3=기능 및 작은 검증, 4=대표 부하 검증, 5=운영 SLO와 비용 실측이다. 현재 종합 평가는 **2.5/5**다.

1. **P0, SQL 신선도·원본 비용: 1/5.** `backend/app/connectors.py:83`의 PostgreSQL 경로와 `:165`의 공통 SQL 경로는 테이블 전체 `SELECT *`를 읽어 불변 Parquet로 저장한다. 스트리밍 배치와 행/바이트 한도는 메모리 폭주를 줄이는 장점이다. 그러나 워터마크, 삭제 처리, 변경 이력, 증분 병합, 재수집 스케줄이 없으며 `cluster/scheduling.py`는 작업 실행 공정성 장치이지 데이터 갱신 스케줄러가 아니다. 조회 캐시 TTL 60초는 원본 데이터 지연을 60초로 만들지 않는다. 5분마다 100GB를 다시 읽으면 단일 원본만 하루 28.8TB를 전송한다는 단순 비용식부터 제품 요구에 넣어야 한다. 기본값은 관리자 승인 테이블의 수동 스냅샷과 마지막 수집 시각 표시로 하고, 먼저 요구할 것은 데이터 최신성 목표·최대 원본 부하·삭제 의미다.

2. **P0, 대용량 성능 주장 범위: 2/5.** `docs/benchmarks/{duckdb,polars}-100000001.json`은 실제 1억+1행 Parquet를 처리하고 필터된 조인 차트를 2.834초/2.385초에 계산한 근거다. 하지만 파일은 약 108MB이며 반복 측정 1회, 파일시스템 캐시 미제거, 동시 사용자 없음이다. Polars RSS 963MiB는 DuckDB 230MiB의 약 4.2배이고 Polars 메모리 제한 미강제가 보고서에 명시되어 있다. `release-load.json`은 1,000행·동시성 12·36요청이 동일 작업 3개로 합쳐진 기능 검증이다. 서로 다른 필터의 1억행 동시 조회 성능으로 일반화하면 안 된다. 다음 검증은 실제 폭·카디널리티·압축률을 가진 데이터에서 캐시 적중/미적중, 1/10/50 사용자, 대시보드 전체 완료 p95 및 총 비용을 측정하는 한 가지 혼합 시나리오다.

3. **P1, 스캔 증폭·자원 격리: 2/5.** `polars_charts.py:35`의 일반 집계는 건수와 값을 같은 계획에서 계산하고 200개 결과만 반환하므로 좋다. 반면 `sql_charts.py:35`의 필터 건수 선조회, 히스토그램의 범위/빈도 별도 조회, 산점도 초벌 조회 후 전체 표본 추출, 박스플롯 다단계 조회는 한 위젯이 여러 스캔을 일으킨다. 결과 `LIMIT`는 입력 스캔이나 그룹 상태의 상한이 아니다. `polars_engine.py:13`은 streaming collect에 명시적 실행 시간·메모리 제한이 없으며 프로세스별 세마포어는 클러스터 전체 한도가 아니다. DuckDB에는 `engine.py:117`의 시간·메모리·임시 디스크 제한이 있다. 가장 작은 개선은 무거운 작업을 별도 제한 컨테이너에 두고 위젯별 스캔 수와 읽은 바이트를 계측하는 것이다. 반복되는 인기 집계만 나중에 물리화한다.

4. **P1, 캐시·큐·브라우저: 3/5.** `cluster/cache.py:38`은 워크스페이스·정의·엔진·필터 기반 키, 실행 중 단일화, 결과 크기/엔트리 제한을 제공한다. `cluster/scheduling.py:9`는 워크스페이스별 interactive/batch 실행량을 제한한다. `frontend/src/api.ts`는 브라우저 조회 4개 제한과 0.7→3초 폴링을 구현하며 `DatasetTable.tsx`는 뷰포트 요청을 지연·취소한다. 다만 폴링은 실행 상태 확인이고 SQL 최신성 갱신은 아니다. 단일화 보호 작업은 한 사용자가 떠나도 계속 실행되며 모든 구독자가 떠난 경우의 비용 회수는 별도다. 숨은 탭·오프스크린 위젯의 갱신 정지, 완료 결과 직접 반환, 동일 작업 폴링 합치기는 서버 푸시 도입보다 먼저 검토할 저비용 대안이다. `chart-render.json`의 5회 SwiftShader 측정은 네트워크/쿼리를 제외하므로 종단 지연 근거가 아니다.

5. **P2, AI 누적 비용: 3/5.** `backend/app/agent.py:382,435`에는 응답당 2,200 토큰, 6회 모델 루프, 도구 총 12회, 분석 작업 3개, 총 deadline이 있다. 무제한 자동 실행보다 훨씬 낫다. 그러나 이것은 요청당 상한이며 워크스페이스 일별 토큰·금액 예산과 사용자 동시성, 필터 변경에 따른 반복 분석 비용은 별개다. 기본은 명시적 AI 실행과 요청별 사용량 기록으로 충분하다. 자동 인사이트 갱신을 팔기 전에 일별 예산과 차단 기준을 구현해야 한다.

**최소 기본 아키텍처:** 기존 불변 Parquet + 한 엔진 + 작은 결과 캐시 + 제한된 interactive/batch 워커를 유지하고, 데이터 시점·조회 완료 시각·대기 상태를 구분해 보여준다. 비용 예측 가능성이 우선이면 제한이 있는 DuckDB를 기본 후보로 검증한다. 신선도 요구가 수분이면 기존 웨어하우스/읽기 복제본에 제한된 집계 SQL을 보내는 별도 모드를 우선 검토한다. 반복 전체 추출이 허용 예산을 넘고 삭제·수정 정확성까지 필요할 때만 CDC와 증분 물리화를 추가한다. 초 단위 운영 BI가 입증된 핵심 요구라면 별도 OLAP 저장소를 선택하되, 현재 단계에서 두 엔진·CDC·푸시를 동시에 기본값으로 만드는 것은 비용과 운영 범위를 불필요하게 키운다.
