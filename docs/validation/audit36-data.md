# 36개 영역 반복 점검: 데이터 02–06

기준 커밋 `638db15`, 현재 작업 트리. 이번 실행에서 새로 시작한 점검이며 이전 완료 기록을 승계하지 않는다. 각 번호 라운드는 해당 기능 전체의 정상·입력 경계·실패/취소·동시성/권한·실제 UI·문서를 한 차례 검토하는 단위다. 테스트·UI·문서 각각을 별도 라운드로 세지 않는다. 새 제품 수정이 있으면 연속 무개선은 0, 이후 온전한 라운드가 3회 연속 무개선일 때 종료한다.

사설 빌드 `/tmp/audit36-data-dist`, 격리된 loopback API/임시 SQLite/합성 데이터만 사용했다. `frontend/dist`와 사용자 데이터는 사용하지 않는다. 실행 도구는 `tools/audit36_data_browser.py`이며 `--domain ID --round N --output PATH`로 실행한다. UI 실패를 주입한 부분과 실제 서버 계산·저장을 구분한다.

| 영역 | 라운드 | 연속 무개선 | 상태 |
| --- | --- | --- | --- |
| 02 데이터 관리·파일·자료형 | 4 | 3 | 종료 |
| 03 연결자 설정·JDBC | 4 | 3 | 종료 |
| 04 SQL 데이터셋 | 9 | 3 | 종료 |
| 05 데이터 탐색 | 별도 장부 | 별도 장부 | statistics 담당 인계 (`audit36-exploration.md`) |
| 06 공통 테이블 | 별도 장부 | 별도 장부 | mining 담당 인계 (`audit36-tables.md`) |

## 02 데이터 관리·파일·자료형

각 라운드의 전체 체크리스트: 파일/결측·자동/수동 자료형, 원천 불변·생성 계보, 관리 목록/SQL 등록, 삭제 영향·취소·차단·복구, 권한/작업 사전 검사, 실패 후 재시도·중복, 실제 라이트/다크·모바일·키보드 UI, 사용 안내 문서. 매 라운드 서버 계약 79건을 새로 실행했고 실제 관리·삭제·자료형 보정 화면도 새 API에서 실행했다. 표의 79를 중복 합산해 고유 테스트 수로 표현하지 않는다.

| 라운드 | 집중 재검토와 전체 범위 검증 | 발견/반영 | 실행 근거 | 연속 무개선 |
| --- | --- | --- | --- | --- |
| 1 | 관리·SQL 등록·삭제/복구 전체 UI, 모든 타입/원천 보존·계보/권한 계약. 서버 저장 성공 후 후속 조회 실패를 추가 점검 | **결함**: 자료형 보정이 이미 생성된 뒤 목록 갱신 실패 시 저장 버튼을 유지해 중복 생성 가능. 결과 조회 실패도 같은 문제. 생성 ID를 먼저 보관하고 기존 결과 확인으로 복구, 완료 설정 잠금·동기 중복 방지 적용 | `/tmp/audit36-data/02/r1`, `/tmp/audit36-data/02/r1-refresh`; 계약 `/tmp/audit36-data-02-contracts.log` 79통과. 실패 주입 후 생성 ID는 실제 서버에 존재함을 확인 | 0 |
| 2 | 전체 체크리스트 재검토. 41행/결측 숫자, DOUBLE→문자. 목록 갱신만 실패시킨 뒤 기존 결과 확인. 생성 POST 1회·생성 데이터셋 1개·원본 숫자형/계보 보존, 설정 잠금 확인 | 새 개선 없음 | `/tmp/audit36-data/02/r2`; 계약79통과(`/tmp/audit36-data-02-r2-contracts.log`) | 1 |
| 3 | 전체 체크리스트 재검토. 42행 fixture. 생성 직후 **결과 데이터셋 GET** 실패시킨 뒤 ID로 재조회. 목록 실패와 다른 경로에서 재생성 없이 복구. 모든 타입 경계·삭제·권한 회귀 | 새 개선 없음 | `/tmp/audit36-data/02/r3`; 계약79통과(`/tmp/audit36-data-02-r3-contracts.log`) | 2 |
| 4 | 전체 체크리스트 재검토. 43행·결측, 모바일 목록/상세·초점·취소·연쇄 삭제와 복구, 자동/수동 타입 안내·원천 불변·계보 및 실패 복구를 다시 실행. 현재 코드/캡처/안내 일치 확인 | 새 개선 없음 | `/tmp/audit36-data/02/r4`; 계약79통과(`/tmp/audit36-data-02-r4-contracts.log`), TypeScript 검사 통과 | 3 → 종료 |

