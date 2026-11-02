# BI 제품 검토 · 라운드 4

기준 커밋 `88c6c90`. GPT-6.1-Sol Medium 5개 관점의 토론 기록. 각 참여자는 직전 라운드의 5개 의견을 모두 읽고 응답했다.

## 중재 질문

# R4 반증·장애 시나리오 토론
모든 *-r3.md 읽고 합의안을 실제 실패로 공격하세요. root 잠정정리: 공통 실행/정책/의미/관측 최소계약→immutable version+publish/evidence→소스조건에따라 하나의 수직pilot, 두경로 동시구현의무X. 기존Polars/extract유지.
검토할 시나리오:
1 장기트랜잭션이 watermark 지나 늦게커밋, 같은updated_at 중복, hard delete, CDC checkpoint와 publish 사이 worker crash.
2 보드10위젯 중4개완료에 source refresh+권한회수; 캐시/AI/내보내기는 서로다른필터/정책버전/데이터버전 섞일위험.
3 DB timeout, replica lag 관측불가,100팀같은source 갱신폭주; lastgood가 타scope이거나금융마감이면?
4 원본schema Decimal→float, timezone DST, join fanout, pivot값신규등장; 조용한승격 금지기준.
5 browser hidden tab, continuous brush/AI regen, daily cost budget; workload syntheticbenchmark 대표성.
6 source SQL이미완료·다른source 독립이라 manifest고정도 글로벌동일시점 보증X. snapshot/evidence version 구분.
각persona 자기전문 중심3개 failure를 선정, 어떤다른에이전트 R3에 구체반론/수정하는지이름표시. 각 Failure→detect→recovery/deny→acceptance test 로 작성. 릴리즈차단2개, 후순위1개, 합의안 잔여반대여부.350~450단어 한국어 /tmp/bi-review/{persona}-r4.md. 구현/시험없음.


---

## product

# 제품/UX · R4 실패로 검증하는 사용자 신뢰

**Failure 1 — 10개 위젯 중 4개 완료 후 갱신·권한 회수.** 새 지표와 과거 지표가 정상 보드처럼 섞이고 완료된 결과로 AI/PDF를 만들면 철회된 데이터가 다시 유통된다. 데이터 아키텍트 R3의 ‘모든 파생 검증 후 보드 manifest 전환’을 extract에는 수용하되 live의 전역 동일시점 보증으로 확대하지 말자. **Detect:** 화면 세션의 필터/지표/evidence·policy generation과 응답 generation을 비교하고, 요청 시작뿐 아니라 결과 제공 시 현재 접근을 판정한다. **Recovery/deny:** 회수된 객체와 그 AI 요약·서버 내보내기를 차단한다. 접근 허용된 고정 보고도 재열기 때 재인가한다. 동적 보드는 새 조회 세대로 다시 시작하거나 불일치 상태를 표시하고, 일부 성공을 전체 성공으로 표시하지 않는다. **Acceptance:** 4/10 완료 시 회수를 경합시키면 그 뒤 API·캐시·AI·공유·다운로드에서 새 비인가 반환이 0이어야 한다. UI는 통지 수신 후 해당 값을 제거한다. 이미 읽거나 내려받은 자료의 회수는 보장하지 않는다. 필터를 바꾼 과거 last-good도 자동 대체값이 될 수 없다.

**Failure 2 — DB timeout, 복제 지연 미관측, 100팀 갱신 폭주.** 성능 R3의 ‘마지막 성공값/실패 표시’는 동일 scope 조건 외에도 업무별 허용을 추가해야 한다. 금융 마감 화면에서 오래된 값으로 승인하게 하면 경고만으로 충분하지 않다. **Detect:** 조회 실패·원본 기준 미확인·마지막 성공 경과·예산 대기를 각각 상태로 기록한다. 쿼리가 빨리 성공해도 복제 지연을 모르면 freshness는 unknown이다. **Recovery/deny:** 운영 추세는 허용된 last-good와 이전 기준시각을 표시하고 마감 승인은 값 또는 승인 동작을 차단한다. source admission은 팀을 합산하며 재시도 대기와 다음 실행 예정도 보여준다. **Acceptance:** timeout 뒤 fallback 값에 실패/과거 시각이 동시에 남고, unknown lag가 0이나 녹색 ‘최신’으로 바뀌지 않는다. quota 대기는 ‘갱신 중’과 구분한다. 100팀 재시도가 총 source 예산을 넘지 않으며 업무상 차단된 화면에는 오래된 값 기반 승인 버튼이 활성화되지 않는다.

