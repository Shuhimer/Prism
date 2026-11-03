# Prism 서비스 목표 대비 전체 프로젝트 검토

> **시점 기록:** 아래 검토·설계·측정 수치와 당시 미구현 항목은 작성 시점의 근거를 보존한다. 현재 기능·운영 계약은 [현행 문서 목록](README.md)을 기준으로 확인한다.


검토일: 2026-11-02 · 기준 커밋: `f92f153` · 검토 모델: GPT-6-Astra Medium

## 구현 후 상태 (2026-11-02)

이 문서의 원래 검토는 `f92f153`을 대상으로 한다. 아래 본문 결함 설명과 줄 번호는 당시 근거를 보존한 것이며, 현재 구현 상태는 이 표를 우선한다.

| 항목 | 현재 상태 | 실제 변경과 남은 범위 |
| --- | --- | --- |
| P1-01 회귀 | 수정·검증 | 표준화 공분산 해법 후 원단위 계수 복원. 큰 단위/작은 단위/상수열 회귀 테스트 |
| P1-02 NULL 범주 | 수정·검증 | typed JSON null 필터, NULL-safe 그룹 join, 표시 라벨 분리. 두 엔진 bar/stacked/box 클릭 검증 |
| P1-03 결과 위젯 | 핵심 흐름 구현 | summary/plot/table 위젯, 실행 ID 참조·서버 검증·새로고침 복원. 기존 차트 호환. snapshot은 연동 필터와 독립 |
| P1-04 실행 재사용 | 릴리스 구현 | JSON/HMAC 모델, 전체 행 snapshot/output, 재추론·lineage·attempt fencing. DBSCAN exact≤10,000행이며 새 데이터 predict 제외 |
| P1-05 공유 | 릴리스 구현 | 동일 workspace viewer/editor 및 외부 workspace 명시 viewer 초대·URL·회수. 보드 범위 query와 원본 API 격리. 익명 공개 제외 |
| P1-06 fan-out | 릴리스 구현 | 프런트 제한 + 서버 TTL cache/single-flight, shared scope 격리, 대표 동시 요청 실측. production SLA 인수는 blocked |
| P1-07 취소/큐 | 릴리스 구현 | 취소/fencing, 전역 cap, workspace lane quota·round-robin·예약·hard timeout. 공유 실행 개별 취소는 409 보호 |
| P1-08 업로드 | 릴리스 구현 | body cap·idle/total timeout·direct multipart 세션/서버 검증/중단. 실제 운영 CORS/IAM/ingress 인수 blocked |
| P1-09 저장복구 | 구현 | 일시오류 재시도·초안 fork. 자동 병합/실시간 공동편집은 별도 제품 기능 |
| P2-01/02 | 저장소 범위 구현 | dry-run/apply orphan GC·참조/active 보호·outbox 보존, tenant metrics/threshold alerts·전역 CLI·실제 격리 backup/restore. 자동 사용자 데이터 TTL·과거 S3 version·운영 HA/SLA는 별도 인수 |
| P2-03 migration | 구현 | v1→v3 ordered ledger와 재실행/기존 보드 보존 검증. 전체 local→cluster 이전·mixed-version rollback 제외 |
| P2-04 UX/구조 | 핵심 흐름 구현 | 모델 목록→새 데이터 추론→결과 차트, 외부 viewer, 운영 상태 UI. cross-dataset 키 전파·전체 접근성·번들 분할은 개선 backlog |

최신 검증: Polars 138/138, DuckDB 138/138 단위 통과; cluster 43건 첫 통과 + 시험 환경 수정 후 2건 재실행 통과(총45). 대표 부하 72/72 성공, npm test/build·Helm lint/template 통과. 최신 Docker non-root/read-only API/worker/dispatcher에서 chart·서명 모델·240행 재추론 smoke와 kubeconform 기본 리소스11개 검증 통과(KEDA CRD2개 제외).

완료 기준·최신 검증·운영 blocked 항목은 [GOAL](GOAL.md)을 우선한다. 모델·외부 공유·direct upload·운영 API는 README와 [운영 절차](operations.md)를 참고한다.

기존 개선 API는 `GET /api/analysis-runs`, `GET /api/analysis-runs/{id}`, `POST /api/jobs/{id}/cancel`, 보드 GET·sharing·members 경로다. 데이터셋/분석 실행은 기존 workspace 권한을 유지하며 보드별 ACL이 workspace 데이터 자체를 비공개로 바꾸지는 않는다. 공유 URL은 bearer 권한이 아니며 초대와 로그인이 필요하다.

