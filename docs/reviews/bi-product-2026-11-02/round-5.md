# BI 제품 검토 · 라운드 5

기준 커밋 `88c6c90`. GPT-6.1-Sol Medium 5개 관점의 토론 기록. 각 참여자는 직전 라운드의 5개 의견을 모두 읽고 응답했다.

## 중재 질문

# R5 최종 합의·소수의견·로드맵
모든 *-r4.md 읽고 최종표결. 합의후보:
P0 먼저 지원범위/정책·최소metric contract·freshness(unknown정직표시)·canonical source admission+deadline+durable audit. stable logical dataset, immutable extract version 및 direct evidence revision 분리, fencedpublish/refresh scheduler, transitive dependency+policy/metric/filter/generation cache/result manifest.
Pilot한개수직경로: 재추출이 예산·지연목표충족하면 scheduledextract, 그렇지않고 승인DB/뷰·실행계획·원본예산충족하면 제한direct. 기존Polars/extract 기본은유지, 엔진교체/2경로동시개발의무X.
Incremental은검증된keys/change/delete semantics와reconciliation; CDC는외부수집+durable staging/serving checkpoints분리, exactlyonce근거없이주장금지.
동적board vs 고정report 구분; live분석/AI는bounded immutable aggregate evidence 가능, ML원본학습재현엔input snapshot필요. 글로벌같은시점은 source지원없으면미보증.
제한pilot는 동질workspace+sourceview; 개인별행열요구시RLS/CLS/동등물리격리 출시게이트. 회수/타scope/금융precision실패/unknownfreshness에대한처리명시. 전달완료파일/LLM에전송된바이트 회수보증X.
P1 최소semantic확장/공통dimension 필터/calendar, 품질/lineage/schema drift, 저장뷰/drillthrough, 관리·감사·예산. P2 구독/경보/페이지리포트, 고급semantic/모델평가·CI/CD/lifecycle. 우선순위는실제파일럿업무에따라일부승격.

산출(250~350단어): 1 승인/조건부승인/반대 표결과조건 2 최종필수3개 3 첫수직pilot acceptance 3개 4 남기는소수의견/미확정사용자정보(없으면없음) 5 5라운드동안 본인입장변화. /tmp/bi-review/{persona}-r5.md. 실제SLA/납기 약속금지. 구현/테스트없음.


---

## product

# 제품/UX · R5 최종표결

**표결: 조건부 승인.** 합의후보의 공통 계약→불변 버전/evidence→한 소스의 수직 pilot에 찬성한다. 이는 현재 제품의 기업 준실시간 운영 승인과 다르다. 선택 경로의 실제 통합·대표 부하·실패 인수를 통과하고 업무 소유자가 지원 범위와 실패 행동을 승인해야 한다. 기존 Polars/extract는 유지하며 scheduled extract와 Direct Query를 동시에 개발할 의무는 없다.

**최종 필수 우선순위 세 가지:**

1. **업무·권한·지표 계약:** 한 업무의 허용 사용자/데이터·지표·단위/precision·grain/timezone·실패 시 행동을 고정한다. 개인별 행열 권한이 필요하면 RLS/CLS 또는 동등 격리를 먼저 충족한다. source admission·deadline·내구성 감사는 실행 경계의 필수다.
2. **갱신과 결과의 식별:** source binding, extract의 stable ID/immutable version/fenced publish, direct의 별도 evidence revision, 필터·지표·정책·dependency·요청 세대를 함께 관리한다. 전체 재추출이 예산을 통과하면 예약 extract, 그렇지 않고 승인 원천의 제한 집계가 통과하면 direct pilot을 선택한다. 조건이 안 되면 해당 최신성 요구는 미지원이다.
3. **신뢰 가능한 소비:** 원본 기준시각·반영/조회 완료·실패·대기·unknown을 분리한다. 동일 scope의 last-good만 현재 권한으로 허용하고 업무별 차단을 제공한다. 동적 보드는 열 때 재조회될 수 있고 고정 보고는 당시 결과/evidence를 보존한다. 글로벌 동일시점이나 원본 재실행 동일 결과를 자동 보증하지 않는다.

**첫 pilot 수용검사 세 가지:**