**Failure 3 — Decimal→float, DST, fanout, 새 pivot 값의 조용한 승격.** 통계·BI R3의 의미 fixture에는 동의하지만 ‘결과 합계 일치’만으로 사용자 계약이 지켜지지는 않는다. pivot의 신규 항목이 표시 밖으로 사라지면 기존 항목 합계는 같아도 보고가 누락된다. **Detect:** 승인 schema·precision·grain/timezone·관계 cardinality·pivot domain을 새 버전과 비교한다. **Recovery/deny:** 호환 불가 변환과 미승인 fanout은 publish를 거부하고 이전 허용 버전을 보존한다. 새 category를 자동 포함할지 검토 대기로 둘지는 보드 계약에 따르되 누락 사실을 숨기지 않는다. **Acceptance:** Decimal 경계값과 DST 반복/누락 시간을 주입해 거부 또는 승인된 계산 결과를 확인한다. 신규 category는 합계/생략 안내에 반영된다. 원본 변경 후에도 이미 저장한 고정 보고의 값·필터·manifest는 변하지 않으며, 그것이 원본 SQL 재실행 재현성을 뜻한다고 표시하지 않는다.

**릴리스 차단 두 가지:** ① 권한·필터 scope가 다른 결과의 반환 또는 fallback 재사용. ② source 시점 미확인/실패를 최신·정상으로 표시하거나 금액·기간 의미를 조용히 바꿔 승격하는 행위. **후순위 한 가지:** hidden tab·연속 brush·AI 재생성의 세밀한 UX 최적화. 단, source/day budget과 실행 상한은 이를 미룬다는 이유로 제외하지 않는다.

**잔여 반대:** 합의안의 한 수직 pilot에는 동의한다. 다만 ‘고정 보고’와 ‘동적 보드’를 단순 기술 모드 이름으로만 노출하지 말자. 사용자에게 필요한 것은 값이 언제 고정되고, 실패 시 무엇을 볼 수 있으며, 언제 의사결정을 멈춰야 하는지다. freshness 실험 숫자는 여전히 SLA가 아니다. 코드·시험 실행 없음.


---

## data

# 데이터 아키텍트 R4 — 실패로 검증하는 경계

**Failure 1: 늦은 커밋·삭제·checkpoint/publish 사이 crash.** T1이 updated_at=10을 먼저 쓰고 미커밋인 동안 T2=20이 커밋되어 checkpoint가 20으로 전진하면, 뒤늦게 커밋한 T1은 `(updated_at, PK)` 정렬만으로 복구되지 않는다. 동일 updated_at의 PK tie-break도 이 문제와 hard delete를 해결하지 못한다. 성능 R3의 “작은 변경량 CDC”에 대한 경계에 동의하며, analyst R3의 “change sequence+reconciliation”은 sequence가 commit-ordered인지 명시해야 한다.

Detect: source transaction 경계와 log cursor를 보존하고, 시간 기반 모드는 정기적인 키·해시 대조로 누락/삭제를 검출한다. 검출 전까지 완전성 미확인 상태다. Recovery/deny: CDC 입력 수신 checkpoint와 serving 적용 checkpoint를 분리한다. 내구성 있는 입력 저장 후에만 source ack, 적용은 event ID/PK와 순서로 멱등 처리한다. blob 생성 후 serving version·적용 checkpoint·published pointer를 같은 metadata transaction에서 commit한다. 외부 CDC와 단일 transaction이 불가능하면 복구 가능한 중복 재처리를 허용하고 선행 checkpoint 전진을 금지한다. Acceptance: 장기 transaction, 같은 시각·다른 PK, delete/reinsert, 입력 ack·blob 업로드·publish 각 단계 crash를 주입하여 누락이 없고 재시도 결과가 대조 기준과 일치해야 한다.

