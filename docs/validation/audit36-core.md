# 36영역 새 반복 점검 · 공통 화면/설정/운영 담당

이전 완료 표시는 계승하지 않는다. 각 라운드는 해당 기능의 정상·경계·실패·동시성·권한·실제 UI·문서를 함께 다시 검토한다. 제품 수정이 있으면 clean=0, 수정 없는 전체 검토 3회 연속이면 종료한다. 테스트 준비 실패·같은 명령 재실행을 라운드로 추가하지 않는다. 상한50회. 공용 컴포넌트 변경 후 통합 회귀는 별도로 수행한다.

## 01 홈·워크스페이스·메뉴

| 라운드 | 전체 검토와 새 가설·실행 증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 현재 소스/공간·메뉴·URL scope·문서, 실제 2공간 생성/2400행9위젯 보고/탭 격리/필터/Esc/반응형, 잘못된·중복 공간·경로403/중복scope400·느린 목록, 목록 숨김/복원. workspace 서버5건 통과. 혼합 배치(보이는1/미배치1) 카드 캡처 | 홈 보고 카드가 미배치 객체까지2개로 표시. 보이는 객체1개로 일치하도록 수정 | 0 |
| 2 | 위 전체 정상·실패·권한·UI를 새 fixture로 재검토. 현재 소스/문서 확인, 수정 카드1개 검증, 상단↔좌측 메뉴 독점 배치/설정 저장, 목록 복원, 이름 검색0→1 복구 추가 | 없음 | 1 |
| 3 | 위 전체 범위 재검토, 중복 workspace 생성409 후 입력 유지·정상 이름으로 재생성, 이름/요청 scope 경계, 부모 미공개 데이터404·두탭 및 메뉴 전환 재검증, 현재 UI/문서 확인 | 없음 | 2 |
| 4 | 위 전체 범위 재검토, 390px 폼/이름검색 키보드 포커스, 두 테마/1600·780·390px/9위젯, 메뉴 위치·목록 복구, 새 fixture API/권한·소스·문서 확인 | 없음 | 3 → 종료 |

도구: `PRISM_REVIEW_STATIC_DIR=/tmp/audit36-root-dist .venv/bin/python tools/audit36_core_browser.py --domain 1 --round N --rows 20 --output /tmp/audit36-core/01/rN`. 사설 Vite 빌드는 다른 담당의 빌드와 격리한다. 첫 시도의 한국어 선택자는 영어 기본 프로필과 달라 준비 실패했으며, 한국어 실제 프로필로 수정하여 전체 흐름을 완료했다. 준비 실패를 별도 라운드로 세지 않았다. 지연 응답은 실제 API body를 보류했다 반환하는 주입이며 서버 권한 판정은 실제 API다. local 인증 없음은 그대로이고 서버JWT 경계는 별도 cluster 회귀로 확인한다.

![R1 실제 발견: 보이는1개인데2개 표시](../images/audit36-core/01/r1/01-home-placement.png)
![R2 개선 후1개](../images/audit36-core/01/r2/01-home-placement.png)
![R3](../images/audit36-core/01/r3/01-home-placement.png)
![R4](../images/audit36-core/01/r4/01-home-placement.png)

## 30 개인 설정

| 라운드 | 전체 재검토·새 가설·증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 프로필/환경/테마/언어/시간대 전체 소스·문서 확인. 실제 계정·정책·프로필 충돌/동기중복 방지·timezone·예약/보존까지 공용 설정 UI 재실행, 4형식export/PDF 확인. 추가 공백 이름저장 차단·미저장닫기 keep/discard·Esc·서버 미저장 보존·dark live 적용 확인. 계정/언어/이력/자산33계약 통과 | 없음 | 1 |
| 2 | 위 전체 범위 새 fixture 실행, 공통 API권한·충돌·실패 복구 재검토. 추가 언어 영어 저장→즉시 html lang=en·Settings 표시/데이터 이름 불변, 무효 timezone422, 미저장 폼·테마/메뉴·설명 일치 | 없음 | 2 |
| 3 | 위 전체 범위 새 fixture 실행. 추가 Europe/Berlin 저장·브라우저DST 상속계약·390px 입력/스크롤·가로넘침 없음·계속편집/버리기·중복/외부변경 복구를 재검토, 현재 소스/문서 확인 | 없음 | 3 → 종료 |