① 10개 위젯 중 4개 완료 시 필터 변경·갱신·권한 회수를 경합시켜, 이전 요청 응답·캐시·AI·내보내기가 새 scope에 붙지 않고 정의한 권한 판정 경계 이후 새 비인가 제공이 없음을 확인한다. 이미 전달된 파일/LLM 바이트의 회수는 제외한다.

② timeout·미관측 replica lag·source 예산 포화를 주입한다. unknown을 녹색 최신으로 표시하지 않고 fallback의 과거 시각/실패를 유지하며 마감 업무는 차단한다. source 총량과 제한 재시도가 실제로 집행되어야 한다.

③ Decimal/DST/fanout/신규 pivot을 주입하여 미승인 의미 변경의 정상 승격을 거부하고 이전 허용 버전을 유지한다. 완료된 고정 보고는 값·필터·manifest가 유지되며 재열기 접근권한은 재평가한다.

**소수의견·미확정 정보:** 보편적인 last-good 기본값에는 계속 반대한다. 권한 불명/회수는 사용자가 표시 허용을 선택할 수 없다. 구독·경보는 P2가 타당하지만 첫 업무의 주된 가치가 정기 보고라면 승격할 수 있다. 아직 실제 업무, 허용 최신성·동시 사용자·소스 부하/비용·읽기 복제본·수정/삭제·권한 차등·금융/시간 의미·정기 배포 요구가 미확정이다. 60초/5분/1시간은 실험값이며 SLA나 납기가 아니다.

**입장 변화:** R1의 예약 전체→증분 일률 순서를 철회하고 소스 조건부 경로를 수용했다. 전체 semantic 플랫폼보다 승인된 최소 지표 계약을 앞세웠다. last-good를 편의 기능에서 현재 권한·scope·업무 실패 정책의 일부로 강화했다. 공통 척도 기준 현재 제품 BI 성숙도는 **2/5**, 논의된 설계는 구현 점수에 더하지 않는다. 코드 변경·시험 실행 없이 다섯 라운드 토론을 종료한다.


---

## data

# 데이터 아키텍트 R5 — 최종 표결

**조건부 승인.** 후보안의 한 소스·한 업무·한 권한 집단 수직 pilot에 동의한다. 단, P1의 ‘schema drift·품질’을 전부 후순위로 읽으면 반대한다. 제공 지표의 Decimal·시간대·단위·grain·join cardinality·pivot domain assertion은 P0 publish 게이트다. 범용 drift 탐지와 자동 복구만 뒤로 둔다. direct를 선택한 pilot에는 extract refresh scheduler 완성을 요구하지 않는다. 현재 구현의 출시 승인이나 SLA 인증을 뜻하지 않는다.

**최종 필수 3개:**

1. 승인 source/view·canonical source admission·dataset 접근·현재 권한 판정·내구성 감사와 최소 metric 계약을 한 실행 경계에 연결한다. last-good는 현재 허용된 동일 지표/필터/scope에 한하며 금융 마감의 차단 정책과 unknown 처리도 명시한다.
2. stable logical ID와 immutable extract version, direct result evidence revision을 구분한다. 전이적 dependency·semantic·policy·filter·실행 세대를 manifest로 보존하고 fenced atomic publish를 적용한다. 입력 버전 고정, 결과 재표시, 원본 재실행 재현성, 글로벌 동일시점은 서로 다른 보증이다.
3. 복제·검증·프로파일·publish 비용이 허용 범위면 scheduled extract, 승인된 집계 계획과 원천 예산을 만족하면 제한 direct 중 하나만 인수한다. 증분은 commit-ordered 변경 위치·삭제·대조·복구가 검증된 범위에 한한다. 시간 watermark+overlap의 완전성, exactly-once를 근거 없이 주장하지 않는다.

**첫 pilot 수용검사 3개:**

1. 실제 폭·카디널리티·변경률·동시 필터를 가진 데이터에서 선택 경로의 source 부하·완료시간·실패·비용을 반복 측정한다. replica lag 미관측은 unknown으로 남기고 자동 최신성 충족 판정을 거부한다.
2. refresh 역순 완료·worker crash·부모 승격·4/10 위젯 완료 후 필터 변경/회수를 경합시켜, 이전 세대·타scope·미승인 버전이 cache/AI/export에 붙지 않음을 확인한다. checkpoint를 쓰는 모드라면 durable staging ack와 serving checkpoint/pointer의 복구·멱등 재처리까지 검증한다.
3. Decimal 경계·DST·fanout·신규 pivot 값과 의미 변경을 주입하여 승인된 정확 계산 또는 명시적 거부만 발생하고, 실패가 기존 승인 버전을 정상 최신값으로 위장하지 않는지 확인한다.