변경 후 검증: 기본 백엔드 125 passed/12 skipped, 실제 PG/RabbitMQ/S3 통합 26 passed/1 skipped(브라우저 별도 실행), 프런트 TypeScript/Vite build 통과. 추가 최종 검증: DuckDB 전체 경로 126 passed/13 skipped(11.84초), 정확성+local 실행복원 테스트 8 passed(2.20초), 확장 Chromium E2E 1 passed(24.62초), npm test·최종 build·Helm lint/template 통과. 브라우저 테스트 선택자 2곳을 실제 접근성 이름에 맞게 교정한 뒤 통과했다. bundle 크기 경고는 남는다. 실 Kubernetes·운영 IdP/IAM·사용자 부하·복원 훈련을 통과했다고 주장하지 않는다.

## 최초 검토 당시 판단

현재 프로젝트는 **차트 중심의 공유 분석 워크스페이스와 분산 실행 기반**을 갖췄다. React 차트 편집, 9개 통계·ML 방법, Join/Pivot, PostgreSQL 공유 메타데이터, RabbitMQ/Celery 실행, S3 원본 보관, 대시보드 자동 저장 및 충돌 검출이 연결되어 있다. 차트 간 연동은 기본 ON이다.

그러나 목표인 “모든 분석 결과를 대시보드로 연결해 다수 사용자가 빠르게 탐색·공유”에는 세 가지 큰 간극이 있다. **통계·ML 결과를 위젯으로 저장할 수 없고, 공유는 워크스페이스 전체 공동 접근에 한정되며, 대시보드의 요청 수와 작업 제한·취소 정책이 맞물리지 않는다.** 여기에 작은 입력으로 재현한 회귀 수치 안정성과 결측 범주 충돌을 먼저 수정해야 한다. 기능 테스트 통과와 단일 작업 대용량 벤치마크를 운영 동시 사용자 SLA 충족으로 해석하면 안 된다.

검토는 제품 요구 충족, 코드·테스트·Helm·운영 문서 및 작은 재현 중심이다. 구현 코드는 수정하지 않았다. 실제 운영 IdP/IAM/TLS, 운영 데이터, 실 Kubernetes 클러스터, HA 장애 전환, 부하 시험, 백업 복원은 이번 검토에서 검증하지 않았다. 외부 인증 프록시와 관리형 DB·RabbitMQ·S3의 설정 부재를 저장소 자체의 인증 우회나 데이터 손실로 단정하지 않는다.

## 요구 충족표

| 서비스 요구 | 현재 판단 | 코드 근거와 남은 간극 |
| --- | --- | --- |
| 시각적 데이터 분석 | 대체로 구현 | 16개 차트, 필터, Join/Pivot, 전체 행 집계. `frontend/src/types.ts:5`, `backend/app/relational.py:11`, `backend/app/execution.py:20` |
| 통계·ML 실행 | 구현, 정확성 보완 필요 | 9개 방법, 명시적 sample, 대규모 K-Means/PCA 배치 처리. `analysis.py:21`, `sql_analysis.py:22`; 회귀 결함은 P1-01 |
| 모든 기능 결과를 대시보드에 연결 | 미충족 | Join/Pivot 결과는 dataset으로 차트화 가능. 통계/ML은 ChartConfig 위젯으로 연결 불가(P1-03) |
| 기본 interactive 대시보드 | 부분 충족 | `Dashboard.tsx:51`의 기본 ON, 항목·범위 선택과 AND 필터. 같은 dataset ID끼리만 연동(`:70`); 관계 데이터셋·통계 결과·공유 가능한 필터 상태는 별도 설계 필요 |
| 사용자 생성·수정 | 구현 | 다중 보드 생성, 이름·순서·너비·차트 편집. 서버 저장은 cluster, local은 localStorage |
| 사용자 공유 | 부분 충족 | 동일 workspace 공동 조회/편집. viewer/editor, 초대·공유 링크·회수·공유 URL 직접 진입 없음(P1-05) |
| 다수 사용자 안전한 동시 실행 | 기반 구현, 수용량 미검증 | 큐 분리, workspace admission, lease/fencing. 공정성·전역 제한·취소·대시보드 fan-out 보완(P1-06/07) |
| 빠른 정보 제공 | 미검증 | 결과 polling 700ms, 위젯마다 독립 job, 결과 캐시 없음. 사용자 수/데이터 크기/위젯 수별 p95 목표와 측정 필요 |
| 재현·지속 활용 가능한 분석 결과 | 부분 충족 | job payload/result는 PG 영속화. UI 복원·모델 artifact·전체 행 예측 데이터셋·버전 manifest 없음(P1-04) |
| 운영 가능한 배포·복구 | 기반 구현, 운영 인수 조건 미완료 | Helm/CI/리소스 제한/일부 probes 존재. 관측·GC·복원 훈련·버전별 migration 필요 |

이하 경로는 저장소 기준이며 줄 번호는 기준 커밋 기준이다. `backend/app/` 아래 파일은 본문에서 짧게 표기하는 경우가 있다.

## 이미 갖춘 기반과 유지할 설계