각 라운드 `tools/audit36_core_browser.py --domain 30 --round N` 전체 실행이 통과했다(`/tmp/audit36-core-30-rN.log`). 정상 UI는 실제 API이며 외부 프로필 변경/2회 submit·보존 미리보기 입력변경·별도 생성 fixture를 사용한다. 계정관리 local 화면을 cluster 역할 인증으로 해석하지 않는다. 사용자 모델 편집의 세부 검증은27영역이 수행하고 공용 부모 설정의 초안 계약은31에서 검사한다.

![R1 dark](../images/audit36-core/30/r1/11-personal-round.png)
![R2 English](../images/audit36-core/30/r2/11-personal-round.png)
![R3 mobile/timezone](../images/audit36-core/30/r3/11-personal-round.png)

## 31 계정·관리자 권한

| 라운드 | 전체 재검토·새 가설·증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 실제 계정/최종접속·정책/프로필/예약/보존 공용 UI와 API, 소스/권한/문서 재검토. 언어 정책 첫 GET에503을 주입해 복구 경로 및 연결자/AI 하위 폼을 닫거나 탭 이동할 때 초안 유실 조사 | 정책 첫 조회 실패에 재시도가 없음(retry0). 재시도·조회상태·오류정리, 정책 초안 유지/버리기, 공통 SettingsDraftContext로 하위 폼 dirty/busy 닫기·탭전환 보호 | 0 |
| 2 | 위 전체 범위 새 fixture로 재검토. 503→직접재시도→Paris 저장, 정책 UTC 미저장 탭 keep/discard. 실제JWT 두API: 이중submit→계정1개, 최종접속·다른공간403·구성원403·정지/재개·취소·감사로그 및 캡처 | 없음 | 1 |
| 3 | 위 전체 범위 재검토. Honolulu 정책, 미저장 보호/조회 복구, 실제JWT의80자 표시이름·관리자 승격·두API 역할 반영·이용정지/재개·중복생성1회·거절/감사로그, 현재 코드/문서 확인 | 없음 | 2 |
| 4 | 위 전체 범위 재검토. Tokyo 정책·미저장값 복원·재시도, 실제JWT780px 계정관리·거절된 계정생성/타공간·정지/재개·최종접속·동일submit1회. 정상/경계/실패/권한/UI/문서 재확인 | 없음 | 3 → 종료 |

실제JWT 증거: `backend/tests/cluster/test_core_audit36.py` round2/3/4, `test_ai_registry_audit36.py`, 계정/인증/managed-source/controls 통합19건 통과(`/tmp/audit36-cluster-core.log`,63.12초). local 정책 UI는 `/tmp/audit36-core-31-rN.log`. R4 첫 시도는 Chromium의 supportedValues 목록에 없는 IANA 별칭(Kolkata)을 자동화가 선택한 준비 실패로 세지 않고, 실제 목록의 Tokyo로 전체 재실행했다. API IANA 검증/시스템·개인 상속은 별도 서버 계약도 유지한다. 3개 JWT 테스트 모두 새공간·새계정을 생성하며 실제 서버 ACL을 대체하지 않았다.

![초기 실패·재시도 부재](../images/audit36-core/31/r1/11-language-error.png)
![직접 복구](../images/audit36-core/31/r2/12-language-recovered.png)
![실제JWT 역할·접속·계정 UI](../images/audit36-core/31/r4/administrator.png)

## 32 데이터 빌드·자동 갱신

| 라운드 | 전체 검토·새 가설·증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 실제 PostgreSQL 별도 DB의 등록/50행 추출/값 수정/수동 갱신/현재 버전 조회/스키마 변경 실패 시 이전 게시본 유지/정상 복구/예약 해제와 UI·문서·권한·경계 검토 | 간격0에서도 저장 가능, 성공 후 목록 조회 실패가 재저장으로 이어질 수 있음. 정수1~43,200분 사전 검증·동기 잠금·저장 상태 분리/보기 재시도·조회 취소/이력 재시도 추가. 신규 SQL 기본60분 요구 반영(기존 예약 불변, 파일 예외) | 0 |
| 2 | 위 전체 범위 새 실제 DB 재검토. 분수/상한 초과 저장 차단·30일 경계·성공 PATCH 후 목록503→보기 재시도·중복 PATCH 방지·59초 API422·실패 중 원본50행 유지. 기본/manual/파일/기존 예약21계약 | 없음 | 1 |
| 3 | 위 전체 범위 새 실제 DB 재검토, 별도 workspace 조회403/404·서버 scope·예약 해제·갱신 버전 교체·스키마 실패 보존/복구·UI/API/현재 문서 재확인 | 없음 | 2 |
| 4 | 위 전체 범위 새 실제 DB 재검토,390px 데이터 관리/갱신 패널 가로넘침 없음·저장/동기 실패/복구·정수 경계·현재 원본의 값과 게시 버전 일치·문서 확인 | 없음 | 3 → 종료 |

