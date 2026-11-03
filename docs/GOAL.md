# Prism 서비스 완성 Goal

> **릴리스 기준 기록:** 아래 완료 기준과 검증 수치는 해당 릴리스 시점의 기록이다. 이후 추가 기능과 현행 계약은 [문서 목록](README.md)과 [12개 개선 구현](implementation-12.md)을 따른다.

사용자 승인: 2026-11-02 “완료까지 진행해. goal 으로 지정”. 기준 코드 `fc88beb`에서 서비스 릴리스 후보를 완성한다. 이 문서가 목표·완료 기준·진행 상태의 공식 기록이다.

## 목표와 범위

다수 사용자가 데이터를 시각적으로 탐색하고 통계·ML을 실행하며, 결과를 interactive 대시보드로 모아 권한에 따라 공유한다. 계산·저장·업로드는 클러스터에서 장애와 동시 사용을 견디고, 결과의 재현·재사용 및 운영 복구 경로를 제공한다.

대시보드 캔버스는 좌표·크기·레이어를 위젯과 함께 저장한다. 빈 공간 드래그로 이동하고 확대/축소하며, 차트·분석 위젯과 텍스트·Markdown·이미지·배경 레이어를 자유롭게 배치한다. 차트 팝업 편집과 객체별 앞/뒤 레이어·근접 가장자리 스냅을 제공한다. 서버는 비데이터 위젯의 내용·좌표·이미지 형식을 검증하고 공유 뷰에서는 원본 데이터셋 식별자를 제거한다. 레거시 그리드 위젯은 캔버스 좌표를 자동 계산해 표시한다.

차트 빌더·분석 결과에서 보낸 객체와 테이블·콘텐츠 객체는 미배치 목록에서 썸네일·상태·유형·이름으로 탐색한다. 배치 또는 캔버스 드롭 시 좌표를 저장하며, 배치 객체를 다시 옮기거나 미배치로 되돌릴 수 있다. 공유 뷰에는 배치 객체만 표시한다. 테이블 위젯은 사용자가 선택한 1~12개 열의 가상 행/열 뷰포트를 조회하고 셀 값 선택을 같은 데이터셋의 교차 필터에 연결한다. 공유 테이블 조회는 저장된 열과 표시된 객체의 필터 열만 사용하며 임의 SQL·임의 열 조회를 받지 않는다.

무한한 기능 확장을 완료 조건으로 삼지 않는다. 아래 기능 계약과 재현 가능한 검증을 만족하면 **릴리스 후보 구현 완료**로 기록한다. 실제 운영 계정/클러스터의 인수는 별도 조건이며 테스트 환경의 통과로 대신하지 않는다.

## 릴리스 완료 기준

| ID | 완료 기준 | 검증 방법 | 상태 |
| --- | --- | --- | --- |
| R1 | 회귀 단위 안정성·typed NULL, 기본 차트 및 9개 분석, 저장된 결과 위젯 복원 | 두 엔진 회귀 테스트와 브라우저 E2E | 완료 — 회귀/브라우저 검증 |
| R2 | 서비스 생성 안전 모델 artifact, 전체 행 결과 dataset, 안정 row ID, 새 데이터 inference | 모델별 roundtrip, artifact 위변조 거절, 결측 행 매핑, 큰 배치, cluster retry/fencing | 완료 — 아래 증거 참조 |
| R3 | 명시적 외부 workspace viewer 공유, 보드 범위 데이터 조회, 원본 API 차단, 회수 | owner/recipient/타인·raw dataset/job/export·취소/회수 통합 테스트 | 완료 — 아래 증거 참조 |
| R4 | 서버 TTL cache·single-flight, 중복 취소 안전, workspace별 실행 공정성·전역 admission | 실제 PG/worker 동시 요청·한 tenant 과부하·다른 tenant 진행 검증 | 완료 — 아래 증거 참조 |
| R5 | S3 direct multipart session·검증·중단, HTTP 업로드 시간/크기 제한 | 실제 S3 multipart, forged completion·초과·소유권·만료·timeout tests | 완료 — 아래 증거 참조 |
| R6 | dry-run 기본 GC, 유예·참조·lease 보호, 명시적 apply; 보존 정책 | 실제 S3 orphan 삭제와 참조/active 객체 보존 통합 테스트 | 완료 — 아래 증거 참조 |
| R7 | workspace 관측/알림과 운영자 전역 지표, 버전 migration, backup/isolated restore 검증 | metric scope 테스트, 이전 schema upgrade, 백업 manifest/checksum·격리 복원 검증 | 완료 — 아래 증거 참조 |
| R8 | 문서/설정/CI·UI 통합, 기존 기능 유지, 대표 local 부하 결과 | backend 두 엔진, frontend tests/build, Chromium, Helm lint/template, bounded load report | 완료 — 아래 증거 참조 |