R1 자동화의 예전 한국어 선택자 및 일회 실패를 백그라운드 조회가 먼저 소비한 문제는 테스트 준비 오류다. 실제 제품 발견이나 별도 라운드로 세지 않았다. 완성된 R1 실패 주입은 복구 버튼이 없음을 재현했고, 이후 각 라운드는 실제 서버가 생성한 결과에 대해 복구했다.

### 02 동작과 UX 근거

1. 원천 목록/SQL 등록 — 정상. 원천/생성 태그, 새 SQL 테스트 후 확정 등록, 파일 교체 데이터셋 상태를 확인했다.
2. 보정 미리보기/저장 — 개선. 저장 성공 후 후속 조회 실패를 변환 실패와 구분하고 설정을 잠근다. **생성 데이터셋 확인**을 다시 눌러 같은 결과를 연다. 서버 작업은 창을 닫아도 계속될 수 있으며 기존 안내를 유지한다.
3. 삭제/복구 — 정상. 실제 하위 데이터셋·위젯 영향, 체크박스·취소·차단 안내·명시적 복구를 검사했다.
4. 모바일/키보드 — 정상. 390px 가로 넘침 없음, 상세에서 목록 복귀 초점·Esc 및 수정 폼을 확인했다. 전체 스크린리더 인증은 아니다.

![R1: 생성 후 조회 실패인데 저장 버튼이 남던 상태](../images/audit36-data/02-r1-created-error-before.png)
![R2: 생성 결과 확인으로 복구](../images/audit36-data/02-r2-created-recovery.png)
![R3: 결과 읽기 실패에서도 보관된 생성 ID로 복구](../images/audit36-data/02-r3-read-recovery.png)
![R4: 모바일 상세](../images/audit36-data/02-r4-mobile.png)

서버 계약 명령(매 라운드 동일 범위, 새 tmp fixture):

```bash
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest \
  backend/tests/data/test_type_inference.py \
  backend/tests/data/test_dataset_catalog.py \
  backend/tests/data/test_dataset_service.py \
  backend/tests/accounts/test_assets.py \
  backend/tests/accounts/test_model_cascade.py -q
```

권한 검사는 서버의 계정/워크스페이스·작업 공개 계약이며 local UI는 관리자 모드다. 외부 인증·실제 여러 Pod 운용 환경은 별도 클러스터 영역에서 통합 인수한다. 작은 데이터/300+컬럼 입력 계약을 검증한 것이며 1억 행 성능 인수가 아니다.

## 03 연결자 설정·JDBC

전체 체크리스트: 연결 종류·URI/테이블/비밀값·1–3600초 제한, 관리자/워크스페이스·write-only 비밀값, revision/비활성/삭제 보호, SQLite 파일 등록·교체·같은 파일 재선택, SQL 입력 연결, 오류/재시도·취소·미저장 입력, 실제 데스크톱/390px UI, optional driver/배포 문서. 매 라운드 서버 53건을 새로 실행했다. JDBC는 승인 JAR/클래스 경계 계약을 검사하며 실제 H2/JDBC SQL 추출은 아래04의 통합 실행으로도 확인한다. 모든 공급자의 실제 DB 인증을 주장하지 않는다.