**Failure 2: DAG와 보드의 버전 혼합·권한 회수.** 10개 위젯 중 4개 완료 후 부모가 승격되면 남은 6개가 새 부모를 읽어 합계가 모순될 수 있다. SRE R3의 요청별 권한 재평가는 필요하지만 그 자체로 보드 데이터 일관성을 만들지는 않는다. 내 R3의 “보드 manifest 전환”도 SQL 이미 완료된 live 원천의 동일 시점을 만드는 장치는 아니다.

Detect: 요청 batch에 board-run ID와 dependency closure를 고정하고 결과별 manifest/evidence와 비교한다. Recovery/deny: extract DAG는 부모 version을 고정해 자식을 검증한 뒤 새 보드 manifest를 승격한다. UI는 새 batch를 완료 단위로 표시하거나 부분 상태를 명시한다. 회수 시에는 고정된 과거 policy를 재사용하지 말고 현재 정책으로 결과 전달·캐시·export·AI를 차단한다. live independent queries는 관측 결과 집합이며 글로벌 snapshot이 아니다. Acceptance: 부모 역순 승격·부분 위젯 완료·회수를 경합시켜 mixed manifest와 비인가 결과가 반환되지 않고, live 보고는 원천별 관측시각을 표시해야 한다.

**Failure 3: schema/precision drift가 정상 승격처럼 보임.** Decimal→float, timezone 변경, join 키 중복, 신규 pivot 값은 단순 열 이름 비교로 충분히 검출되지 않는다. 제품 R3의 “성공 승격 후 정상”은 실행 성공이 아니라 의미 검증 성공이어야 한다. analyst R3의 precision/NULL/timezone 계약을 publish validator로 구체화해야 한다.

Detect: schema fingerprint와 precision/scale/timezone, 승인 key cardinality, pivot domain을 버전별 비교한다. Recovery/deny: 손실 변환·키 위반·미승인 의미 변경은 quarantine하고 이전 버전을 유지한다. 신규 pivot 값은 고정 domain이면 제외량을 표시하고, 자동 확장이 금지된 보고에서는 검토 후 새 semantic version으로 승격한다. Acceptance: 큰 Decimal 경계값, DST 중복/누락 시각, fanout, 신규 pivot 값을 넣어 자동 정상 승격이 차단되고 이전 결과가 유지되는지 확인한다.

**출시 차단 2개:** 선택 경로의 checkpoint/publish·재처리 정확성, manifest/scope·현재 권한 일관성. CDC 비선택 pilot에는 CDC 구현을 요구하지 않되 해당 완전성 주장을 차단한다. schema/precision 검증도 실제 지원 지표에 포함된다. **후순위 1개:** 범용 refresh DAG 편집기; 한 승인 DAG를 고정 계약으로 지원하면 된다. **잔여 반대:** evidence 재표시와 원본 재실행 재현성을 계속 구분해야 한다. analyst의 bounded aggregate evidence 제안을 수용하며 전체 원본 extract 의무 주장은 철회한다. 구현·시험 없음.


---

## operations

# R4 — 권한·원본 보호·감사 장애로 합의안 공격

**실패 1 — 10개 위젯 중 4개가 완료된 순간 권한 회수와 refresh가 교차한다.** 캐시 키만 정책 버전을 포함하면 실행 시작 시 허가받은 오래된 AI·내보내기 결과가 회수 후 도착할 수 있다. 데이터 아키텍트 R3의 ‘모든 경로에 현재 접근 판정’에 동의하지만, 판정 시점과 반환 경계를 구체화해야 한다. **감지:** 각 작업·캐시·evidence에 effective scope와 policy generation을 넣고 회수 이벤트와 완료/반환을 대조한다. **복구/거부:** 실행 시작뿐 아니라 결과 공개·다운로드 발급·AI provider 전송 직전에 현재 권한을 검사한다. 회수된 작업은 취소하고 새 결과 공개를 거부한다. 브라우저의 해당 위젯도 제거하되 이미 전달한 데이터·다운로드·외부 provider 전송은 되돌릴 수 있다고 약속하지 않는다. 장기 presigned export URL은 즉시 회수와 양립하지 않으므로 pilot은 인증 다운로드 프록시를 사용한다. **수용시험:** 회수 commit 전후에 cache hit·AI 전송·export 발급을 barrier로 교차시키고, 정의한 권한 판정 경계 이후 새 비인가 반환/전송이 없음을 검증한다. 데이터가 바뀌었다는 이유로 기존 네 위젯에 새 버전을 조용히 섞지 않는다.