## 명시적인 제품 계약

- 공개 익명 링크는 필수 범위가 아니다. 외부 공유는 인증된 workspace+subject의 명시적 viewer grant로 제한하고 원본 데이터셋 접근 권한을 확장하지 않는다.
- 분석 snapshot 위젯은 보존된 실행을 표시한다. 재학습은 명시적으로 실행하며, 결과 dataset으로 만든 차트는 일반 차트와 동일하게 interactive하다.
- 모델별 지원/제한을 숨기지 않는다. DBSCAN의 새로운 데이터에 대한 일반적인 predict 의미는 없으므로 out-of-sample을 임의로 구현하지 않는다. 표본 학습은 표시하고 결과 행 범위와 구분한다.
- artifact는 서비스가 만든 검증 가능한 데이터 형식만 허용한다. 클라이언트 pickle 업로드/역직렬화는 지원하지 않는다.
- snapshot row ID는 materialized immutable snapshot 내에서 안정적이다. source에 고유키가 없으면 다른 snapshot 간 동일 행 식별을 주장하지 않는다.
- destructive maintenance는 dry-run이 기본이며 apply는 명시적 운영 명령과 안전 검사를 거친다. 테스트는 전용 disposable 서비스에서만 실행한다.

## 운영 인수 차단 항목

다음은 운영 자격증명·배포 목적지가 없어 현재 **blocked**다. 기능 구현 완료와 구분해 유지한다.

1. 실제 IdP claim/외부 workspace identity 정책, production TLS/IAM/S3 CORS·KMS·secret rotation 인수.
2. 실제 Kubernetes 노드/zone 장애, broker quorum/관리형 DB failover, 운영 autoscaling과 peak 사용자 SLA.
3. 운영 데이터 크기·분포·보존 정책·RPO/RTO 승인 및 운영 백업 restore drill.

로컬의 실제 PG/RabbitMQ/S3/worker/브라우저·격리 복원·부하 시험은 가능한 범위에서 수행하고 수치와 한계를 기록한다. 운영 환경 접근이 생기면 위 인수 항목을 별도 수행한다.

## 진행 기록

- 시작: 기존 통계/ML 위젯·동일 workspace ACL·취소·body 제한을 기반으로 나머지 핵심을 병렬 구현한다.
- 통합 책임자는 schema/라우터/프런트 흐름/최종 검증을 통합하고 파일 소유를 조정한다. commit/push는 최종 검토 후 상위 담당자가 수행한다.


## 릴리스 후보 검증 증거 (2026-11-02)