| 라운드 | 전체 범위 및 새 검토 가설 | 발견/반영 | 근거 | 연속 무개선 |
| --- | --- | --- | --- | --- |
| 1 | 실제 연결 추가→파일 등록→SQL 연결→revision 변경→미리보기 폐기→동일 파일2회 교체, 53개 서버 계약 및 문서. 미저장 연결의 설정 닫기/탭 이동, 카탈로그 실패 복구 추가 확인 | **결함2건**: 상위 설정에서 연결 초안/대기 상태를 몰라 입력을 잃음 → 공통 SettingsDraftContext 연동(root 구현과 연결). 카탈로그 재조회 성공 후 과거 오류가 남음·오류 중 가짜 로딩 → 오류 초기화/조회 잠금/최신 응답 판별/정확한 로딩 표시 | `/tmp/audit36-data/03/r1`, `catalog-error-repro2`; 서버53통과. retry후 alert1개가 남는 실패를 실제UI로 재현 | 0 |
| 2 | 전체 체크리스트 재검토. 새 카탈로그 성공/오류/재조회, 설정 닫기 계속편집·탭 버리기·닫기 버리기, 실제 파일교체1→3→4행·revision 폐기 | 새 개선 없음 | `/tmp/audit36-data/03/r2`, `/tmp/audit36-data-03-r2-contracts.log` 53통과, 순수 연결 폼4통과 | 1 |
| 3 | 전체 체크리스트 재검토. 0/3601/1.5 timeout 사전 차단·파일 선택 초안 버리기 시 native input 초기화 추가 확인, revision/자격증명·워크스페이스·파일 교체 회귀 | 새 개선 없음 | `/tmp/audit36-data/03/r3`, `/tmp/audit36-data-03-r3-contracts.log` 53통과 | 2 |
| 4 | 전체 체크리스트 재검토. 새 서비스·DB 파일로 정상/실패/재시도·설정 이동·권한·두번 파일 교체·모바일 UI·문서 재확인 | 새 개선 없음 | `/tmp/audit36-data/03/r4`, `/tmp/audit36-data-03-r4-contracts.log` 53통과 | 3 → 종료 |

1. 연결 폼·파일 교체 — 정상. 명시적 revision, 파일 재선택 초기화, 성공 데이터를 유지하는 갱신을 확인했다.
2. 설정 이동 — 개선. 연결 텍스트·선택 파일이 미저장일 때 닫기/다른 탭에서 확인하고 유지·버리기를 선택한다.
3. 카탈로그 장애 — 개선. 실제 오류와 로딩을 구분하고 명시적 재조회 성공 시 오류를 제거한다.
4. 접근성·배포 한계 — 실제 검색/타입 선택·모바일 넘침/포커스를 확인했다. 서버의 비밀값·권한 계약을 검사했다. 공급자 JAR·외부 계정/네트워크의 실접속과 전체 스크린리더 인증은 별도다.

![R1 카탈로그 실패](../images/audit36-data/03-r1-catalog-error.png)
![R2 연결 미저장 변경 확인](../images/audit36-data/03-r2-unsaved-close.png)
![R2 카탈로그 재조회 복원](../images/audit36-data/03-r2-catalog-recovered.png)

```bash
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest \
  backend/tests/data/test_connection_registry.py \
  backend/tests/data/test_connector_identity_boundary.py \
  backend/tests/data/test_connectors.py \
  backend/tests/data/test_database_files.py -q
node --test frontend/tests/data/connectionForm.test.mjs
```


## 04 SQL 데이터셋

각 라운드 전체 체크리스트: 관리자 허용 연결/테이블과 권한, SQL·타입별 매개변수·현재 날짜/상대 날짜·시간대·제한 시간, 100행 미리보기 후 명시적 최종 확정, 0행/오류·취소·재시도·중복 방지, 연결 변경/빌드 중 동시성, 온라인/스냅샷과 파일 DB, 증분 키/워터마크·행수/기간 보관·원본 변경 후 재갱신, 실제 라이트/다크/390px·도움말·초점 UI, 관련 사용자/개발 문서. SQLite는 실제 업로드 파일, JDBC는 H2 2.3.232의 실제 PreparedStatement/파일 DB를 사용한다. UI 실패 후 재시도 검사는 첫 빌드 실패와 결과 읽기 실패를 주입하되 이후 실제 서버 결과·등록 개수를 검사한다.