- `backend/app/cluster/auth.py:19`는 RS256/ES256, issuer/audience/sub/exp를 검증한다. workspace는 검증된 claim에서만 가져온다. repository 조회에 workspace 조건을 사용하고 S3 키도 해시 prefix를 검사한다(`repository.py:52,114,147`, `blobs.py:20,30`). 검토에서 cross-workspace 우회는 확인하지 못했다. IdP의 claim 발급 정책과 OIDC 프록시는 운영 신뢰 경계다.
- `repository.py:27`의 advisory lock으로 workspace 활성 작업 한도를 직렬화하고 job과 outbox를 같은 트랜잭션으로 저장한다. `dispatcher.py:9`는 SKIP LOCKED/publisher confirm, `queue.py:9`는 late ACK와 prefetch 1을 사용한다.
- `repository.py:63,75,82,98`의 claim/lease/fencing/재전달과 원자적 공개는 오래된 worker의 결과 덮어쓰기를 방지한다. 물리적 계산과 S3 업로드의 exactly-once 보장으로 확대 해석하면 안 된다.
- 보드 revision 비교는 유실 업데이트를 409로 막는다(`repository.py:152`). 브라우저도 충돌 시 초안을 유지한다(`useBoards.ts:50`). 실시간 공동 편집이나 충돌 병합까지 구현된 것은 아니다.
- S3 캐시는 ETag/VersionId/SHA 검증, allocation lock, read pin, LRU를 갖춘다(`blobs.py:54`). DuckDB는 메모리/임시 디스크/시간 제한을 적용하고 Polars는 streaming과 위험 쿼리 fallback을 사용한다. 단일 작업이 여러 노드의 메모리를 합쳐 사용하는 구조는 아니다.
- `backend/tests/cluster/test_cluster.py`에는 실제 인프라 기반 격리·revision·fencing·worker 죽음·broker 중단·admission·cache·브라우저 테스트가 있다. `.github/workflows/ci.yml`의 cluster job도 실제 통합 검증을 수행하도록 구성되어 있다.

## 우선순위 정의

- **P0**: 확인된 심각한 권한 침해·광범위 데이터 손실 또는 즉각적인 서비스 중단. 이번 범위에서 확정할 근거가 충분한 P0는 발견하지 않았다. 외부 공개 전에 P1-08의 ingress/body 제한과 인증 프록시 계약을 운영 인수 조건으로 확인해야 한다.
- **P1**: 핵심 서비스 요구 미충족, 재현된 결과 오류, 또는 정상 사용에서 발생 가능한 가용성·협업 문제. 첫 제품 완성/운영 준비 단계에서 처리한다.
- **P2**: 확장성·운영 성숙도·유지보수 개선. 운영 규모와 출시 시점에 따라 일부는 출시 조건으로 승격한다.

## P1 개선 항목

### P1-01. 단위 차이가 큰 설명변수에서 회귀 계수가 소실된다 — 재현된 정확성 결함

**근거:** `backend/app/sql_analysis.py:113–126`은 원시 변수의 공분산 행렬에 `np.linalg.pinv(matrix)`를 바로 적용한다. 변수별 스케일 차이로 행렬의 특이값 크기가 벌어지면 유효한 작은 방향이 제거된다. 공분산을 통한 normal-equation 방식은 조건수도 악화시킨다.

**트리거·영향:** 독립 표준정규 a,b 1,000행에 `x1=1e9*a`, `x2=b`, `y=a+b`를 넣었다. 기대 계수는 `[1e-9,1]`, 완전 선형 관계다. 현재 exact 경로는 x2 계수 `-2.017e-20`, R² `0.530755`, RMSE `1.003582`를 반환했다. 단위가 다른 금융액/횟수 등에서 잘못된 중요도·예측 품질 판단을 유도한다.

**해결:** 충분통계량 기반 경로를 유지하되 설명변수 표준화 후 안정적인 해법을 적용하고 원래 단위로 계수를 복원한다. 상수열·rank·조건수 진단을 제공한다. 심한 공선성에서 허용하는 의미와 경고를 정의한다.

**검증:** 아래 재현 및 단위 배율 변경 전후 예측 불변성, 상수열/중복열/큰 offset을 검사하고 QR/SVD 기준 결과와 비교한다. 표본 경로와 exact 경로는 분할 방식이 달라 metrics 수치 자체가 항상 같아야 하는 것은 아니다.

### P1-02. 실제 문자열 “(결측)”과 NULL 범주가 합쳐진다 — 재현된 정확성 결함

**근거:** `backend/app/polars_engine.py:52–58`, `backend/app/engine.py:42–54`는 NULL을 표시용 문자열 `(결측)`으로 치환해 집계/필터에 사용한다.

**트리거·영향:** `g=[NULL,'(결측)','A'], v=[1,10,100]`의 막대 합계에서 앞의 두 범주가 `(결측):11`로 합쳐짐을 재현했다. 클릭 연동 필터도 두 그룹을 함께 선택하여 결측 분석과 분포가 달라진다.