- 백엔드 최종 단위 회귀: Polars **138 passed (11.22초)**, DuckDB **138 passed (15.08초)**. opt-in cluster 디렉터리는 분리 실행했다. TestClient/httpx·DuckDB API deprecation 경고 7개는 남는다.
- 실제 PostgreSQL/RabbitMQ/S3, API 2개·worker·dispatcher 통합: 전체 45건 중 43건 첫 실행 통과, 시험 timeout/scratch 환경 교정 뒤 나머지 2건 재실행 통과. 외부 공유 Chromium, 모델 저장/재추론/위변조·retry fencing, direct multipart, migration, GC apply, 격리 backup/restore를 포함한다.
- 내부 Chromium E2E: 차트 연동·분석 위젯 복원·모델 저장→전체 결과→새 데이터 추론, 동일 workspace 공유를 통과했다. 외부 viewer는 원본 데이터셋이 없는 workspace에서 보드/연동만 사용하고 회수 후 거절된다.
- frontend `npm test`, TypeScript/Vite build, Helm lint/template 통과. 번들 약 1.06MB(압축352KB) 경고는 남으며 초기 로딩 SLA를 주장하지 않는다.
- [실측 JSON](benchmarks/release-load.json): 3 workspace, 각 1,000행, 동시 12, cold/warm 각각 36요청. 72/72 성공, 각 phase 계산 job 3개, warm이 cold job 재사용. cold p95 1.037초, warm p95 0.096초. 동일 계산 병합의 작은 기능 부하 표본이며 100명 사용자/대규모 ML/장시간 HA 수용량 증거가 아니다.
- 두 엔진 모델 테스트에서 무정렬 query OFFSET의 행 순서 전제를 제거하고 snapshot/output 전체 ID 고유성·범위·원본 값 일대일 대응을 검사했다. 실제 결과 누락은 발견되지 않았다.

R6 보존 범위는 미참조 현재 객체와 terminal delivered outbox다. 사용자 dataset/model/job TTL 삭제, 실패 attempt의 참조 metadata 정리, 과거 object version·scratch 자동 정리는 포함하지 않는다. 보수적으로 참조를 보존하므로 저장 공간 운영 정책이 필요하다. 공유 single-flight는 subscription refcount가 없어 모두 떠나도 hard timeout까지 실행할 수 있다. 자동 모델 키 rotation·관계 dataset 간 필터 전파·실시간 편집 병합은 완료 기준 밖의 명시된 후속 기능이다.

실운영 인수 3개 항목은 **blocked**를 유지한다. 이 릴리스 후보 구현/로컬 검증 완료는 운영 배포 승인이나 운영 HA/SLA 충족 선언이 아니다.


최신 runtime image를 재빌드하고 실제 non-root/read-only API·worker·dispatcher 컨테이너를 실행했다. 공통 signing Secret으로 240행 demo→async chart→KMeans artifact 저장/조회→전체 240행 재추론을 통과했다. image: `sha256:284f17839673c87dc464ff2b3c3290753b6b8fc5576b82a5c3f5c6d06abba1c1`. `pip check`와 worker readiness marker도 확인했다. Helm KEDA/ingress 렌더링의 Kubernetes 기본 리소스 11개를 kubeconform으로 검증했고 KEDA CRD 2개는 schema 부재로 제외했다. smoke 컨테이너와 disposable 인프라는 종료했다.


## 운영 준비 후속 (2026-11-02)