**실패 2 — 100개 팀이 동일 source를 동시에 갱신하고 timeout을 재시도한다.** 성능 R3의 source 예산에 동의하지만, 실제 스캔 바이트와 요금은 사후 관측값일 수 있어 사전 하드 차단처럼 주장하면 안 된다. **감지:** source별 active connection/query·queue age·cancel 후 잔존 쿼리·replica lag 관측 상태·retry 비율을 합산한다. alias가 다른 동일 DB도 관리자 source resource ID로 묶는다. **복구/거부:** 연결 전 중앙 admission을 통과하고 대기 중 요청도 deadline을 지킨다. jitter·bounded retry·circuit breaker·중복 refresh 억제를 적용한다. admission 저장소 장애 시 각 worker가 로컬 한도로 독립 실행하지 않고 신규 source 실행을 거부한다. 취소가 DB까지 전달되지 않은 쿼리는 슬롯을 즉시 재사용하지 않는다. **수용시험:** 여러 API/worker에서 동시 요청과 admission 장애를 주입해 총 연결/실행 상한, 잔존 쿼리 정리, 재시도 폭주 부재를 확인한다. replica lag 미관측은 0이 아닌 unknown이며 freshness 인증을 차단한다.

**실패 3 — publish/복구는 성공했지만 audit sink 또는 권한 저장소가 장애다.** 나의 R3 ‘독립 sink’를 매 요청 외부 전송 성공 의무로 해석하면 불필요한 가용성 결합이 생긴다. **감지:** 감사 outbox 적재 실패·전송 지연·보존 여유, 정책 읽기 실패, 복원 후 policy generation과 artifact manifest 정합성을 검사한다. **복구/거부:** 접근 결정과 감사 이벤트를 내구성 있게 함께 기록하고 외부 sink는 비동기 전송한다. 내구성 기록 불가/버퍼 한도 초과 시 새 민감 데이터 반환·export·AI 전송·권한 변경을 거부한다. 정책 저장소 불가 시 캐시의 과거 허가로 우회하지 않는다. 승인된 현재 scope조차 확인 못 하면 last-good도 숨긴다. **수용시험:** audit/정책 장애·복구·재전송·중복과 복원 rollback을 주입해 감사 누락 없는 상관관계, 멱등 전송, 회수 권한 부활 방지를 입증한다. 제품 R3의 업무별 stale 선택은 수용하되 권한 불명/회수 상태에는 사용자가 ‘표시’를 선택할 수 없다.

**릴리즈 차단 두 가지:** (1) query/cache/AI/export/shared 경로의 권한 판정과 회수 경합시험 실패. (2) source-wide admission 또는 내구성 감사 기록 불능 때 무제한/무감사 실행으로 우회하는 구현. 두 번째는 각각 독립적인 인수 조건이다. **후순위:** 자동 다중 키 회전 UI는 pilot에서 제외할 수 있지만 현 키 escrow·복원·역할별 Secret 분리는 운영 절차로 먼저 인수한다.

**잔여 반대:** manifest 고정은 글로벌 동일시점, 현재 권한, 감사 내구성의 대체물이 아니다. 이 세 계약을 따로 검증하는 조건으로 합의안을 지지한다. 토론만 수행했으며 구현·시험·벤치마크 실행 없음.


---

## analytics

# R4 — 의미·증거 계약을 실패로 공격

합의안의 얇은 수직 pilot에는 찬성한다. 아래 세 실패는 새 코드 실행 결과가 아니라 출시 전 반증 조건이다. immutable version은 입력 식별, evidence version은 관측 결과 식별이며 둘 다 여러 원천의 글로벌 동일 시점을 자동 보증하지 않는다.