**해결:** 범주 키와 표시 라벨을 분리하고 typed value/null 조건을 API에 전달한다. 단순히 다른 sentinel 문자열로 교체하면 같은 문제가 반복된다.

**검증:** 두 엔진에서 NULL, 빈 문자열, 실제 `(결측)`, 숫자처럼 생긴 문자열의 집계·범례·클릭/피벗 경계조건을 검사한다.

### P1-03. 통계·ML 결과를 대시보드로 연결하는 계약과 UI가 없다 — 핵심 요구 미충족

**근거:** `frontend/src/types.ts:15`의 Widget은 datasetId+ChartConfig뿐이고 `main.tsx:100`의 저장도 차트만 생성한다. `Analysis.tsx:39–42`는 JSON/CSV 내보내기만 제공한다. 서버 `backend/app/main.py:212–231`도 각 widget을 ChartConfig로 검증한다.

**트리거·영향:** 회귀 계수/R², 검정 p-value, 군집 요약, PCA 결과를 얻어도 대시보드에 담을 수 없다. 사용자가 탭/파일을 오가며 결과를 조합해야 하므로 핵심 가치가 끊긴다.

**해결:** 버전이 있는 구분형 Widget 스키마(`chart`, `metric`, `table`, `analysis_plot`, `text`)와 `analysis_run_id` 참조를 만든다. 모든 결과 화면에 “대시보드에 추가”를 제공한다. snapshot 결과 표시와 현재 필터로 재실행을 명시적으로 구분하고, 모델을 클릭할 때마다 암묵적으로 재학습하지 않는다. 데이터 탐색/Join/Pivot/분석 각각의 결과가 최소 한 위젯으로 연결되는 공통 결과 계약을 만든다.

**검증:** 9개 분석 방법 각각 결과 저장→새로고침→다른 사용자 조회→다운로드를 E2E 검증한다. 오래된 결과/실패/권한 상실 상태도 보여주며 기존 ChartConfig 보드 migration을 검증한다.

### P1-04. job 영속화는 있으나 분석 실행 이력·모델·전체 행 결과를 재사용할 수 없다

**근거:** `cluster/db.py:23–28`, `operations.py:19–22`는 payload/result JSON을 보관한다. 그러나 공개 job 응답은 payload를 반환하지 않고 목록은 최근 20개만 반환하며 분석 결과를 제거한다(`repository.py:46–60`). `Analysis.tsx:11,18–19` 결과는 컴포넌트 상태다. `analysis.py:144–168`, `sql_analysis.py:141–183`은 모델을 메모리에서 사용한 뒤 표·최대 5,000개 점만 반환하고 군집 행 테이블은 1,000행으로 제한한다.

**트리거·영향:** 페이지 이동 뒤 실행을 다시 열거나 전체 행 군집/이상치 결과를 다른 데이터와 join하고, 같은 모델을 새 데이터에 적용하는 흐름이 없다. job ID를 아는 API 사용자는 저장된 JSON을 조회할 수 있으므로 “결과가 모두 휘발된다”는 평가는 틀리다.

**해결:** job과 별도의 AnalysisRun에 dataset snapshot/lineage, 전처리, seed, 선택 필터, 코드·라이브러리 버전, 알고리즘/근사 여부, 학습/평가 범위를 기록한다. 전체 행 score/cluster/embedding은 Parquet 파생 dataset으로 저장한다. 원본의 안정적 row ID를 보존하고, 필요한 모델/스케일러 artifact를 버전 관리한다. 큰 JSON 대신 artifact 참조를 사용한다. `source_row`가 유효 행 처리 순서인 현재 배치 결과를 원본 row ID로 오해하지 않도록 한다.

**검증:** 실행 목록 pagination·복원, 동일 snapshot 재실행, 원본 행과 결과 join, 재시도 시 artifact 단일 공개, 라이브러리 버전 변경 시 재현성 경고를 검사한다. 현재 fixed seed만으로 모든 병렬 scan/배치 순서의 비트 단위 재현성을 보장한다고 주장하지 않는다.

### P1-05. 공유 단위가 workspace 전체이며 읽기 전용 공유·링크·권한 회수가 없다

**근거:** `cluster/db.py:40–42` 보드는 actor만 기록하고 owner/ACL이 없다. `repository.py:147–160`은 workspace만으로 읽기/쓰기를 허용한다. `main.py:218–231`은 목록/PUT뿐이다. `frontend/src/main.tsx:98–107`의 보드 선택은 로컬 상태이며 공유 주소/라우팅이 없다.

**트리거·영향:** 동료에게 보드 하나만 보여주거나 viewer로 초대할 수 없다. 같은 workspace 멤버는 보드를 편집할 수 있다. 이것은 현재 공동 워크스페이스 모델의 한계이며 JWT 격리 우회는 아니다.