**남기는 의견과 미확정 정보:** 범용 글로벌 snapshot 주장은 계속 반대하며 후보안이 이를 제외했으므로 추가 blocker는 없다. 사용자 업무, 소스/복제본, 허용 지연, 다중 원천 정합 요구, 삭제 완전성, 개인정보 집단, 금액 정밀도, 원천 부하·저장 예산은 미확정이다. 확정 전 납기·지원 규모·SLA를 약속할 수 없다.

**입장 변화:** R1의 예약 전체 extract 우선을 현재 기본 유지로 좁혔고, 비용이 맞는 direct pilot 선행을 수용했다. 분석 증거에는 전체 원본 extract가 필요하다는 입장을 철회하고 bounded immutable evidence를 인정했다. 전 라운드에서 유지한 것은 늦은 커밋/삭제 정확성, 원자적 버전 공개, 시점 보증의 정직한 구분이다. R2~R5는 토론만 수행했으며 새 구현·시험 증거가 아니다.


---

## operations

# R5 — 운영·보안 최종표결

**표결: 조건부 승인.** 한 업무·한 소스·한 권한 집단의 수직 pilot으로 한정하고, 정책·원본 admission·내구성 감사는 P0 출시 게이트로 유지한다. 로드맵의 P1 ‘관리·감사·예산’은 관리자 편의·검색·리포팅 확장을 뜻해야 하며 기본 접근 감사나 source 실행 상한을 뒤로 미루는 의미라면 반대한다. 합의는 구현 완료나 운영 승인 증거가 아니다.

**최종 필수 세 가지:**

1. **현재 권한의 일관된 집행.** 동질 workspace와 승인 view를 실제로 강제하고 query/cache/table/AI/export/shared/artifact 모두 동일 정책을 적용한다. policy version·effective scope·실행 generation·metric/filter/dependency/evidence를 보존한다. 회수는 결과 공개·AI 전송·다운로드 발급 경계에서 다시 판정한다. 개인별 행·열 차등이 필요하면 RLS/CLS 또는 동등 격리가 선행한다.
2. **canonical source 보호.** 여러 alias·workspace의 동일 DB 자원을 한 예산으로 묶는다. 연결·실행 동시성은 사전 예약하고 deadline·취소 확인·bounded retry+jitter·회로 차단·중복 refresh 억제를 제공한다. 스캔 바이트·요금은 가능한 소스에서 예약하고 실제 사용을 정산하며, 사후 관측치를 완전한 사전 하드 상한이라고 주장하지 않는다. admission 장애는 신규 실행 거부다.
3. **복구와 감사의 내구성.** extract는 검증된 version만 fenced publish하고 direct는 불변 result evidence를 남긴다. 접근/권한 변경 감사는 내구 outbox에 기록하고 독립 sink로 전달한다. 정책 미확인 또는 감사 기록 불능·보관 한도 초과 시 새 민감 데이터 제공을 차단한다. 운영 Secret 분리·키 escrow·복원 절차와 stale/unknown 처리까지 인수한다.

**첫 pilot 수용증거 세 가지:** ① 권한 회수·역순 응답·부분 위젯 완료를 경합시켜 cache/AI/export/공유의 비인가 새 반환이 없다는 trace와 감사 상관관계. 이미 전달한 바이트는 회수 보증 대상에서 제외한다. ② 여러 workspace·중복 alias·timeout·취소 불확정·admission 장애를 주입한 source 전체 실행 상한과 잔존 SQL 정리, 폭주 없는 재시도 측정. ③ publish 중 worker/DB/broker 장애와 감사 sink·정책 저장소 장애/복원을 주입해 이전 승인 version 보존, 오래된 attempt 승격 거부, 감사 재전송, 회수 권한 부활 방지, unknown freshness의 정직한 표시를 확인한 기록. 실제 선택한 경로에 필요한 시험만 요구한다.