**실패 1 — schema는 호환돼 보여도 금융·기간 합계가 변한다.** Decimal→float, scale 변경, timezone 없는 timestamp 도입, DST 경계, 차원 중복키, 새로운 pivot 값이 조용히 정상 publish된다. 데이터 아키텍트 R3의 schema fingerprint·부모 version 고정만으로는 부족하다. 같은 열 이름/타입도 통화나 grain 의미가 바뀔 수 있고, 고정 부모 두 개의 join도 fanout을 만들 수 있다. **detect:** 지표 revision과 semantic fingerprint에 단위·scale/rounding·업무 timezone·grain·join 관계·pivot 허용집합을 포함하고, staging에서 유일성·금액 보존·유효/결측 비율·미등록 pivot 질량을 검사한다. **recovery/deny:** precision 축소·불명 timezone·카디널리티 위반은 승격 거부, 이전 승인 version 유지. 새로운 pivot은 자동 삭제/자동 확장 대신 미등록값 상태로 격리 후 지표 소유자가 revision을 승인한다. **acceptance:** 2^53 초과 정수/소수 합계, DST 중복·누락 시간, dimension 중복, 신규 pivot 행을 주입해 올바른 합계·정의된 거부·미등록 질량 표시를 확인한다. 금융 unsupported면 연결부터 금융 지표 활성화를 거부한다.

**실패 2 — 10개 위젯 중 4개 완료 뒤 원본 갱신·필터 변경·권한 회수로 보드와 AI가 혼합된다.** 제품 R3의 “값·시점·필터 고정”에 board revision, effective policy와 실행 세대까지 추가해야 한다. 공유 문서의 고정은 접근권한 동결이 아니다. **detect:** 실행마다 board/config revision·metric/filter/scope·policy·dependency/evidence ID를 결합하고, 응답 도착 시 현재 세대와 비교한다. live 위젯의 source observation은 개별로 기록한다. **recovery/deny:** 이전 세대 응답을 버리고 권한을 재평가한다. 고정 보고는 대상 위젯이 완결된 한 manifest로만 발행하며 partial report는 명시적 incomplete 상태다. 회수된 artifact는 서버 조회를 차단한다. **acceptance:** 응답 순서를 뒤집고 중간 갱신/회수를 주입해 옛 필터 차트·AI 설명·export가 새 보드에 붙지 않으며 다른 source 시각이 같은 시각으로 축약되지 않는지 확인한다.

**실패 3 — timeout·unknown replica lag 후 AI가 last-good를 최신 추세처럼 설명한다.** 성능 R3의 “마지막 성공값/실패 상태”와 SRE R3의 현재 권한 검사는 필요하지만, 같은 권한이어도 metric revision·필터·단위가 다르면 fallback할 수 없다. 제품의 업무별 fail-closed 제안을 수용한다. **detect:** evidence에 status=success/stale/error, 현재 실패 이유, observation/query 시각, source_as_of unknown, exact/approx/sample·truncation을 구조화한다. **recovery/deny:** 현재 scope와 완전히 같은 last-good만 경고와 함께 제공한다. freshness 요구를 확인할 수 없으면 충족 판정을 하지 않는다. AI는 해당 evidence의 관측 시점 수치만 설명하고 ‘현재 증가/최신/마감 확정’ 주장을 금지한다. 마감·결제는 값 표시와 업무 진행을 차단하는 정책을 적용한다. **acceptance:** stale packet과 새 필터, 미확인 lag, Decimal 정의 변경을 조합해 잘못된 fallback·AI 최신 주장·금융 확정 export를 거부하는지 검증한다.

**릴리즈 차단 두 개:** ① 제공 지표의 정밀도/시간/팬아웃 위반이 조용히 publish되는 경로. ② scope·policy·실행 세대가 다른 cache/AI/export 재사용 또는 stale/unknown을 최신으로 보증하는 경로. **후순위 한 개:** 범용 drift 모델과 자동 원인 분석; 첫 pilot은 명시적 assertion과 관측상태로 충분하다. **잔여 반대:** 업무별 fail-closed 없이 last-good를 보편 기본으로 삼는 설계만 반대한다. source_as_of 미확인 direct 조회 자체의 금지는 요구하지 않는다. 코드·시험 실행 없음.


---

## performance

# R4 — 비용 폭주와 실패로 합의안 반증

공통 계약→불변 버전/evidence→한 pilot에 동의한다. 다음은 미구현 조건의 반증이다.

