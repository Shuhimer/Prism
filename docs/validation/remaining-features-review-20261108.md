# 남은 10개 기능 순차 점검 · 2026-11-08

[기능별 현황](feature-audit-progress.md) · [사용자 가이드](../product/user-guide.md) · [설치](../install/README.md)

관계 모델까지 완료한 뒤 남았던 10개 영역을 목록 순서로 검토했다. UI 수정 전 캡처, 소스·권한·실패 경로 검토, 실제 API/UI 실행, 변경 후 캡처와 문서 검토를 수행했다. 독립적인 전체 회귀·인프라 검사는 함께 실행했다. 운영 배포·외부 메일 발송은 수행하지 않았다.

## 종료 기준

50라운드는 상한이며 50회를 완료했다고 주장하지 않는다. 각 범위의 마지막 **세 검토 라운드**는 아래 표의 R1(계약·실패 경로), R2(실제 실행), R3(시각·문서)다. 제품 수정이 나오면 종료 판정을 다시 시작했다. 아래 마지막 세 라운드에서는 추가 제품 수정 사항이 없었다. 환경 제약은 해소한 것으로 간주하지 않고 별도로 남겼다.

| 순서·범위 | 발견·반영한 사항 | 종료 R1 | 종료 R2 | 종료 R3 |
| --- | --- | --- | --- | --- |
| 1. Join·Concat·Pivot | 중복 Join 키·자료형·Pivot 역할·필터 범위를 실행 전 검사. 설정 변경 시 옛 결과 제거. 중복 생성 차단, 생성 후 목록 갱신 실패와 생성 실패를 구분 | 쿼리·전처리·Lake 93통과/6제외, 순수 입력 검사 | 실제 Join 80행·Pivot 2행·Concat 160행, 부모 계보·중복/역순 범위 차단 | 최신 결과 표·동작 안내 검토 |
| 2. 데이터 관리 | 분석 모델의 입력 스냅샷·결과가 원천으로 표시되던 문제 수정. 허용된 원본만 계보에 표시. 오래된 삭제·관리 UI 테스트 선택자 갱신 | 카탈로그·모델 41통과, 기존 타입/계보/삭제 회귀 | SQLite SQL 테스트→확정 등록, 하위 삭제·별도 복구, 체크박스·차단 사유 | 라이트/다크·390px 목록/상세·삭제 창 |
| 3. 홈·워크스페이스 | 공간 생성의 중복 요청 차단. 작업 중 생성 폼 닫기 방지 | 공간/요청 경계·메뉴·목록 회귀 | 두 공간 생성, 두 탭 격리, 검색, 9위젯 읽기 보고서, 표 선택 연동, Esc 복귀 | 1600/780/390px 및 양 테마 |
| 4. 저장 모델·지표 | 저장 모델 로딩·재시도 오류 정리, 소스 검색·삭제된 소스 대체. 중복 추론·메뉴 이탈 후 응답 반영 차단. 긴 변수는 8개 요약+전체 보기 | 모델 서명·권한·지표 버전/참조·모델 종속 삭제 회귀 | 실제 회귀 저장·80행 추론·결과 재사용, distinct/ratio 저장·고정판·소유권 이전 | 저장 모델·지표 편집 캡처와 설명 |
| 5. 관리자·권한 | 계정·설정 변경에 공통 동기 잠금 적용. 저장 중 설정 메뉴 전환 차단, 다른 탭의 과거 성공/오류 문구 제거 | 실제 JWT·계정·정지·workspace 경계의 cluster 검사 | 최종 접속 조회·관리 언어 정책 저장, 실제 Keycloak 발급 토큰 연결 | 로컬/서버 역할 구분·계정 화면 검토 |
| 6. 개인 설정 | 외부 프로필 갱신 시 미저장 초안 유지·revision 충돌 안내. 명시적 새로고침/저장 시 초안 갱신. 언어 정책 저장·새로고침 직렬화, 12언어 카탈로그 동기화 | 언어 상속·시간대/DST·테마·AI 개인 모델 정책 회귀 | 미저장 프로필/외부 변경 재현·버리기, 연속 제출 1회, 개인 시간대 저장 | 모바일 설정·영문 fallback·기존 사용자 모델 영역 |
| 7. 예약·빌드·보고서 | 조회 상태와 저장 잠금 분리. 저장 중 폼·편집·새 예약·취소 조작 잠금 | 예약·소유권·갱신·실행/재시도·권한 회귀 | 예약 생성/수정/삭제, 실제 로컬 STARTTLS·PNG 첨부·5분 예약 전달 | 예약·빌드 현황·이력 캡처 |
| 8. 공유·내보내기 | 기존 보호 경계 유지, 신규 기능 변경 불필요 | 실제 cluster의 공유 허용 열·철회·범위 검사 | 다른 workspace의 실제 공유 브라우저, CSV/JSON/Parquet/XLSX와 Chromium PDF | 채워진 읽기 보고서·이미지 캡처·인쇄 경로 |
| 9. 운영·보존·복구 | 자동 조회와 변경 잠금 분리. 보존 입력 변경 시 삭제 미리보기 폐기. 자산 보존값·검색·탭 전환 시 이전 확인 취소, 휴지통 검색 범위 명시. 운영/용량 재조회 때 오래된 정상 수치 제거 | 계정·수행 이력·삭제 정책·보존 건수·복구 회귀 | 실제 로그 정책 저장·미리보기 무효화·자산 휴지통/복구, 별도 PG DB/S3 버킷 백업 복원 | 운영 상태·이력·보존·390px 용량 화면 |
| 10. 설치·선택 기능·배포 문서 | Docker 런타임 시험에 로컬 이미지/여유 디스크 사전 검사. 이미지·VFS·테스트 조건을 설치/개발 문서에 명시 | 의존성 lock·pip·TypeScript/Vite·Helm 계약/문법 검사 | 최소 built API, 실제 PG/MQ/S3, H2 JDBC 2행, 선택 기능 Helm 스키마 검사 | 요구사항부터 전체 기능 활성화·이미지·k8s 가이드 연결 검토 |