**남는 소수의견·미확정 정보:** 전체 합의에 추가 반대는 없다. 단, 장기 presigned export URL과 즉시 회수 요구를 함께 지원한다고 주장해서는 안 된다. pilot의 사용자별 행·열 차등, 원본/읽기 복제본 제공 여부와 허용 부하, 감사 보존·담당자, 민감도·금융 마감 사용, 신선도 목표·실패 시 행동, 실제 배포 대상과 RPO/RTO는 미확정이다. 이 정보 없이 숫자 SLA나 납기를 약속하지 않는다.

**입장 변화:** R1의 dataset P0를 범용 RLS/CLS 전체 구현 의무로 읽힐 수 있게 표현했으나 R2에서 제한된 동질 권한 pilot을 허용했다. R3에서 공통 실행 경계와 한 모드만의 얇은 인수를 명확히 했고, R4에서 회수 판정 시점·전달 완료 데이터의 한계·독립 sink 장애와 내구 기록 실패를 구별했다. 최종적으로 기존 Polars/extract는 유지하고 비용·일관성 조건으로 scheduled extract 또는 제한 direct 중 하나를 선택한다. 토론만 수행했으며 코드·테스트·벤치마크 실행 없음.


---

## analytics

# R5 — 통계·BI 신뢰성 최종 표결

**조건부 승인.** 기존 Polars/extract 유지, 공통 계약을 관통하는 한 수직 pilot, 소스별 scheduled extract/direct 선택에 찬성한다. 단, 합의 문서 자체는 구현·검증 증거가 아니다. 현재 신뢰 역량 평점은 공통 척도상 2/5이며 이번 토론으로 상향하지 않는다. unknown as-of 조회는 허용할 수 있지만 이를 freshness 충족이나 글로벌 동일시점으로 인증하지 않는다.

**최종 필수 세 가지:**

1. **지원 지표의 계산 계약과 publish 검증:** metric identity/version/formula·unit·precision/rounding·NULL·grain/timezone·허용 차원/집계·필터 scope를 고정한다. 사용하는 join/pivot의 cardinality/domain을 검증한다. 금융 precision 손실은 해당 금융 출시를 차단하며, 미지원이라면 UI/API에서 지표 활성화를 거부한다. 제공하지 않는 고급 calendar 전체는 선결조건이 아니다.
2. **시점·재현성·권한을 분리한 evidence:** immutable extract input version과 direct result evidence revision을 구별하고 manifest에 policy/metric/filter/generation·의존 버전·관측시각·exact/approx/sample/truncation을 보존한다. bounded evidence의 재표시는 원본 SQL 재실행 보증과 다르다. ML과 관측값 기반 검정은 필요한 입력/표본 설계까지 고정한다.
3. **실패를 의미 있는 상태로 노출:** source-wide admission/deadline·현재 권한·내구성 감사 아래 실패/unknown/stale를 구분한다. last-good는 같은 metric/filter/scope이며 현재 허용된 결과만 가능하다. 권한 불명/회수에는 차단하고, 마감·결제는 업무 계약에 따라 오래된 값 기반 의사결정을 차단한다. AI도 이 상태와 evidence에 종속된다.

**첫 pilot 수용검사 세 가지:** ① Decimal 경계·DST·NULL·중복 dimension·신규 pivot fixture에서 승인 SQL과 결과가 일치하고 의미 위반 버전은 승격되지 않는다. ② 4/10 위젯 완료 뒤 refresh/필터변경/권한회수와 역순 응답을 경합시켜 cache·AI·export에 타scope·옛 generation이 붙지 않으며 현재 접근을 재검사한다. ③ timeout·unknown replica lag·publish 실패에서 이전 evidence가 변하지 않고 현재 오류/과거 시각이 함께 표시되며 unknown이 최신으로, stale가 금융 확정으로 바뀌지 않는다. 이미 전달한 파일·provider 바이트의 회수는 보증하지 않는다.

**남길 소수의견:** 전체 원본 extract를 모든 고정 보고/AI 설명의 의무로 요구하지 않는다. 불변 bounded 결과+manifest로 관측 보고를 고정할 수 있다는 합의에 따라 잔여 반대는 없다. 미확정 사용자 정보는 첫 업무/금융 여부, SQL 원천·복제본 제공/관측 가능성, 필요한 지표·시간대·정밀도, 권한 집단, 허용 지연·비용/원본 부하·실패 시 행동이다. 실제 SLA·납기는 제시하지 않는다.

