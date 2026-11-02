# BI 제품 검토 · 라운드 3

기준 커밋 `88c6c90`. GPT-6.1-Sol Medium 5개 관점의 실제 라운드 기록. 각 라운드는 이전 라운드의 모든 의견을 읽고 진행했다(1라운드는 독립 검토). 점수는 검토 의견이며 제품 성능 측정치가 아니다.

## 중재 질문

# R3 아키텍처 선택·우선순위 협상
먼저 모든 *-r2.md 읽기. 중재자 잠정안 아래를 찬성/수정/반대하고 근거 적기.
A 공통기반: source binding + stable logical dataset + immutable dataset_version + published pointer; freshness source_as_of(알수없음허용)/last_success/next_due/lag/stale; refresh job scheduling, fenced atomic publish, source-wide admission, policy-versioned dependency-manifest cache key.
B 조회모드: 기존 extract/Polars기본 유지; 비용/시간예산통과 소스는 scheduled full refresh; 승인 view/읽기복제본에 typed SQL compiler+projection/filter/aggregation pushdown+limit/deadline+quota 조건부 Direct Query pilot 병행가능. 모델학습/통계고정결과는 snapshot/run-evidence 고정.
C 증분: PK+신뢰가능 change sequence와 delete semantics 있는 소스만; 시간watermark/overlap은 완전성 보증X, reconciliation필수. CDC는 외부수집+일관 serving snapshot, 전면기본X.
D 최소semantic: metric identity/version/formula/unit/grain/timezone/precision/null rules + joincardinality; scope baseline. 전면semantic기능은뒤로.
E pilot: 동질권한workspace/승인sourceview+dataset accessboundary+최소audit; 행열차등요구 있으면 RLS/CLS(or동등격리) 출시게이트.
F 쿼리 timeout60초는 freshness 목표아님. 가정 60초/5분/1시간 freshness 실험별 feature path decision tree, 숫자는 SLA약속X.

산출: 가장 먼저 구현할3개(종속순서), mode 결정표 조건3개, common score rubric 0absent/1design/2implemented/3integration tested/4representative load+failure validated/5production longitudinal 에 따른 본인관점 점수, 수용검사3개, 남길반대의견1개.350~450단어. /tmp/bi-review/{persona}-r3.md; 코드테스트금지.


---

## product

# 제품/UX · R3 아키텍처 협상

**잠정안 판단:** A~F를 조건부 찬성한다. A의 published pointer는 버전된 extract의 개념이며 Direct Query를 불변 dataset_version인 것처럼 포장하면 안 된다. live에는 실행별 result/evidence version을 두고 읽기 일관성 범위를 별도로 표시하자. B의 pilot 병행 가능은 좋지만 두 모드를 모두 제품화해야 첫 릴리스가 끝난다는 의미는 반대한다. C의 watermark 불완전성·reconciliation, D의 최소 지표 계약, E의 조건부 RLS/CLS 게이트, F의 실험 숫자와 SLA 구분에는 동의한다.

**먼저 구현할 세 가지, 종속순서:**

1. **사용 범위와 실행 계약:** 한 업무·소스·권한 집단을 정하고, 허용 지표/필터·단위/정밀도·grain/timezone, 목표 최신성, 소스 예산, 실패 시 행동을 설정한다. 수치가 미확정이면 기본 SLA를 발명하지 않는다. 사용자에게 모드 기술을 선택시키기보다 “고정 보고 / 열 때 갱신하는 보드”의 목적과 현재 지원 조건을 제시하고 관리자가 적격 경로를 승인하게 한다.
2. **실행·버전 경계:** source binding, extract의 논리 ID/불변 버전·원자적 승격, source admission·권한 재평가·감사, 전이적 manifest 캐시 키를 만든다. 그 후 승인된 한 소스에서 비용을 통과한 scheduled extract 또는 typed Direct Query 중 하나를 구현한다. publish 실패는 기존 버전을 유지하고 다음 주기의 중첩 실행을 막는다.
3. **소비 상태와 보고 고정:** 보드에서 원본 기준시각, 조회/반영 완료, 다음 예정, 실패·오래됨을 분리한다. last-good는 동일 지표·필터·권한 scope의 결과만 허용하고 현재 실패와 과거 기준시각을 함께 보여준다. 재시도 성공 전 초록색 ‘정상’으로 바꾸지 않는다. 고정 보고/PDF는 필터·위젯 결과·manifest를 고정하며 이후 갱신이 과거 보고를 바꾸지 않게 한다.