도구: `tools/audit36_builds_browser.py`, `tools/audit36_core_browser.py --domain 32 --round N`. 실제 PostgreSQL만 사용하며 매 라운드 임시 DB를 생성하고 종료 후 삭제한다. 신규 SQL 등록 및 scheduler의 첫 작업 경쟁은04영역에서 별도로 수정·재검증 중이며 공통 인증/스케줄러 통합은 최종 회귀에 포함한다. `backend/tests/data/test_managed_defaults.py`는 신규 기본3,600초·명시적null·파일 예외·기존 등록 불변을 검사한다. R1 준비 과정의 DSN/테스트 커서 오류는 라운드로 추가하지 않았다.

![성공 저장 후 보기 복구](../images/audit36-core/32/r2/03-saved-sync-recovery.png)
![좁은 화면의 실제 갱신 상태](../images/audit36-core/32/r4/02-build-result.png)

## 35 삭제·보존·복구

| 라운드 | 전체 검토·새 가설·증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 실제 공통 설정/보존 미리보기/조회·UI·현재 소스/API·정책/권한/문서 검토. 자산 보존23건으로 편집 후 닫기 실험에서 확인 창 없이 바로 닫힘을 캡처 | 자산·로그 보존 초안의 부모 닫기/탭 보호, 명시적 버리기, 자산 목록·휴지통 전환에서 초안 보존, 성공 저장 baseline/서버 revision 갱신, 초기 조회 실패 재시도, 로그 미저장 정책에서 삭제 미리보기 금지 | 0 |
| 2 | 전체 설정·정책/오류/권한·문서 재검토. 실제 미저장닫기 keep/discard·휴지통 전환 후23 유지·로그71일 미저장 보호. 자산/수행이력/모델 cascade31계약, 실제 UI 삭제·취소·차단 사유·동의·하위Join/모델/대시보드 삭제·복구·모바일 재검증 | 없음 | 1 |
| 3 | 위 전체 범위 새 fixture/API/UI와31계약 재실행. 추가 자산 정책 GET503→화면 내 Retry→정상 폼 복구·정확한 초안 보존/폐기, 실제 원본/하위 데이터셋 복구 순서 및 연결된 위젯 제거 유지 검증 | 없음 | 2 |
| 4 | 위 전체 범위 새 fixture/API/UI와31계약 재실행. 초기조회 오류·다시시도·초안/확인/키보드·보존 미리보기·중복/충돌 계약·이전 버전/휴지통/영구정리 경계·실제 삭제/복구/390px 및현재문서 재확인 | 없음 | 3 → 종료 |

도구: `tools/audit36_core_browser.py --domain 35 --round N`, `tools/dataset_delete_browser.py`, `backend/tests/accounts/{test_assets,test_activity,test_model_cascade}.py`. R2는 전체 삭제 브라우저/계약을 같은 라운드에 보강하여 다시 실행했으며 별도 라운드로 더하지 않았다. 각 최종3회에31계약과 실제 삭제 UI 전여정이 모두 통과했다. 자산 이력 N·원본 불변·참조 토큰/수정 경쟁·학습 모델 cascade·게시 중 작업의 fencing도 포함한다. 실제 PostgreSQL/S3 백업 복원과 JWT 경계는 최종 cluster 통합 결과에 별도로 명시한다.

![개선 전: 미저장 값이 있는데 바로 닫힘](../images/audit36-core/35/r1/11-asset-unsaved-close.png)
![개선 후: 휴지통 전환에도23건 초안 보존](../images/audit36-core/35/r3/12-asset-draft-preserved.png)
![초기 정책 조회 실패와 복구](../images/audit36-core/35/r3/14-policy-recovered.png)
![실제 하위 데이터셋 삭제 동의](../images/audit36-core/35/r4/15-cascade-delete.png)

## 36 설치·이미지·Kubernetes·확장