**해결:** private/workspace/shared 범위와 owner/editor/viewer를 정의하고, 사용자·그룹 초대 및 보드 URL을 제공한다. 선택적으로 만료/회수 가능한 고엔트로피 공유 링크를 추가한다. 보드의 권한이 데이터셋·분석 결과·export 접근으로 어떻게 이어지는지 일관된 정책을 만든다. 공개 링크는 별도 opt-in으로 설계한다.

**검증:** 직접 API 호출을 포함한 역할별 read/write/export, 타 workspace 참조, 회수·만료·중첩 데이터 의존성, URL 직접 진입 테스트. 링크를 숨기는 UI만으로 권한을 구현하지 않는다.

### P1-06. 대시보드 fan-out과 작업 한도 때문에 정상 화면 일부가 실패할 수 있다

**근거:** `main.py:214`는 100개 위젯을 허용한다. `Dashboard.tsx:19–24`는 위젯마다 즉시 POST하고 필터 변경 때 다시 실행한다. `repository.py:38–39`의 기본 활성 job 한도는 workspace당 20이며 chart/query도 포함된다. `frontend/src/api.ts:42–54`는 job당 700ms polling을 수행한다. `Builder.tsx:21`은 250ms debounce가 있지만 Dashboard에는 동일한 조절이 없다.

**트리거·영향:** 작업 완료가 늦은 동안 20개보다 많은 위젯을 열거나 동일 workspace 여러 사용자가 보드를 열면 이후 요청이 429가 된다. 빠른 필터 조작도 동일하다. 이미 실패한 위젯은 작업 여유가 생겨도 자동 회복되지 않는다. 정확한 발생률/지연은 부하 시험이 필요하지만 요청·제한의 불일치는 코드상 명확하다.

**해결:** 보드 단위 query batch/coalescing, 화면에 보이는 위젯 우선 실행과 브라우저 동시성 제한, snapshot+정규화 spec+권한 범위 기반 결과 캐시, 같은 요청의 single-flight를 도입한다. 서버 429의 Retry-After와 취소 가능한 backoff, 적응형 polling 또는 SSE를 제공한다. 차트 색/제목 변경은 데이터 재집계를 피하도록 query spec과 presentation을 분리한다.

**검증:** 느린 worker에서 30개 위젯·여러 사용자·빠른 연속 필터를 실행해 최종 필터 결과만 표시되는지, 대기 후 모든 위젯이 회복하는지 검증한다. warm/cold cache 별 first-widget/complete-board p50·p95·p99, 429·오류율, 큐 대기와 실행 시간을 분리 측정한다.

### P1-07. 사용자 취소와 workspace 간 공정 실행·실행 자원별 재시도 정책이 없다

**근거:** `api.ts:42`, `Dashboard.tsx:23`, `Analysis.tsx:16`의 AbortController는 HTTP/polling만 중단한다. DB status는 queued/running/succeeded/failed뿐(`cluster/db.py:28`)이고 취소 endpoint가 없다. `queue.py:32–37`에서 heartbeat 실패/소유권 상실은 갱신 스레드만 종료하며 계산을 즉시 중단하지 않는다. hard timeout은 기본 3,600초, attempt 기본 3회다(`queue.py:15`, `repository.py:41,98`). workspace 활성 작업 수 제한은 있으나 글로벌 제한/공정 스케줄링은 없다.

**트리거·영향:** 이미 쓸모없어진 필터 조회나 사용자가 떠난 학습도 worker와 quota를 점유한다. OOM/강제 종료 작업은 동일 자원에서 반복 시도될 수 있다. 많은 workspace 또는 무거운 작업을 가진 workspace가 공유 큐를 채우면 interactive 지연이 증가할 수 있다. fencing은 결과 무결성을 지키지만 계산 낭비까지 막지 않는다.

**해결:** cancel_requested/cancelled와 lease/fence를 결합하고 실행 프로세스 단위로 안전하게 종료한다. queued 작업 취소·superseded 조회 제거부터 구현한다. interactive/batch별 실행 예산, tenant running quota/공정 admission, 전역 backlog cap, 자원 부족과 일시적 네트워크 오류를 구분한 재시도를 설계한다. 현재 broker 연결 손실 시 Celery의 task 취소 설정은 유지한다.

**검증:** 취소와 완료 경합, 취소 후 dataset 미공개, heartbeat 상실 후 stale 계산 종료, OOM 반복 억제, 한 tenant 과부하 상황에서 다른 tenant 응답시간을 검증한다.

### P1-08. 업로드 크기 제한이 multipart 임시파일 생성 뒤 적용된다