**모드 결정표 — 세 조건:**

| 조건 | 선택과 사용자 표현 |
|---|---|
| 전체 추출·검증·publish가 목표 간격과 소스 예산 안이며 재현/분석 필요 | 예약 extract, ‘마지막 반영본’; 학습·고정 통계는 이 경로 |
| 승인 view/복제본의 제한 집계가 권한·부하·복제지연 예산을 통과 | Direct pilot, ‘열 때 조회’; 동일시점 미보장 시 위젯별 시각 |
| 두 경로가 목표를 못 맞추고 변경/삭제 완전성 필요 | 외부 CDC serving 준비 후 재평가; 그전 해당 최신성 미지원 |

60초/5분/1시간은 이 표에 각각 대입할 실험 조건이다. 요청 timeout 60초나 캐시 TTL로 적격성을 대신 판정하지 않는다. 미확인 source_as_of는 ‘원본 기준시각 미확인’이며 측정 가능한 lag도 없으므로 최신성 충족을 확정할 수 없다.

**현재 점수:** 공통 rubric 0=부재/1=설계/2=구현/3=통합시험/4=대표 부하·장애 검증/5=장기운영을 적용한다. 제품 여정 3, 인증 보고 공유 3, SQL 자동갱신·freshness 여정 0, 업무 지표 재사용 0이다. 제품 종합 **2/5**로 조정한다. R1의 2.5와 차이는 새 발견보다 공통 척도와 기업 BI 핵심 게이트 적용의 결과다. 문서의 기존 통합검증을 활용한 평가이며 이번 실행 결과는 없다.

**수용검사 세 가지:** ① 갱신 실패/지연 때 이전 성공값·이전 기준시각·실패 사유가 동시에 보이고 성공 승격 후에만 함께 바뀐다. ② 필터 변경이나 권한 회수 후 이전 scope의 last-good·캐시·내보내기를 재사용하지 않는다. ③ 동적 보드 갱신 뒤에도 기존 고정 보고의 값·시점·필터는 유지되고 혼합 시점 위젯은 명시된다.

**남길 반대:** stale fallback을 모든 보고의 기본값으로 강제하지 말자. 운영 추세 조회에는 유용하지만 결제·마감 승인에는 오래된 값으로 진행하는 것이 더 위험하다. 소유자가 ‘경고하며 마지막 성공값 보기 / 값 숨김·실행 차단’을 업무 계약으로 선택하고 소비자는 그 결정을 알아야 한다.


---

## data

# 데이터 아키텍트 R3 — 합의안과 publish 계약

**A 찬성, 의미 수정:** stable dataset은 논리 이름이고 version만 실제 입력이다. 최소 manifest에는 source binding revision, 불변 object/version 식별자, schema fingerprint, source revision/관측시각과 일관성 범위, dependency versions, 지표·policy version, 실행 scope, 생성 attempt를 넣는다. `source_as_of`가 미확인이면 lag도 미확인이다. next_due는 예약에만 존재한다. stale 판단에는 원본 지연과 마지막 성공 경과를 별도 사유로 남긴다. 캐시에는 해시뿐 아니라 해시 대상 manifest를 보존해야 설명할 수 있다.

**B 찬성, direct 의미 수정:** Polars와 현재 extract 기본을 유지한다. direct 실행은 영구적인 dataset snapshot으로 가장하지 않고 source/semantic revision을 참조하는 실행 계약과 불변 result evidence를 생성한다. query limit는 반환량만 제한한다. 승인 view, typed compiler, 실행계획과 source admission을 함께 요구한다. direct pilot을 전체 예약 갱신 완성 이후로 미룰 이유는 없다.

**C 찬성, 순서의 함정 추가:** 단조 증가 ID도 transaction 커밋 순서를 보장하지 않는다. ID나 updated_at을 먼저 받은 장기 transaction이 checkpoint 뒤에 커밋하면 영구 누락될 수 있다. 신뢰 가능한 sequence는 commit-ordered log 위치 또는 소스가 제공하는 안정된 변경 커서여야 한다. overlap은 알려진 지연 상한 내에서만 완전성 보조책이다. 삭제 event/tombstone이 없으면 주기적 PK 대조나 전체 재수집을 명시한다.