| 라운드 | 전체 범위 및 추가 검토 가설 | 발견/반영 | 실행 근거 | 연속 무개선 |
| --- | --- | --- | --- | --- |
| 1 | 전체 체크리스트 및 다른 관리자에 의한 연결 변경. 테스트 후 로컬 이벤트 없이 파일 revision1→2 교체 후 확정 | **결함**: 미리보기와 다른 연결 설정으로 최종 등록 성공200. preview의 `connection_revision`을 최종 `expected_connection_revision`으로 전송, 서버 사전/추출후·등록 트랜잭션 검사409 추가. 기존 API에는 optional, 온라인 예약에 영구 저장하지 않음 | `/tmp/audit36-data/04/r1-repro`, `/tmp/audit36-data-04-repro.log` 실제200 재현. 서버97통과1skip | 0 |
| 2 | 전체 체크리스트. 수정 후 실제 SQLite409→새로고침→재테스트2행·H2 등록/증분·실패복구·UI·서버계약. 실제 프로세스 종료 로그 추가 점검 | **결함**: JDBC 작업이 PASS여도 API 종료 시 Java 신호 처리와 Python GIL 충돌로 Fatal Python error. 세 JDBC 진입점의 JVM 시작을 공통 잠금+`-Xrs`, `interrupt=False`로 통합 | `/tmp/audit36-data/04/r2`; 초기 JVM fatal 로그와 수정후 종료 로그 비교. 서버97통과1skip | 0 |
| 3 | 전체 체크리스트 재실행. 공유 JVM 시작8스레드 계약 추가, 실제 H2 API 정상 lifespan 종료·fatal 없음 확인. revision guard가 향후 파일 revision3 정상 갱신을 막지 않음 | 새 개선 없음 | `/tmp/audit36-data/04/r3`, `/tmp/audit36-data-04-r3-final.log`, 서버98통과1skip | 1 |
| 4 | 전체 체크리스트 재실행 중 사용자 요구로 SQL 신규 기본 예약 변경. 원격60분, 정수1–43200분 표시/초단위API, 비우면null, 파일 DBnull. 라이트/다크/모바일·명시적 manual·실제H2와 문서까지 검증 | **요구 반영**: 신규 원격 기본3600초 및 UI분단위 정리. 이전 R3 clean을 새 기준으로 승계하지 않음 | `/tmp/audit36-data/04/r4`, `/tmp/audit36-data-04-r4.log`, 서버98통과1skip, TypeScript 통과 | 0 |
| 5 | 전체 체크리스트 및 예약0/1.5/43201분 UI 차단, 파일 SQLnull. R4 실제 캡처의 stale 오류 후 재확정 조작을 추가 검토 | **UX 결함**: stale 연결임을 아는데도 확정 버튼이 활성화돼 같은409 반복 가능. stale 상태는 재확정을 차단하고 새로고침 후 재테스트 | `/tmp/audit36-data/04/r5-fixed` 수정 후 전체 통과; 서버98통과1skip·TypeScript 통과. 최종 무개선 검증은 R6부터 진행 | 0 |
| 6 | 전체 체크리스트·새 예약 기본값과 첫 수동 빌드의 동시성. 실제 scheduler가 먼저 작업을 예약한 뒤 UI가 첫 refresh를 요청하는 조합 | **결함**: 자동 첫 빌드와 충돌한409가 최종 등록 실패로 표시됨. 신규 source의 active job에 동참/완료 결과 재사용, idle 사전조회 이후409 경쟁도 재조회해 동참하도록 공통 helper 분리. 다른 충돌은 유지 | 최초 `/tmp/audit36-data/04/r6` 실제409 실패; 수정후 `/tmp/audit36-data/04/r6-fixed` 전체UI통과·서버98통과1skip·TypeScript 통과 | 0 |
| 7 | 전체 체크리스트, 첫빌드503→실제 scheduler 작업에409 동참→readback503→동일 결과 재사용의 조합을 새 API/H2 DB로 실행. 신규 원격60분·명시manual·파일null, mutation revision/권한 코드 경계 및 취소 점검, 1source/1dataset/1version 확인 | 새 개선 없음 | `/tmp/audit36-data/04/r7`, `/tmp/audit36-data-04-r7.log`; 서버98통과1skip·프런트7통과·실제UI캡처검토·정상JVM종료 | 1 |
| 8 | 전체 체크리스트. 동시 관리자가 바꾼 연결은 재테스트해야 하지만 성공등록 이후 승인 파일 revision3은 정상갱신해야 한다는1회 fence 범위를 다시 검토. 새H2 DB에서503/409/readback복구·실제1버전·상대 날짜/증분 보관·390px 도움말·Esc 초점·문서 대조 | 새 개선 없음 | `/tmp/audit36-data/04/r8`, `/tmp/audit36-data-04-r8.log`; 서버98통과1skip·프런트7통과·캡처실사·정상JVM종료 | 2 |
| 9 | 전체 체크리스트. 신규등록·예약first-due·재시도409가 또 경합하는 경계를 다시 점검. 새 SQLite109행·실제H2120행으로 전체 UI/기본60분/명시manual·파일null·스냅샷·증분·취소/초점·타입/시간대·권한 코드경계·문서를 마지막 재확인. 실제 1source/1dataset/1version·정상종료 확인 | 새 개선 없음 | `/tmp/audit36-data/04/r9-final`, `/tmp/audit36-data-04-r9-final.log`; 서버98통과1skip·프런트7통과·캡처실사·정상JVM종료 | 3 → 종료 |