**근거:** `main.py:58–65`는 FastAPI UploadFile 파싱 뒤 `blobs.stage_upload`를 호출하고 실제 제한 검사는 `blobs.py:121–125`에서 수행한다. `auth.py:53–57`은 `/api/datasets` 동시 업로드 수만 제한한다. `/api/analyze`도 UploadFile을 받지만 이 semaphore 대상이 아니다(`main.py:47`, `ingestion.py:63`). ingress template은 annotations를 전달할 뿐 필수 request-body 제한을 정의하지 않는다(`deploy/helm/prism/templates/ingress.yaml:6`). API scratch 기본 8GiB다(`values.yaml:30–32`).

**트리거·영향:** 프록시에 적절한 크기 제한이 없으면 한 개의 초과 multipart 요청도 endpoint가 413을 반환하기 전에 임시 디스크를 소비할 수 있다. chunked body나 여러 file part도 고려해야 한다. 인증은 적용되므로 비인증 원격 공격이 확인된 것은 아니며 실제 ingress 설정에 따라 완화될 수 있다.

**해결:** ingress와 ASGI 수신 단계에서 총 body byte를 제한하고 Content-Length 없는 요청도 카운트한다. multipart part 수/파일 수, 업로드 시간/최소 전송률, workspace 저장 용량을 제한한다. 대용량은 권한 검증된 presigned multipart direct-upload+완료 검증을 도입해 API pod spool을 줄인다. legacy `/api/analyze`에도 같은 보호를 적용하거나 운영 노출을 중단한다.

**검증:** Content-Length 정상/허위/없음, chunked, multi-file, slow upload, 중도 연결 해제에서 제한 도달 즉시 중단·임시파일 정리·API 가용성을 검사한다. 실제 ingress 제한과 안내하는 5GiB 업로드 계약이 일치해야 한다.

### P1-09. 일시적 자동 저장 오류가 영구 중단으로 남고 협업 복구 경로가 수동이다

**근거:** `frontend/src/useBoards.ts:38–53`은 409뿐 아니라 모든 네트워크/5xx/검증 오류에서 `paused.current=true`를 설정하고 재개 기능을 제공하지 않는다. `:15–30`은 최초 한 번만 서버 보드를 읽는다.

**트리거·영향:** 순간 통신 오류 한 번 이후 추가 편집이 저장되지 않는다. 충돌 초안은 화면에 남지만 JSON 내보내기→새로고침 안내뿐이고 JSON 가져오기/병합 UI가 없다. 새로고침으로 서버 복귀 시 사용자가 수동 보관한 변경을 재적용해야 한다. 다른 사용자의 변경은 자동으로 들어오지 않는다.

**해결:** HTTP 상태를 보존한 API 오류 타입, 일시 오류 재시도/수동 재개, 변경 초안의 안전한 복구, 409에서 서버본과 내 초안 비교·복제/병합을 제공한다. 필요하면 revision polling/SSE와 presence를 추가한다. CRDT 도입보다 낙관적 잠금 UX 완성이 우선이다.

**검증:** 저장 중 연결 끊김→복구, 409, 422, 저장 응답 직전 다음 편집, 탭 닫기/재접속, 두 사용자의 별도 위젯 수정·동일 위젯 수정에서 무음 손실이 없는지 확인한다.

## P2 개선 항목

### P2-01. S3/메타데이터 보존과 GC, 대용량 cache 예산을 제품 계약으로 만든다

**근거:** `blobs.py:36,118`은 매번 새 객체를 생성하고 `main.py:63–64`는 업로드 후 admission/idempotency를 검사한다. 따라서 거절/중복 요청도 미참조 업로드를 남길 수 있다. `repository.py:82–95`와 DB 스키마에는 outbox/job/exports 정리 정책이 없다. `blobs.py:69–92`는 전체 객체를 로컬로 받고 한 allocation lock 안에서 다운로드한다. 기본 cache 8GiB는 작업 중 pin된 모든 입력의 합에 적용된다.

**트리거·영향:** 장기간 사용하면 JSON job/outbox와 객체 비용이 누적된다. 큰 파일 하나 또는 여러 원본을 사용하는 join은 507로 실패할 수 있고 cold download가 임계경로가 된다. CSV 입력을 pin한 채 변환 Parquet를 profile하는 동안 두 객체가 예산을 함께 소비할 수 있다. 대용량 1억행 지원이 임의 파일 크기 지원을 뜻하지 않는다.

**해결:** workspace bytes quota, 결과/export TTL, 참조 그래프 기반 mark/sweep GC(유예기간·진행중 job·S3 version 고려), 완료 outbox 정리, 실패 attempt scratch 청소를 구현한다. cache/input/output/spill 예산을 사전 안내하고 재사용 가능한 객체 키/업로드 세션을 설계한다. remote range scan/partition manifest는 실제 cold-read 병목 측정 뒤 도입한다.