다른 기능별 화면: [Pivot 결과](../images/remaining-review-20261108/modeling-02-pivot-result.png), [삭제 영향 확인](../images/remaining-review-20261108/management-dataset-disconnect.png), [홈](../images/remaining-review-20261108/home-prism-home-light.png), [지표 비율 편집](../images/remaining-review-20261108/metrics-03-ratio-editor.png), [계정](../images/remaining-review-20261108/settings-01-accounts.png), [예약](../images/remaining-review-20261108/settings-03-schedule.png), [빌드 현황](../images/remaining-review-20261108/settings-04-build-status.png), [자산 복구](../images/remaining-review-20261108/settings-06-asset-recovery.png), [수행 이력](../images/remaining-review-20261108/settings-07-activity.png), [다크 설정](../images/remaining-review-20261108/settings-09-settings-dark.png).

## 실제 변경 경계

- `features/modeling/validation.ts`: 데이터 내용을 받지 않는 순수 Join/Pivot 입력 검사. 백엔드 `JoinSpec`도 중복 키를 거절한다.
- `dataset_catalog.metadata`: 분석 모델의 `lineage.source_dataset_id`를 원본으로 해석한다. 원천 경로·모델 ID·숨겨진 스냅샷 이름을 공개하지 않는다. 모델 학습/추론에 필요한 행 식별 스냅샷을 제거한 것은 아니다.
- `features/settings/useExclusiveAction`: React 상태 반영 전에도 즉시 잠그는 공통 변경 실행기. 폴링·목록 조회 상태와 별도로 유지한다. 서버의 revision·트랜잭션·권한 검사를 대체하지 않는다.
- `ModelLibrary`: 서버 작업은 화면을 떠나도 계속될 수 있다. 이탈 시 결과를 이전 화면에 자동 적용하지 않으며 작업 이력에서 결과를 다시 연다. 모델 정리는 기존 데이터셋 삭제 영향 확인의 모델 동반 삭제 경로를 검사했다. 독립적인 모델 휴지통·모델 버전 관리 UI를 새로 추가하지 않았다. 지표는 기존 버전 고정 정책을 유지한다.

## 화면 근거

![실제 Join 결과](../images/remaining-review-20261108/modeling-01-join-result.png)
![자료형·원천 구분과 다크 데이터 관리](../images/remaining-review-20261108/management-05-inventory-dark.png)
![저장 모델과 실제 새 데이터 추론](../images/remaining-review-20261108/library-01-saved-model-inference.png)
![개인 프로필 저장](../images/remaining-review-20261108/settings-02-profile.png)
![로그 보존 정책](../images/remaining-review-20261108/settings-05-log-retention.png)
![모바일 운영 용량](../images/remaining-review-20261108/settings-09-settings-light.png)
![9개 객체가 배치된 읽기 대시보드](../images/remaining-review-20261108/home-prism-home-report-dark.png)

캡처는 합성 데이터·격리 카탈로그로 만들었다. SQL/연결 화면의 실데이터 접속 정보나 사용자 토큰은 포함하지 않는다. 관리자 계정 관리 캡처는 local 모드다. 다중 사용자 권한은 별도의 실제 cluster/JWT 검사로 확인했다. 전체 스크린리더 인증·모든 모바일 브라우저 검증은 아니다.

## 검증 결과