| 라운드 | 전체 검토·새 가설·증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 최소 소스/현재 빌드 실제 API·health/ready·데이터/통계/설정/4형식 export/PDF, 의존성 lock·Dockerfile/비루트/scratch·운영 구성·권한/정책/문서 전체 재검토. 인프라67계약·Helm 렌더·의존성 선언 검사, 실제 Docker preflight | 앱 로컬 도움말이 서버 저장 대시보드를 브라우저 저장으로 잘못 설명. 현재 서버 저장으로 수정. 설치 문서의 증분 파일럿 누락·폐지된 출력 토큰 선택 설명과 SQL60분 기본값 현행화 | 0 |
| 2 | 위 전체 범위 새 최소 API/실제 UI·67인프라 계약·lock 검사 재실행. dark 도움말 저장 의미·현재 설치/연결/옵션 문서와 소스 일치, worker/dispatcher 건강/드레인/역할/리소스 계약 재확인 | 없음 | 1 |
| 3 | 위 전체 범위 새 최소 API/실제 UI·67인프라 계약·lock 검사 재실행.390px 도움말·실제 업로드/데이터·보고/PDF·Kubernetes 예제/보안·선택 기능 prerequisites와 적용 제한 재검토 | 없음 | 2 |
| 4 | 위 전체 범위 새 최소 API/실제 UI·67인프라 계약·lock 검사 재실행. 앱5구성 및 외부 Helm 예제의 lint/template/strict schema 결과와 공식 CRD 별도 검증 대조·업그레이드/백업/영속성/환경 제약·현재 문서 최종 확인 | 없음 | 3 → 검토 종료(아래 이미지 실행 인수 제약 유지) |

재현 도구: `tools/audit36_core_browser.py --domain 36 --round N`, `backend/tests/infrastructure`, `tools/check_dependency_locks.py`. 라운드별 최소 소스 API·실제 UI/PNG/PDF는 사설 production 웹 빌드를 제공한다. 공통 설정이 포함된 기능 검사는 설치 단계의 실제 app 경로를 확인하며 깨끗한 신규 의존성 다운로드나 새 이미지 빌드로 확대해 주장하지 않는다.

[별도 설치 교차검증](audit36-install-crosscheck.md): 앱 default11/cluster9/full12/production15 리소스 strict kubeconform 유효. 선택 옵션 native15 및 KEDA CR2개, 외부 OAuth6/Seaweed13/CNPG·Traefik native11/6개 및 platform CR2개도 공식 버전별 CRD를 사용해 검증했다. 실제 Kubernetes apply·CNI/RWX/CRD controller 실행이 아니다.

**미통과 인수 조건:** `tools/image_smoke.py --image prism:audit36`를 실제 실행했으나 Docker vfs의 최소8GiB에 비해4.2GiB 여유여서 안전 사전검사에서 중단했다. 새 앱 이미지는 빌드·기동 성공으로 기록하지 않는다. 기존 사용자 데이터/볼륨·사용중 테스트 이미지를 지우거나 용량 검사를 낮추지 않았다. 별도8GiB 이상 여유가 확보된 빌드/실행 호스트에서 문서의 실제 새 이미지·비루트/read-only API/worker/dispatcher 검사를 수행해야 한다. 실제 운영 배포는 사용자 담당이다. 1억행 운영 부하·외부 상용 DB/GLM/DeepSeek/SMTP 운영 목적지 인수는 이 로컬 검토의 합격 범위가 아니다.

![개선 전 로컬 대시보드 보관 설명](../images/audit36-core/36/r1/11-install-help.png)
![개선 후 서버 저장 설명·390px](../images/audit36-core/36/r3/11-install-help.png)

## 34 작업·운영 이력

별도 담당이 `audit36-operations.md`에 실제 작업·취소·폴링·최종접속/이력·JWT 권한 및 라운드 판정을 기록한다.



## 최종 통합

[36영역 최종 통합 장부](feature-audit-progress.md): 전체backend2075/선택103skip, frontend281/0skip, 실제cluster102/0skip,Node22.23.4 타입/production빌드·12언어/문서 검사를 통과했다. 공유 시나리오/작업 poller는 tests/support로 분리했다. GC 검사는 누적 공통 카탈로그의 시간예산 defer와 제품 실패를 혼동하지 않도록 전용 DB fixture로 격리했으며, 보호/예산을 변경하지 않고 전체cluster를 다시 통과했다. 설치 이미지 인수 제약은 위36절 그대로다.