**검증:** 중복 upload/429/worker kill 뒤 orphan 회수, 참조 중 객체 보호, 복원 시 GC 정지, cache 경계·동시 pin·큰 변환·join의 디스크 최대 사용량. hard kill은 `queue.py:51`의 finally를 실행하지 못할 수 있으므로 살아 있는 pod의 오래된 work 디렉터리도 검사한다.

### P2-02. 운영 관측·readiness·HA 배치와 복원 훈련을 완성한다

**근거:** `main.py:191` readiness는 DB schema/S3를 확인한다. worker readiness는 시작 marker 파일이고 broker 재연결 상태를 갱신하지 않는다(`queue.py:56–74`, `deployments.yaml:47–56`). dispatcher에는 loop 진척 probe가 없다. templates에는 PDB/topology spread/NetworkPolicy/서비스 metrics 구성이 없다. `docs/cluster.md`는 외부 HA/백업 필요성을 명시하지만 복원 실행 절차·시험 기록은 제공하지 않는다.

**영향:** 프로세스가 살아 있지만 큐 소비/dispatch가 멈춘 상태를 pod Ready만으로 놓칠 수 있다. 같은 노드의 replica 동시 소실, 장애 탐지 지연, DB와 S3 복원 시점 불일치를 실제 운영에서 검증해야 한다. 외부 플랫폼이 이미 담당하는 기능은 중복 구축하지 않는다.

**해결:** request/job/workspace correlation, queue age·outbox oldest age·lease expiry·attempt·429·OOM·cache miss·disk 사용률, 단계별 latency histogram, SLO 알림을 제공한다. worker 소비 상태/dispatcher 진척을 관측하되 일시 외부 장애 때문에 무한 restart하지 않도록 설계한다. PDB/분산배치/IAM/network 정책을 환경별로 제공한다. PostgreSQL PITR+S3 version 보존의 RPO/RTO, 복원 순서와 참조 검사를 runbook으로 만든다.

**검증:** DB/S3/broker 중단 및 회복, dispatcher 정지, 노드 drain, secret 교체, 빈 환경으로 backup restore 후 보드/분석/export 접근. 실제 클러스터에서 실시하며 기존 로컬 Docker 통합 테스트를 HA 증명으로 대체하지 않는다.

### P2-03. 버전별 스키마·보드·결과 migration과 배포 호환성을 도입한다

**근거:** `cluster/db.py:21–54`는 `CREATE TABLE IF NOT EXISTS`와 version=1 생성/확인만 수행한다. Helm migration hook(`templates/migrate.yaml:5–8`)은 있지만 기존 구조를 변경하는 버전별 절차는 없다.

**영향:** 지금 v1을 신규 설치하는 것은 가능하다. 앞으로 ACL·AnalysisRun·cancel 상태를 추가할 때 CREATE IF NOT EXISTS만으로 기존 설치가 갱신되지 않으며 롤링 배포의 신구 worker payload 호환도 필요하다.

**해결:** Alembic 또는 명시적 ordered migration, expand/backfill/contract, DB·widget·job payload 버전, 오래된 queued job 처리 정책을 도입한다. 백업/롤백 및 local→cluster 데이터·보드 ID 매핑 이전 도구를 준비한다.

**검증:** 빈 DB와 이전 버전 DB upgrade, migration 중단/재실행, 신구 API/worker 동시 실행, 이전 보드 import, 오래된 job 재전달을 확인한다.

### P2-04. interactive 의미·통계 설명·프런트 구조를 다듬는다

**근거:** `Dashboard.tsx:70`의 연결은 같은 dataset ID로 제한된다. `Analysis.tsx:45`의 exact UI와 `sql_analysis.py:44,91`의 근사 분위수/증분 모델 사이에는 notes가 있으나 명시적 결과 배지 계약이 약하다. `frontend/src/main.tsx`, `Dashboard.tsx`, `style.css`와 일부 Python 모듈은 긴 한 줄에 많은 책임을 모은다. 프런트 빌드의 JS 번들은 약 1.04MB(압축 346KB)이고 chunk 경고가 있다.

**영향·해결:** dataset 관계를 넘는 연동은 명시적 키 매핑·필터 전파 정책부터 정의하고 날짜/전역 필터·URL 필터 상태를 추가한다. approximate/sample/truncated/학습평가를 결과 배지와 다운로드 manifest에 일관되게 표시하고 통계에 효과크기·신뢰구간·검정 가정 설명을 필요에 따라 보강한다. JSX/쿼리·서비스 책임을 나누고 formatter/lint, API 스키마 기반 타입, 차트 모듈 지연 로딩을 적용한다.

**검증:** 접근성 키보드/포커스, 모바일, no-data/partial/error 상태, 색상 외 선택 표시, initial load 측정, 관계 필터 정합성, 표본/근사 설명이 화면과 export에서 일치하는지 확인한다. 번들 크기만으로 현재 사용자 지연을 확정하지 않는다.