**D·E 찬성:** 최소 지표 계약과 동일 권한 집단 pilot에 동의한다. precision/null/timezone은 표현 형식이 아니라 계산 계약이다. 정책 버전을 manifest에 기록하는 것만으로 회수가 되지는 않는다. 현재 접근 판정을 query·export·AI·artifact 열기에 공통 적용한다.

**F 찬성:** 60초·5분·1시간은 실험 조건이다. refresh 완료시간뿐 아니라 소스 watermark 지연, 큐 대기, publish, 캐시 재사용까지 관측한다. 모르는 시간을 0으로 계산하지 않는다.

**첫 구현 3개, 종속순서:** ① dataset/source 접근 경계·최소 감사·source admission과 source capability 계약. ② stable dataset/version/manifest 및 schema·정밀도 검증, fenced publish와 기존 참조 호환. ③ 한 소스에서 비용에 맞는 예약 extract 또는 direct 집계 pilot, dependency refresh와 freshness UI. ②의 publish는 blob·검증 완료 후 metadata transaction의 expected-parent-version 비교와 fence 확인으로 수행한다. 실패·취소 attempt는 current pointer를 바꾸지 않는다.

**모드 결정표:**

| 조건 | 선택 |
|---|---|
| 복제+검증+프로파일이 허용 지연·원본 예산 이내 | 예약 전체 extract |
| 제한 지표를 승인 view에서 효율적으로 계산, 복제지연·동시성 예산 검증 | direct pilot |
| 수정/삭제 정확성과 짧은 지연 필요, 위 두 경로 불충족 | 외부 CDC serving snapshot; 없으면 요구 미지원 |

**수용검사 3개:** ① 두 refresh가 역순 완료해도 오래된 attempt가 승격되지 않으며, publish 중 장애 후 전부 이전 또는 전부 새 manifest로 읽힌다. ② DAG의 부모가 중간 갱신되어도 join/pivot은 고정 dependency versions만 사용한다. 모든 파생 검증 완료 후 보드 manifest를 전환하고 실패하면 이전 보드 상태를 유지한다. ③ 늦은 커밋·삭제·schema 변경을 주입하여 누락 검출/대조 복구를 확인하고 checkpoint와 공개 버전이 불일치하지 않는다.

**현재 점수:** 공통 rubric 0부재/1설계/2구현/3통합/4대표부하·장애/5장기운영에서 immutable extract·파생정의 2, refresh/version orchestration 0, direct 0, 증분/CDC 0, 최신성 관측 0이다. 새 검증 없이 상향하지 않는다.

**남길 반대:** manifest에 버전이 고정되어도 서로 다른 소스의 동일 시점을 보장하지 않는다. 공통 snapshot token 또는 명시적 시간 정합 계약이 없으면 다중 원천은 ‘일관 입력 버전’까지만 보증해야 한다. 토론만 수행.


---

## operations

# R3 — 운영 경계와 pilot 인수 협상

**잠정안 A~F에 조건부 찬성한다.** A의 ‘공통기반’을 모두 완성한 뒤에야 첫 쿼리를 허용하는 대형 프로젝트로 해석하면 반대한다. 첫 소스·한 권한 집단·한 업무 보드에 필요한 계약을 얇게 관통시켜 검증하고 확장해야 한다. B의 두 경로를 동시에 개발할 필요도 없다. 기존 Polars/extract는 유지하되 대상 소스의 예산을 평가해 scheduled extract 또는 제한 direct 한 경로를 먼저 인수한다. C의 수정시각/overlap 비완전성, D의 범위별 의미 계약, E의 동질 권한 pilot, F의 숫자와 SLA 구분에는 동의한다.

**먼저 구현할 세 가지 — 종속 순서:**