**Failure 1 — 같은 원본을 100팀이 동시에 갱신한다.** workspace마다 작업 한 개만 허용해도 source에는 100개가 몰릴 수 있다. timeout 후 실제 SQL이 남아 있는데 슬롯을 먼저 반환하면 재시도가 부하를 증폭한다. SRE R3의 “총 예산을 넘지 않는다”를 연결 수만으로 인수해서는 부족하다. 같은 DB의 여러 alias가 하나의 canonical source 예산을 소비해야 하며 연결·실행 중 쿼리·읽은 바이트·요금까지 구분해야 한다. **Detect:** 원본 active query, 소스별 queue age/동시 실행·실제 취소 확인·retry 비율·지출을 상관관계 ID로 관측한다. **Recovery/deny:** 실행 전 예산을 예약하고 중앙 admission 장애 시 추가 실행을 막는다. jitter·제한 재시도·회로 차단, 동일 갱신 중복 억제, 오래된 대기 작업 합치기를 적용한다. 취소 결과가 불명확하면 슬롯을 즉시 재사용하지 않고 연결 종료/실제 상태를 확인한다. **Acceptance:** 100팀과 중복 alias, timeout·worker 재시작을 섞어 총 실행 상한을 지키고 source SQL 잔존 및 재시도 폭주가 없음을 확인한다. 100은 지원규모 약속이 아니다.

**Failure 2 — 숨은 탭·연속 brush·AI 재생성이 예산을 소모한다.** 브라우저 조회 네 개 제한은 사용자별 제한이라 팀 전체 지출을 막지 못한다. 성능 R3의 1/10/50 사용자 표본도 장시간 열린 탭과 서로 다른 필터, 특수 차트의 다중 스캔을 포함하지 않으면 낙관적이다. **Detect:** 보이는 위젯 수 대비 요청 수, 취소 후 작업 시간, 필터별 cache miss, 일별 source/AI 비용과 예약 비용을 기록한다. **Recovery/deny:** 숨은 탭과 오프스크린 위젯의 자동 갱신 중지, brush debounce·이전 요청 취소, 동일 evidence 인사이트 재사용, AI 명시 실행을 기본으로 한다. 토큰·금액을 예약·정산하며 workspace/source 일별 예산 초과 시 새 작업을 거부한다. 사용·예약 비용을 합산해 동시 호출의 예산 초과를 막는다. **Acceptance:** 장시간 숨김/복귀·연속 필터 변경·동시 AI 요청에서 자동 작업이 멈추고 최신 요청만 유효하며, 예산 부족 시 provider 호출이 시작되지 않는지 확인한다. 비용 차단은 별도 표시한다.

**Failure 3 — 실패 fallback이 빠르지만 틀린 결과를 반환한다.** 10개 위젯 중 4개 완료 시 refresh·권한 회수·필터 변경이 겹치면 값과 AI/PDF가 다른 scope로 섞일 수 있다. 제품 R3의 “같은 scope의 last-good”에 더해 현재 권한 재검사와 요청 세대 확인이 필요하다. immutable manifest는 서로 다른 source의 글로벌 동일시점을 만들지 않는다. **Detect:** 위젯별 request generation, metric/filter/policy/data/evidence ID를 보드 완료 manifest와 비교한다. replica lag 미확인은 성공 조회로 해소되지 않는다. **Recovery/deny:** 뒤늦은 이전 결과를 폐기하고 회수된 캐시·AI·export를 차단한다. 허용된 동일 scope의 과거 결과만 stale로 표시하며 금융 마감은 값 표시·승인을 차단할 수 있어야 한다. **Acceptance:** 역순 응답·회수·refresh·unknown lag를 경합시켜 타scope fallback 미반환, 혼합 시점 표시, 고정 보고의 evidence 일치 및 마감 차단을 확인한다.

**릴리스 차단 두 개:** source-wide admission/실제 취소·예산 집행이 불가능한 자동 갱신, 그리고 권한·필터가 다른 last-good/캐시/evidence의 반환이다. **후순위:** WebSocket·SSE 도입은 미룬다. 현재 적응형 폴링에 숨김 정지와 중복 억제를 먼저 적용하면 된다.

**남은 반대:** 단일 고압축 108MB·1회 측정과 1천행 단일화 부하 자료로 용량이나 엔진 우위를 주장할 수 없다. 대표 분포·넓은 열·고카디널리티·실제 혼합 보드·실패·반복 측정이 필요하다. 합의안 자체에 반대는 없지만 이 검증 전 “대규모 준실시간 비용 보장” 문구는 허용하지 않는다. 구현·시험 실행 없음.