사용자의 “계속 진행” 승인으로 저장소 완료 후 운영 준비를 진행했다. 최신 기준 커밋 `43a0e8a`의 실제 push CI [#41386248974](https://github.com/Shuhimer/data-viz-service/actions/runs/41386248974)가 completed/success임을 GitHub에서 확인했다. 과거 커밋의 실패는 현재 HEAD 실패로 취급하지 않는다.

운영 계정·Secret bindings·Kubernetes context가 없어 공개 배포나 실제 운영 접속은 하지 않았다. [운영 준비 문서](production-readiness.md)에 필요한 입력과 수용 증거표를 구체화했다. production Helm values 예제와 read-only preflight를 추가했고, secret/connection string/SDK 예외 비노출·offline 무접속·TLS 실패·CORS·live read-only 경로의 **8개 테스트**를 통과했다. 현재 빈 운영설정에서 offline preflight는 예상대로 exit2(blocked)를 반환한다. production values의 Helm lint/template 통과, CI에도 해당 예제 검증을 추가했다.

이 후속 변경은 애플리케이션/runtime image 코드를 바꾸지 않아 기존 이미지 smoke를 반복하지 않았다. 실제 live preflight·운영 수용표는 여전히 blocked이며 credentials/context가 제공되면 배포망에서 실행할 수 있다. 후속 변경의 원격 CI는 다음 push 결과로 별도 확인한다.

## 넓은 데이터와 표 viewport 후속

사용자 요청으로 고정 256열 업로드 제한을 제거하고 모든 표에 행·열 2차원 가상화를 적용한다. 원본 데이터 표(탐색·빌더·모델링)는 서버에 보이는 직사각형과 overscan만 요청하고, 분석 결과·schema·summary는 이미 확보한 결과의 visible cell만 DOM에 둔다. 데이터셋 schema/summary 계약은 유지한다.

자원 계약: 프로필 집계는 열 batch로 나누고 초기 preview는 bounded cell budget과 column window를 적용한다. 표 query의 명시 projection은 유지하고 page cell budget을 적용한다. 열수 제한 제거는 입력 포맷 제한·서버 메모리/시간·전체 schema의 O(열수) 비용까지 없앤다는 의미가 아니다. ML feature 수, isolation forest sample 수, pivot category 수 등 알고리즘 목적의 제한은 별개로 유지한다.

완료 검증: 300/1,000개 이상 열의 CSV/Parquet/JSON/Excel 수집·조회, wide join/pivot, 두 엔진 회귀, 브라우저 양방향 스크롤·visible DOM 상한·서버 projection/page 크기·끝부분 값 정확성, frontend build를 확인한다. 결과 수치는 완료 시 추가한다.


구현과 기능 검증: Polars **175 passed (34.56초)**, DuckDB **175 passed (34.30초)**. 신규 wide suite29건에는 CSV/JSON/Parquet/XLSX 각각300·1,001열의 두 엔진 수집/조회,602열join·선택pivot,106,497행 paging 무누락,전체metadata/끝열/셀예산,legacy 확장보호,wide 모델 결과를 포함한다. 프런트 API queue/가상좌표 테스트 파일2개(가상좌표 세부5개),TypeScript/Vite build 통과. 기존101열거절 테스트는 전체101열metadata·100열preview 계약으로 갱신했다.

실제 Chromium 시험은1,000열×200행 CSV를 클러스터로 업로드하고 요청별≤32행/≤20열 projection,DOM상한·가로세로sticky·끝셀199999를 검증했다. 별도 synthetic metadata/query 시험은100,000,001행의8Mpx cap·12345679행 직접이동·ArrowDown 인접행·마지막행 접근을 확인했다. 후자는 브라우저 좌표/가상화 검증이며 실제1억행 쿼리 성능 실측이 아니다. 행 이동은 논리 anchor를 사용하여 물리scrollTop 반올림이 중간행 접근을 막지 않게 했다.

초기preview10,000셀과페이지10,000셀은 바이트 한도가 아니다. 단일큰문자열·전체schema/summary 크기,전체통계scan,virtual정렬/spill 비용은 남는다. legacy 빠른분석만 별도2백만셀/128MiB 확장예산을 적용한다. UI가상화로 서버모든열계산이 무제한안전해진다고 주장하지 않는다.


실제 PG/RabbitMQ/S3·API/worker 통합은 **45건 첫 통과 + wide브라우저 1건 대기시간 교정 후 재실행 통과(13.36초)**, 총46건을 검증했다. 기본 Playwright expect5초가 다른 시험/이미지 빌드와 겹쳐 조회완료 전에 끝난 경우를 기존브라우저와 같은30초로 조정했다. 실제 값·DOM·요청크기 검증은 유지했다. 신규 시험 때문에 기존 공유/분석위젯/모델·취소/복원 검증을 생략하지 않았다.


최신 runtime image `sha256:32624ade80f8c61065c5ee59e6421452b433d26e14e1ebf1770ddab08313a6c2` build 및 non-root/read-only API·worker·dispatcher smoke 통과. 기존 차트·서명 모델·240행 재추론에 추가하여 **1,001열CSV수집→전체schema1,001/preview100→마지막열c1000=1000 조회**를 실제 컨테이너에서 검증했다. 테스트 컨테이너·disposable 인프라는 종료했다. 고정 열상한 제거와 모든 표의2D가상화 후속 요청은 이 범위에서 완료했다.

## 라이트·다크 테마와 대비 개선 (2026-11-02)

사용자 가독성 요청에 따라 고정 CSS 색을 semantic token으로 전환했다. 라이트/다크 토글·시스템 설정 복귀·브라우저 저장복원·초기 paint 전 bootstrap을 추가했고, 보조텍스트·입력/disabled/경계/focus·가상표 sticky·상태/모달/공유/운영 UI에 적용했다. ECharts의 축·범례·tooltip·grid·radar·visualMap·레이블을 현재 테마에 맞추면서 사용자 데이터 색과 선택/zoom 상태는 유지한다. 차트 PNG/SVG 및 대시보드 PNG 배경도 현재 테마를 사용한다.

핵심 token 조합의 실측 최솟값: 라이트 텍스트 **5.56:1**, 경계/포커스 **3.28:1**; 다크 텍스트 **7.04:1**, 경계/포커스 **4.76:1**. 자동시험은 텍스트4.5:1·UI3:1을 요구한다. 임의 사용자 색·모든 브라우저/보조기술의 WCAG 적합성 인증은 아니다.

프런트 테스트 파일5개(API queue·가상grid·초기테마·대비·차트/내보내기 계약)와 TypeScript/Vite build 통과. 실제 Chromium에서 시스템dark 최초적용,Space키토글/포커스,선택저장/새로고침,system 변경반영,표·모달·차트와 PNG배경 픽셀을 확인했다. 기존 분석위젯/공유/모델흐름·wide표 browser 회귀도 통과했다. API/worker 구현 변경은 없어 백엔드전체나runtime image를 반복빌드하지 않았다. 기존 JS 번들 크기 경고는 남는다.

요청한 스크린샷: `/workspace/artifacts/prism-theme-light.png`, `/workspace/artifacts/prism-theme-dark.png`. 두 화면과 다크 모달 이미지를 직접 확인했으며 모달·차트PNG 비교 이미지도 같은 artifacts 디렉터리에 저장했다.


최종 CSS 반영 후 테마/외부 viewer 브라우저2건도 통과(21.31초). 앞선 테마·기존workflow·wide표3건과 합쳐 서로 다른4개 browser 시나리오를 검증했다. 요청한 스크린샷은 최종 빌드로 갱신했고 disposable 테스트 인프라를 종료했다.

## HTTP UUID 호환성과 WebGL 후속

UUID는 `frontend/src/types.ts`의 `uuid()`로 통합했다. native 함수가 있으면 receiver를 유지해 `crypto.randomUUID()`를 호출하고, 없으면 `getRandomValues`16바이트에 v4 version/variant bit를 설정한다. 모든 frontend 생성 호출을 helper로 교체했고 native/fallback/bit형식/1,000개중복없음/금지경로 단위5건을 통과했다. 중복 시험은 표본 검증이며 수학적 무충돌 보장이 아니다. HTTP localhost 브라우저에서 native함수를 제거하고 실제getRandomValues를 유지한 시험은 보드·차트·분석위젯 저장복원·필터/Pivot 생성까지1건 통과(15.44초). 실제 insecure origin 전체를 시험했다고 주장하지 않는다.

WebGL은 ECharts6과공식peer범위가맞지않는echarts-gl(^5.1.2)을강제설치하지않고, 큰scatter/bubble의점rasterization만WebGL overlay로분리하는경로를 구현했다. 최종 검증은 아래 기록을 따른다. 서버의최대5,000점 bounded표본계약은유지하며전체원본행을브라우저로보내지않는다.

WebGL 후속 구현: ECharts6의 축/tooltip/hit-testing을 유지하며 scatter/bubble 점만 GPU overlay로 그린다. automatic threshold1,000점, softwareGL 식별 시Canvas, 명시WebGL/Canvas선택과활성상태를제공한다. context lazy생성·명시해제,지원실패/contextloss Canvas복원,선택/brush중Canvas전환,theme·legend·zoom보존을적용했다. hover는geometry전체계산/업로드없이이전/현재점크기각4바이트만bufferSubData로갱신한다. 다른차트유형은GPU라고표시하지않고서버scatter최대5,000점계약도유지했다.

동일조건[독립초기화벤치](benchmarks/chart-render.json):900×500/DPR1/animationoff,매회새DOM·chart·context,100/5,000점각Canvas/WebGL5회·순서교대.100점Canvas median6.9/p9563.0ms vsWebGL19.6/29.8ms;5,000점Canvas195.9/211.5ms vsWebGL232.0/248.9ms.UNMASKED renderer는SwiftShader로확인했고auto는Canvas를선택했다. process/shader cache가남을수있고p95는작은5회표본의최대값이다. 초기의coldGPU/warmCanvas단일수치는비교근거에서제외했다. **물리GPU속도향상은미검증**이며현재software환경에서는가속효과를주장하지않는다.

실제WebGL shader의비투명pixel,원본점이포함된PNG/SVG,light/dark,강제contextloss·미지원fallback,자동software회피·명시선택,실제scatter/bubble click→crossfilter→reset 및Canvasbrush→범위filter→reset을검증했다. hover 중전체buffer업로드0/부분업로드발생도계측했다. UUID·테마변경은함께유지한다.


최종 통합: frontend 테스트 파일 **7개**(UUID·GPU·테마·대비·chart export·queue·virtual grid)와 TypeScript/Vite build 통과. 최종 GPU 렌더/지원불가·context loss, GPU 대시보드 선택/brush, UUID fallback, 테마 브라우저 **4건**이 함께 통과했다. 기존 workflow/외부 viewer의 canvas 개수 검증은 새 aria-hidden GPU overlay를 제외한 주 Canvas만 세도록 갱신했다. 표시값·필터·권한 검증은 유지한다.


기존 workflow와 외부 viewer 브라우저도 **2건 통과(37.18초)**하여 최종 서로 다른 6개 시나리오를 확인했다. 모든 disposable 테스트 서비스는 종료했다. UUID 호환성과 WebGL 렌더 경로/안전한 Canvas 선택은 완료했으며, 물리 GPU에서의 속도 개선 인수는 해당 기기에서 별도 측정해야 한다.

## 시간·수치 축 의미 개선

차트 응답의 `x_axis_type` 계약을 추가했다. DATE/TIMESTAMP(시간대 포함)는 산점도·버블·선·영역·세로/가로 막대에서 연속 시간축을 사용한다. 숫자형 선·영역 차트는 숫자 순서와 실제 간격을 반영한다. 박스·누적 막대·파이 등 범주 비교 차트는 범주 의미를 유지한다. 선의 기본 곡선 보간도 제거했다.

두 엔진은 epoch milliseconds 좌표와 범위 필터를 공유한다. 시간대가 있는 값은 동일한 UTC 순간을 나타내며, 시간대 없는 날짜·시간은 UTC로 해석한다. 축·툴팁·대시보드 선택 표시와 내보내기도 UTC 기준이다. 결측 시간은 좌표에서 제외하지만 source_rows에는 포함한다. 날짜처럼 보이는 VARCHAR나 숫자 epoch를 임의로 날짜로 추측하지 않는다. 해당 입력은 원본에서 DATE/TIMESTAMP로 변환해야 한다. CSV 자동 날짜 추론은 기존 importer를 사용한다. 날짜별/월별 리샘플링은 추가하지 않았으며 기존 동일 X값 집계·출력 제한은 유지한다.

검증: Polars/DuckDB 비클러스터 회귀 각각 190건 통과 후, 시간대·소수 밀리초 선택 사례를 추가한 시간축 회귀 각각 16건 통과. frontend 8개 테스트 파일(시간축 7개 사례 포함) 및 build 통과. ECharts SVG 실제 좌표 변환으로 1일/8일 간격이 1:8인지 확인했다. Chromium의 Asia/Seoul 환경에서도 UTC tooltip, 시간 좌표 비율, SwiftShader WebGL 실제 픽셀 출력을 확인했다. 재현은 Vite dev server 실행 후 `python tools/temporal_chart_smoke.py`; 물리 GPU 성능 시험은 아니다.

## 조사 기반 분석 확장

[공식 자료 조사와 기능 비교](research/analysis-capabilities.md)를 바탕으로 ECDF·정규 확률/Q-Q 그림, Shapiro–Wilk, Mann–Whitney U·Kruskal–Wallis, LOF를 추가했다. 분석 설정에서 가정·해석 한계·공식 문서를 확인할 수 있고 기존 저장 실행/대시보드 결과 위젯/export를 재사용한다. 전체/표본과 알고리즘별 상한을 명시하며 새로운 방법이 1억 행 전체에 분산 실행된다고 주장하지 않는다. 백엔드 비클러스터 205건 회귀 통과, 신규 방법 14건에 기준 계산/API 경로/상한 검증을 포함했다.

## 단변량·다변량·회귀·변화 분석 확장

[분석 계약과 이론 근거](research/advanced-analysis.md)에 따라 18개를 추가해 총 33개 방법을 제공한다. 일표본/대응 t, Wilcoxon, Brown–Forsythe, Friedman, Hotelling T², Kendall, Ridge/Lasso/Elastic Net/Huber/분위수/Random Forest/Histogram Gradient Boosting/SVR/PLS 회귀, 회고적 CUSUM/Pettitt를 구현했다. 목표·집단·순서·기준 평균·규제·분위수 설정과 방법 검색을 연결했다. 기존 실행 결과 저장/대시보드/내보내기 경로를 사용한다. 추가 모델의 재사용 추론 직렬화·다중 변화점·온라인 경보·교차검증은 이번 완료 범위가 아니다. 전체 비클러스터 회귀 252건 및 frontend 31건/build 통과 후, 독립 Ridge pipeline/시간순 변화 경계 검증 2건을 추가했다.

## 선택 UI 정리와 넓은 스키마 검색

차트·분석·마이닝은 공통 MethodPicker로 선택 요약을 기본 표시하고 펼쳤을 때 목적별 그룹, 분류, 검색, 검색 건수·빈 상태를 제공한다. 선택 후 목록을 닫고 요약에 키보드 포커스를 복원한다. 긴 목록은 높이를 제한하고 모바일에서는 한 열로 표시한다. 트리/PLS 설정에 불필요했던 규제 입력을 숨겼다.

차트 축·그룹·필터, 분석 목표·집단·순서 열, 조인 키·피벗 열의 SelectField에는 이름 검색을 제공하고 검색 결과 밖의 현재 선택을 유지한다. 분석 피처와 피벗 행 기준은 FeatureSelector로 검색·선택만 보기·선택 칩 해제·선택 수 제한을 공유한다. 분석 데이터 자체의 컬럼 제한을 추가하지 않았다.

frontend 테스트 8개 파일와 TypeScript/Vite build 통과. `python tools/ux_selector_smoke.py`(Vite localhost:5173 필요)는 실제 Chromium에서 공통 컴포넌트에 350컬럼을 공급해 검색·선택 보존·해제·빈 결과·키보드 펼침/포커스 복원·light/dark·390px 화면 폭을 검증한다. 전체 앱 end-to-end나 백엔드 재시험을 의미하지 않는다. 컴포넌트 미리보기는 `/workspace/artifacts/prism-selectors-light.png`, `prism-selectors-dark.png`에 저장했다.

## 관리형 외부 데이터 연결

[저장 트렌드·연결 경로·10개 SQL DB·관리자 JDBC 등록](research/connectors.md)에 따라 관리자 설정의 허용 테이블/객체를 기존 데이터셋 스냅샷으로 가져온다. Iceberg·Delta Lake·BigQuery·Athena·REST JSON API도 지원한다. 기본 연결 제한 시간 60초를 사용자별 요청에서 변경할 수 있다. SQLite·DuckDB·H2 JDBC·로컬 Iceberg·Delta의 실제 스냅샷을 검증했으며, 원격 DB/웨어하우스/IAM 자격증명과 JDBC 벤더 드라이버는 운영 환경의 별도 통합 시험이 필요하다. 원본 데이터 실시간 동기화·CDC는 제공하지 않는다.