**입장 변화:** R1의 “AI·공유는 extract 고정”을 evidence 수준 고정으로 좁혔다. semantic P0를 전체 플랫폼에서 지원 지표의 최소 실행 계약으로 명확히 했다. 예약 전체 추출 우선도 비용/일관성 조건부 선택으로 바꿨다. 재현성·권한·같은시점 보증을 서로 대신할 수 없는 독립 계약으로 정리했다. 코드·테스트·벤치마크 변경 없음. 토론 종료.


---

## performance

# R5 — 성능·비용 최종 표결

**조건부 승인.** 기존 Polars/extract 유지, 실제 소스에 맞춘 한 수직 pilot, source 실행 경계와 버전/evidence 구분에 찬성한다. 다만 “예산 보장”을 하드 집행 가능 항목과 사후 관측 항목으로 나눠야 한다. SRE R4의 반론을 수용한다. 연결·동시 실행·허용 요청·큐 길이·지원 provider의 최대 토큰/금액 예약은 하드 제한 후보지만, DB가 강제 상한을 제공하지 않는 스캔 바이트·CPU·실제 청구액은 추정·관측 기반 소프트 예산이다. 후자는 알림·신규 실행 차단·사후 정산은 가능해도 이미 발생한 과금을 되돌리거나 절대 초과 방지를 약속할 수 없다. 예측 불가능한 provider에서는 AI 금액 하드 보장도 하지 않는다.

**최종 필수 세 개:**

1. canonical source별 중앙 admission·실제 취소 확인·deadline·bounded retry와 내구성 감사. alias와 workspace를 넘어 총량을 묶고 admission 장애 시 신규 실행을 거부한다. 브라우저 제한만으로 대체하지 않는다.
2. 정책·지표·필터·요청 세대·dependency manifest를 결과와 캐시에 연결한다. extract version과 live evidence revision을 구분하며 fenced publish, 현재 권한 재검사, unknown freshness와 업무별 stale/차단 정책을 적용한다.
3. 한 업무의 원본/저장/AI 비용을 관측하고 적격 경로 하나만 인수한다. 전체 추출이 예산·지연 조건을 통과하면 예약 extract, 제한 집계가 유리하고 원본 조건을 충족하면 direct pilot을 선택한다. hidden 자동 갱신 정지와 AI 명시 실행을 작은 기본값으로 둔다.

**첫 pilot 수용검사 세 개:** ① 여러 worker·100팀·중복 alias와 timeout/취소 실패를 주입하여 총 실행 제한, admission 장애 차단, 실제 SQL 잔존 정리와 재시도 폭주 부재를 확인한다. ② 역순 응답·필터 변경·권한 회수·refresh를 경합시켜 타scope 캐시/AI/export 미반환, 이전 attempt 미승격, 현재 권한의 last-good만 허용함을 확인한다. ③ 대표 폭·분포·카디널리티의 자료에서 결과 parity 후 반복 부하를 측정한다. 캐시 hit/miss, 상이 필터, 혼합 위젯, 숨은 탭, 동시 AI를 포함해 p95·RSS·spill·읽은 바이트·원본 영향·예상/실제 비용을 함께 보고한다. 60초/5분/1시간과 사용자 수는 실험 조건이며 SLA가 아니다.

**소수의견·미확정 정보:** 대표 검증 전 기본 엔진 교체와 대규모 준실시간 비용 보장에는 반대한다. 사용자 업무, 실제 데이터 폭/변경률, 동시 사용자·위젯 수, 허용 최신성, 소스 운영자 예산, 읽기 복제본/웨어하우스 유무, 금융 정밀도·삭제 완전성·개인별 권한 요구, 실패 시 차단 여부가 미확정이다. 이 정보가 경로와 우선순위를 결정한다.

**입장 변화:** R1에서는 제한 집계 direct와 DuckDB를 강한 비교 후보로 앞세웠다. R2에서 현재 증거로 기본 전환할 수 없음을 인정했고, R3에서 공통 경계 후 한 경로 선택으로 수렴했다. R4에서는 장기 비용과 취소 잔존을 강조했다. 최종적으로 엔진·모드보다 검증 가능한 비용·권한·신선도 계약을 우선하며 하드/소프트 예산의 보장 범위를 더 좁혔다. 구현·시험 없음.