1. **source binding과 권한 실행 경계.** source ID·관리자·허용 view/열·최소권한 계정·dataset 허용 집단·policy version·지원 지표를 등록한다. query/table/export/AI/공유/파생 경로를 같은 판정에 연결한다. source 전체 동시 연결·실행 예산을 workspace별 슬롯과 별도로 강제하고, 대기열·deadline·취소·실패율·스캔 비용을 관측한다. ACL 변경과 접근·내보내기·공유 사건을 자격증명/원문 행 없이 독립 audit sink에 기록한다.
2. **버전·시점·캐시 계약.** extract는 logical dataset/version/published pointer와 fenced publish를 적용한다. direct는 변경 가능한 원본을 불변 dataset version이라고 부르지 말고 query evidence revision을 남긴다. cache lookup 전 권한을 재평가하고, 키에는 tenant·effective scope·policy/metric/schema version·필터·dependency manifest를 넣는다. 캐시된 이전 결과도 회수된 권한으로 반환하지 않는다. source watermark 미확인과 last_success를 구분하고 stale fallback은 현재 권한으로만 허용한다.
3. **선택 모드의 수직 pilot.** 위 계약 위에 refresh scheduler 또는 typed direct compiler 한 경로를 붙인다. 재시도·중복·소스 장애·정책 회수·partial publish를 포함해 인수한다. 예약 extract는 중첩 실행을 방지하고, direct는 projection/filter/aggregation의 허용 연산만 생성한다. TTL과 쿼리 timeout을 freshness라고 표시하지 않는다.

| 모드 | 결정 조건 |
| --- | --- |
| 예약 전체 extract | 추출+프로파일+publish가 가정한 최신성 구간과 source I/O·연결·저장 예산 안에 들어가고 필요한 일관성 범위를 제공 |
| 제한 direct | 승인 view/분석 원천, 제한 집계·필터, replica lag 관측, source-wide quota·deadline·취소·결과 상한을 검증 |
| 외부 CDC serving snapshot | 변경·삭제 완전성과 짧은 지연이 필요하고 앞 두 경로가 예산/정확성을 못 맞춤; 커밋 위치·재동기화·reconciliation 인수 전 판매 제외 |

**공통 척도 적용:** 0 부재/1 설계/2 구현/3 통합검증/4 대표 부하+장애검증/5 장기운영 증거. 현 tenant 인증·보드 공유 **3**, 데이터 권한 세분화 **0**, 작업 lease/fencing **3**, source-wide admission **0**, freshness 갱신 **0**, 감사·키 수명주기 **2**, 실제 운영 HA **1**이다. 기록은 조회한 코드·기존 문서 증거 기준이며 새 시험 결과가 아니다. 앞 라운드 운영준비 2와 차이는 배포 템플릿이 아닌 실제 HA 증거만 좁혀 평가한 데 있다.

**수용검사 세 가지:** (1) 사용자 회수와 query/cache/export/AI/공유 접근을 경합시켜 새 권한 판정 이후의 비인가 결과 반환이 없고 audit 상관관계가 남는다. 이미 내려받은 파일 회수까지 보장하지 않는다. (2) 복수 workspace가 같은 source를 포화시켜도 총 예산을 넘지 않고 timeout/취소 이후 source 작업이 정리되며 retry storm이 없다. (3) 갱신 중 worker 강제종료·DB/broker 장애 후 이전 성공 version과 ACL을 유지하고 오래된 attempt가 pointer를 승격하지 못하며 UI가 stale/unknown을 정확히 표시한다.

**남길 반대:** 최소 audit를 단순 애플리케이션 로그 출력으로 충족했다고 인정하지 않는다. actor·대상·effective policy·허용/거부·시각·request/job correlation과 접근 제한·보존·전송 실패 처리까지 정해야 제한 pilot의 사고 조사와 회수 입증이 가능하다. 범용 RLS/CLS는 동질 권한 pilot에 필수가 아니지만 동질성 검증은 문구가 아니라 인수 조건이다. 코드·시험 실행 없음.


---

## analytics

# R3 — 통계·BI 신뢰성 아키텍처 협상

A~F에 조건부 찬성한다. 전원이 전체 extract·direct를 일률 선행하지 않기로 수렴한 것은 타당하다. D의 최소 semantic은 registry 제품 전체가 아니라 첫 승인 보드의 실행 계약이다. 지표의 식/버전·단위·precision·NULL·grain·timezone·필터 scope에 허용 집계/차원과 exact/approximate 상태를 더한다. join이 없으면 cardinality 설계를 강제하지 않고, 일/월 KPI가 없으면 회계 달력 전체를 강제하지 않는다. 금융 지표는 ingest→집계→전송까지 Decimal 보존과 반올림 정책을 입증해야 하며, 해당 경로가 없으면 금융 용도와 자료형을 차단한다. 일반 건수 pilot까지 차단할 필요는 없다.