## 단계별 실행 계획

| 단계 | 산출물 | 완료 기준/선행 관계 |
| --- | --- | --- |
| 0. 정확성·경계 확립 | P1-01/02 수정, 업로드 총 body 제한, SLO·대표 workload 정의 | 단위 불변 회귀/NULL 범주 회귀 테스트 통과. ingress 포함 초과 요청 조기 차단. 사용자수·위젯수·데이터 크기별 목표 합의 |
| 1. 결과를 제품 객체로 만들기 | AnalysisRun 및 artifact/lineage 스키마, migration, 실행 목록·복원, 공통 Widget | 9개 방법 결과가 보드에 저장/복원되고 전체 행 모델 결과를 dataset으로 재사용. 기존 차트 보드 호환 |
| 2. 공유와 협업 완성 | 보드 라우팅·owner/editor/viewer·초대/링크, 데이터 의존 권한, 충돌 복구 | 역할별 API 음성 테스트, 링크 회수, 두 사용자 편집·연결 복구 E2E 통과 |
| 3. 다중 사용자 응답성 | fan-out 제한/중복 병합·결과 캐시·취소·공정 quota·적응 polling | cold/warm, 10/50/100 동시 사용자(후보 규모) × 5/20/50 위젯 부하에서 합의된 p95·오류율 충족. 단계별 지연과 자원 최대치 보고 |
| 4. 운영 인수 | metrics/alert, GC·quota·보존, backup/restore·migration runbook, Helm 환경별 강화 | DB/S3 일관 복원·RPO/RTO 확인, 노드/worker/broker 장애 회복, 장시간 soak에서 backlog·디스크·객체 수의 안정성 확인 |

규모 숫자는 권장 시험 축이며 현재 수용량 주장이나 확정 SLA가 아니다. 한 번에 분산 쿼리 엔진으로 갈아타기보다 현재 worker 경계를 유지하며 측정된 병목을 줄이는 편이 합리적이다. 한 작업이 단일 pod 한계를 지속적으로 넘는 실제 workload가 확인될 때 원격 scan/partition·사전 집계 또는 분산 계산 엔진을 비교한다.

## 검증 기록과 재현

검토 중 프런트 `npm run build`(TypeScript + Vite)는 통과했다. 위 번들 경고가 있었으며 브라우저 사용자 지연 측정은 아니다. 백엔드 `.venv/bin/python -m pytest backend/tests -q`는 **108 passed, 8 skipped, 7 warnings (7.35s)**였다. 기본 엔진은 Polars이며 이번에 별도 DuckDB 전체 매트릭스는 재실행하지 않았다. 8개 skip은 opt-in cluster 테스트다. 최초 제한된 sandbox 실행은 TestClient 구간에서 멈추어 해당 프로세스를 종료하고, 허용된 네트워크 접근 옵션으로 재실행해 통과했다. 경고는 TestClient httpx 및 DuckDB fetch_record_batch deprecation이며 기능 실패가 아니다. opt-in cluster, 실제 Kubernetes, 부하·HA·복원 테스트와 1억행 벤치마크는 이번 검토에서 재실행하지 않았다. 기존 문서의 통과 기록은 기존 증거로만 참조했다.

`docs/scale-validation.md`의 기존 100,000,001행 시험은 4열/약 107.6MB 반복 패턴 합성 Parquet, 4vCPU/16GiB, 단일 실행이며 네트워크 업로드를 포함하지 않는다. 이를 다중 사용자 대규모 파일/모든 ML 알고리즘의 SLA로 확대하지 않는다.

회귀 결함은 저장소 루트에서 다음 작은 입력으로 재현했다(임시 디렉터리만 사용).

```python
import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from app import storage, sql_analysis
from app.analysis import AnalysisConfig
rng = np.random.default_rng(42)
a, b = rng.normal(size=1000), rng.normal(size=1000)
with tempfile.TemporaryDirectory() as folder, storage.use_catalog(Path(folder) / 'c.sqlite3'):
    d = storage.save('scaled', pd.DataFrame({'x1': a * 1e9, 'x2': b, 'y': a + b}))
    r = sql_analysis.run(d['id'], AnalysisConfig(method='regression', features=['x1', 'x2'], target='y'))
    print(r['tables'][0]['rows'], r['metrics'])
```

실행 인터프리터는 `.venv/bin/python`이다. NULL 충돌은 동일한 임시 catalog에서 `storage.save`에 `pd.DataFrame({'g':[None,'(결측)','A'],'v':[1,10,100]})`를 저장하고 `execution.chart(id, ChartConfig(kind='bar',x='g',y='v',aggregation='sum'))`를 호출해 `(결측):11`을 확인했다. 기존 테스트에 없는 사례를 발견하기 위한 재현이며 영구 테스트/구현 변경은 이번 검토 범위에서 하지 않았다.