R2의 로그 경로 중복, 초기 동적 실행 wrapper import 오류, R3의 ‘종료코드0만 정상’ 가정은 실행 도구 문제이며 제품 라운드나 새 제품 결함으로 세지 않았다. 실제 Uvicorn은 정상 shutdown lifespan 후 SIGTERM을 다시 발생시킬 수 있다. H2 검사는 정상 종료 로그+0 또는 -SIGTERM+Python fatal 없음 세 조건을 확인한다.

서버 전체 계약(매 라운드 새 fixture, R3 이후98통과/1skip):

```bash
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest \
 backend/tests/data/test_sql_revision_guard.py \
 backend/tests/data/test_sql_queries.py \
 backend/tests/data/test_relative_dates.py \
 backend/tests/data/test_incremental_sources.py \
 backend/tests/data/test_incremental_retention.py \
 backend/tests/data/test_jdbc_runtime.py -q
node --test frontend/tests/data/sqlParameters.test.mjs
.venv/bin/python tools/audit36_data_browser.py --domain 04 --round N --output /tmp/audit36-data/04/rN
```

건너뛴1건은 실제 외부 PostgreSQL 접속을 요구하는 선택형 테스트다. H2 JDBC와 업로드 SQLite는 실제 접속이며 다른 DB 공급자/외부망, PostgreSQL의 FOR SHARE 경합은 이번 소형 로컬 SQL 점검으로 인증하지 않는다. 관리형 스케줄러/클러스터 주기는 별도 영역에서 인수한다.


![60분 기본 갱신을 표시하는 등록 확인](../images/audit36-data/04-default-refresh-60min.png)
![변경된 연결에서 확정 차단 및 새로고침 안내](../images/audit36-data/04-stale-connection-blocked.png)

### 05 인계 범위

이 장부에서는05를 완료로 세지 않는다. `review_statistics_12_16`이 새 전체 라운드를 수행하고 별도 `audit36-exploration.md`에 기록한다. 고정/가변 배열 dtype을 scalar numeric으로 잘못 판단할 수 있는 엔진 후보를 인계했다. 현재 등록 경로의 실제 nested Parquet는422로 거절되어 현행 등록 데이터셋의 분석 실패라고 과장하지 않는다.

### 06 대기 범위

이 장부에서는06 라운드를 실행하지 않았다. `review_mining_17_21`이0회부터 새 라운드를 수행하고 `audit36-tables.md`에 기록한다. 공통 테이블의 정렬5개/타입별 필터/헤더 lazy 분포/우클릭/정확한 숫자 전송은 별도 담당의 반복 점검으로 인수해야 한다. 고정소수점 Decimal의 표 전송이float로 반올림되는지, legacy 고정배열 dtype 방어가 필요한지 검토 후보만 전달했으며 재현·개선 완료를 주장하지 않는다.


R6에서 발견한 scheduler 경쟁은 제품 결함이며 깨끗한 라운드로 세지 않았다. 이후 UI 회귀는 첫503와 scheduler409를 명시적으로 재현한다. 첫 상태조회만 아직 빌드가 없던 상태로 주입하고, 409 이후에는 실제 source/job 상태와 실제 H2 빌드를 기다린다. 검증 종료 시 등록1개·데이터셋1개·게시 버전1개를 검사하여 ‘오류를 숨긴 중복 빌드’를 통과시키지 않는다.


R9 최초의409 준비 요청이 실제 scheduler와 경쟁해409를 받았는데 fixture가202만 허용한 오류가 있었다. 준비 요청은202/409를 허용하도록 보정한 뒤 새 API/H2 DB로 전체 UI를 다시 수행했고 `r9-final`을 최종 근거로 삼았다. 제품 수정·추가 라운드로 세지 않았다. R7–9 세 전체 라운드에서 새 제품 개선이 없어04를 종료한다. TypeScript와 변경 파일 whitespace 검사도 통과했다.

최종 사용자 문서는 `docs/product/data-connections.md`, 개발 API/JVM 문서는 `docs/development/references/connectors.md`에 함께 반영했다. 주요 캡처와 정규화한 결과는 `docs/images/audit36-data/`, `docs/validation/evidence/audit36-data-results.json`에 보관한다. 비공개 실제 데이터나 원격 접속정보는 사용하지 않았다.