**먼저 구현할 세 가지, 종속순서:**

1. **실행 의미·권한 계약:** 승인 source binding, dataset 접근 판정, 지표/스키마/정밀도/시간 계약, source별 admission과 최소 감사. scope/version을 이후 캐시·evidence가 공통으로 참조하게 한다.
2. **시점·불변 evidence:** stable logical ID와 immutable version, extract의 fenced publish/이전 버전 보존, 의존 manifest와 live 결과 evidence ID를 구현한다. source_as_of·query_start/end·last_success를 구분하고, source_as_of 미확인은 lag도 미확인으로 둔다. 원본 시각을 모르는 successful query로 freshness 목표를 충족했다고 판정하지 않는다.
3. **한 소스의 조건부 갱신/조회 경로:** 아래 결정표로 scheduled full 또는 typed direct pilot을 선택한다. UI·AI·공유는 같은 evidence의 지표/필터/정책/시점과 오류 상태를 소비한다. 기존 엔진 유지에 동의하며 이 단계에서 교체를 섞지 않는다.

| 선택 조건 | 경로 | 보증 범위 |
|---|---|---|
| 전체 추출·프로파일·publish가 허용 지연/원본 예산 안이고 고정 분석이 필요 | scheduled full extract | manifest가 가리키는 결과 재현; 소스 일관성은 별도 표시 |
| 승인 view/복제본에서 제한 집계가 예산 안이고 query 형태·권한·취소를 통제 | typed direct pilot | 관측한 결과와 evidence 재표시; 원본 재질의 동일 결과는 미보증 |
| 수정/삭제 완전성과 짧은 지연이 필요하고 full/direct가 부적합 | 검증된 change sequence+reconciliation 또는 외부 CDC serving | 보장 가능한 변경·삭제·지연 범위를 명시; 조건 부족이면 미지원 |

**현재 점수:** 공통 척도 0=부재, 1=설계, 2=구현, 3=통합검증, 4=대표부하+장애, 5=장기운영을 적용한다. 고정 분석 provenance·모델 snapshot·필터 정확성은 3, 공통 metric 계약과 업무 달력은 0, live 시점/evidence는 0이다. 전체 신뢰 역량은 2/5로 본다. A~F는 설계 제안이므로 구현 점수에 합산하지 않는다. 기존 테스트는 통합 범위까지 인정하고 운영 부하 근거로 확장하지 않는다.

**수용검사 세 가지:** 첫째, NULL/중복 join/가중 ratio/Decimal 경계값/timezone·DST를 포함한 승인 metric fixture가 source SQL과 serving 결과에 같은 scope로 일치하고 미지원 변환을 거부한다. 둘째, 원본 변경·publish 실패·stale 상태에서도 저장 보고와 AI 설명의 evidence ID/필터/정책/시점이 유지되며 unknown as-of가 최신 보증으로 바뀌지 않는다. 셋째, 동시 live 위젯에 다른 source 관측시각을 주어 혼합 시점을 표시하고, 권한 회수 후 query/export/AI/shared 경로와 캐시가 동일하게 차단되는지 검증한다.

**남길 반대:** 데이터 R2의 ‘재현 보고서는 버전된 extract가 필요’를 전체 원본 추출 의무로 해석하는 데 반대한다. bounded aggregate·차트/표 결과와 실행 manifest를 불변 보관하면 그 보고/AI 문장의 재표시는 가능하다. 이를 원본 SQL 재실행 재현성으로 부르지는 않는다. ML/관측값 기반 검정은 별도 입력 snapshot이 필요하다. 원본 시점 미확인 evidence는 관측 증거로 공유할 수 있지만 지정 freshness/동일시점 재무 보고 인증에는 사용할 수 없다. 코드·테스트 실행 없음.


---

## performance

# R3 — 조건부 모드와 비용 예산에 합의

**잠정안 판정:** A·C·D·E·F에 찬성한다. B는 “pilot 병행 가능”을 두 경로의 동시 구현 의무로 해석하지 않는 조건으로 찬성한다. 현재 extract/Polars 기본은 유지하되 실제 업무 하나에서 비용과 일관성 요구를 확인하고 한 경로를 선택한다. source-wide admission은 workspace별 제한과 별개이며, 여러 workspace가 같은 데이터베이스를 이용할 때 합산되어야 한다. direct 결과 캐시는 dataset version만으로 신선도를 설명할 수 없으므로 source observation·정책·지표·질의 scope를 별도로 기록해야 한다.