- 백엔드 비-cluster/비-local_services 전체를 공간 복구 후 다시 실행해 **1,950건 통과·10건 조건부 제외**(310.94초). 이전 디스크 부족 실패 4건도 이 전체 재실행에서 통과했다. Helm 실행 파일을 지정하여 Helm 계약 3건도 포함했다.
- 프런트엔드 252건 통과, Node.js 22.23.4에서 252건 및 TypeScript/Vite 프로덕션 빌드도 통과. 기존 큰 JS 번들 경고는 남아 있다.
- 실제 PostgreSQL·RabbitMQ·S3: cluster 전체 85건 통과·8건 opt-in 제외. 외부 공유/백업 복구 파일을 브라우저·백업 opt-in으로 추가 실행해 5건 통과했다. 전체 85건과 중복되는 검사가 있으므로 90개 고유 검사라고 합산하지 않는다.
- 실제 로컬 STARTTLS SMTP/PNG 첨부/5분 발송·Keycloak·SFTP 통과. 별도 HTTPS/REST·SFTP 재검증 2건 통과. 외부 목적지로 메일을 발송하지 않았다.
- 실제 H2 JDBC→2행 Parquet 통과. 이것이 모든 JDBC/네이티브 공급자 드라이버를 인증하는 것은 아니다.
- 12언어 × 3,549개 키·placeholder 검사, 의존성 lock 일치·`pip check` 통과.
- Helm lint 성공. Python executor·KEDA 활성화 예시 렌더링 20리소스 중 표준 스키마 18개 유효·0개 오류, KEDA CRD 2개 제외. 운영 클러스터에 apply하지 않았다.

### 환경 제약과 실패 기록

초기 전체 검사 1건은 Delta 카탈로그의 `revision:0`을 누락한 테스트 기대값이었다. 실제 Delta 스냅샷 조회를 포함한 재검증이 통과했다. 오래된 UI 자동화도 삭제 버튼·차트별 선택 드롭다운·왼쪽 전용 workspace 표시를 전제로 해 현재 우클릭·표 선택·상단 메뉴 흐름으로 갱신했다.

추가 로컬 서비스 전체 실행은 3건 통과 후 중단했다. `prism:local` 이미지 태그 누락 및 MySQL 이미지/컨테이너의 **디스크 부족**으로 실패했으며 나머지 DB 공급자 실행을 계속하지 않았다. 요청 범위상 JDBC 대표 경로로 연결 동작을 검증했다. 확보한 공간에서 Docker VFS 런타임을 다시 시도했지만 전체 레이어 복사가 여유 공간을 초과했다. 앱/워커의 **새 이미지 빌드·현재 이미지 컨테이너 기동 합격으로 기록하지 않는다**. 사용 중인 컨테이너와 사용자 데이터는 정리하지 않았다. 광범위한 Docker prune은 자동 승인 검토에서 거절되어 실행하지 않았고 개별 미사용 캐시만 정리했다.

이후 런타임 검사는 VFS 8GiB(그 외 2GiB)의 여유와 로컬 이미지가 없으면 명확한 사유로 제외된다. K8s 실제 설치·Ingress/OIDC 운영 설정·CNI/RWX·KEDA CRD 동작·레지스트리 push/pull·대규모 부하·외부 DB/모델/SMTP는 대상 배포 환경에서 별도 인수한다. 이번 소규모 기능 시험은 1억 행 성능 보장이 아니다.

## 재현

```bash
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python tools/check_docs.py
node scripts/check-locales.mjs
.venv/bin/python tools/check_dependency_locks.py

# 각 명령은 독립적인 임시 API/카탈로그를 시작하고 종료한다.
.venv/bin/python tools/remaining_features_review.py --stage modeling --rows 20 --output /tmp/prism-review-modeling
.venv/bin/python tools/remaining_features_review.py --stage management --rows 20 --output /tmp/prism-review-management
.venv/bin/python tools/remaining_features_review.py --stage home --rows 20 --output /tmp/prism-review-home
.venv/bin/python tools/remaining_features_review.py --stage library --rows 20 --output /tmp/prism-review-library
.venv/bin/python tools/remaining_features_review.py --stage metrics --rows 20 --output /tmp/prism-review-metrics
.venv/bin/python tools/remaining_features_review.py --stage settings --rows 20 --output /tmp/prism-review-settings
```

Chromium 경로는 현재 도구의 `/usr/bin/chromium` 기준이다. `metrics`는 소유권 이전 후보 선택의 동의 초기화를 위해 후보 두 개만 주입하며 실제 이전은 기존 계정과 실제 API를 사용한다. 외부 제공자의 ACL 인수 시험은 아니다. `settings`의 이중 제출·외부 프로필 갱신, `modeling`의 중복 키·역순 범위는 실제 UI로 검사한다. 삭제 차단 상태 두 경우는 응답에 실패 상태를 주입하고, 삭제·복구·참조 해제는 실제 API로 검사한다.