**먼저 구현할 세 작업과 종속순서:**

1. 실행 계약과 계측 경계를 만든다. 승인 source/view·접근 scope·최소 감사, 지표 precision/null/grain/timezone, 소스별 연결/동시성/읽은 바이트/요금·deadline 예산을 정의한다. 거부 결정은 비싼 연결·스캔·AI 실행 이전에 내려야 한다. 모든 downstream 비용 비교는 이 계측이 있어야 가능하다.
2. 논리 dataset·불변 version·dependency manifest와 fenced atomic publish를 구현한다. 캐시 키에 전이적 버전과 policy version을 포함하고 source_as_of가 미확인일 수 있음을 보존한다. 성공·실패·stale·마지막 성공·실제 관측 가능한 지연을 구분한다. 오래된 작업 완료가 최신 포인터를 되돌리지 못해야 한다.
3. 위 계약에 맞는 한 갱신 경로를 선택한다. 추출이면 예약 중복 억제·원본 예산·검증 후 승격을 추가한다. direct면 typed compiler·허용 집계/필터·조회량 제한·취소를 추가한다. 모델과 통계 결과는 버전 입력에 고정하고, AI에는 bounded 결과 evidence를 고정한다.

**모드 결정표 — 아래 세 조건을 함께 적용한다.**

| 모드 | 시간·변경 조건 | 원본·비용 조건 | 일관성·권한 조건 |
|---|---|---|---|
| 예약 전체 extract | 복제+프로파일+검증+publish가 선택한 지연 시나리오 안에 종료 | 추출 주기당 스캔·전송·중복 저장이 예산 이내 | 승인 view를 동일 권한 workspace에 고정하고 버전별 보고 가능 |
| 제한 direct | 관측 가능한 원본/복제 지연과 조회 지연이 목표에 부합 | 제한 집계의 동시 사용자별 총 스캔·요금이 예산 이내 | 단일 승인 원천, 허용 SQL, 권한 재검사; 위젯별 시점 차이 허용 |
| 외부 CDC serving | 작은 변경량·엄격한 변경/삭제 요구로 전체 추출이 부적합 | 수집·재동기화·보관 운영비까지 감당 | PK/change sequence/delete semantics와 원자적 serving publish·대조 가능 |

**검증 계획과 수용검사 세 개:** 첫째, 실제 폭·카디널리티·압축률·분포를 가진 1억행 자료에서 동일 결과 parity를 먼저 확인한다. 캐시 적중/미적중, 서로 다른 필터, 여러 위젯과 1/10/50 동시 사용자를 나누어 반복 측정하고 p95·peak RSS·spill·스캔 바이트·원본 CPU·전체 보드 완료·비용을 함께 보고한다. 60초/5분/1시간은 freshness 비교 시나리오이며 query timeout이나 SLA가 아니다. 둘째, 소스 예산 초과 시 추가 실행을 차단하고 지연·취소·연결 실패 시 재시도 폭주 없이 마지막 성공값/실패 상태를 표시한다. 셋째, refresh 중 worker 종료·중복 완료·정책 변경을 주입했을 때 불완전 버전 미공개, 최신 포인터 보존, stale 캐시 재사용 거부와 접근 차단을 확인한다.

**현재 점수:** 공통 척도 0 부재/1 설계/2 구현/3 통합시험/4 대표 부하·장애 검증/5 장기 운영을 적용하면, 결과 캐시·공정 배차는 3, 소스별 총량 통제는 1, 최신성 갱신은 0, 대용량 단일 실행은 2, 대표 동시 부하는 1이다. 종합은 **2/5**이며 낮춘 이유는 평가 대상을 준실시간 비용·용량 보장으로 명확히 했기 때문이다. 이번 토론의 합의는 구현 점수를 올리지 않는다.

**남길 반대:** 변경 데이터가 적다는 이유만으로 CDC를 권하지 않는다. 기존 분석용 원천에서 승인 집계로 충족되면 그것이 더 작다. CDC는 완전성·삭제·복구 운영 부담까지 비교한 뒤 선택한다. 코드·테스트·벤치마크 실행 없음.
