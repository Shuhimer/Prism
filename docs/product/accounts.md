# 계정 관리와 개인 설정

개인 설정과 관리자 메뉴는 같은 설정 창에서 역할별로 제공합니다. 관리자 기능은 UI 노출과 서버 권한을 함께 검사합니다.

## 개인 설정

`GET/PATCH /api/me`: 표시 이름, 테마(시스템/라이트/다크), IANA 시간대, 시작 화면, 업로드 후 AI 추천 자동 열기. 워크스페이스와 외부 인증 subject 조합으로 저장한다. 로컬은 SQLite, 클러스터는 PostgreSQL을 사용한다. revision이 맞지 않으면 409로 덮어쓰기를 막는다. 상단 테마 변경도 개인 설정에 저장한다. 명시적 대시보드 링크와 사용자의 현재 탐색을 시작 화면 설정으로 덮어쓰지 않는다.

## 관리자 기능과 경계

- `/api/admin/accounts`: 검색·조회·외부 계정 ID 사전 등록.
- `/api/admin/accounts/{subject}`: 관리자/구성원 역할, 이용 중지·재개. 자기 관리자 계정과 초기 관리자 보호, 마지막 활성 관리자 보호, revision 충돌 검사.
- `/api/admin/audit`: 등록·권한·상태·프로필 변경 기록. 프로필 실제 값과 비밀값은 감사 상세에 저장하지 않는다.
- `/api/admin/configuration`: 허용 연결 이름·타입·테이블 수와 격리 Python/AI 암호화 설정 여부. DSN·비밀번호·인증 키는 반환하지 않는다.
- 공용 AI 모델 관리는 워크스페이스 관리자 권한도 인정한다. 운영 상태는 관리자 설정에서 확인한다.

인증은 기존 외부 JWT 인증 서비스가 담당한다. 유효한 워크스페이스 인증으로 처음 접속하면 구성원으로 등록된다. UI의 계정 등록은 외부 인증 서비스에 사용자를 만들거나 초대 메일을 발송하지 않는다. 비밀번호·이메일·MFA·로그아웃 세션 정책은 연결된 인증 서비스에서 관리한다. DB 비밀값·JDBC 드라이버·Python 실행 이미지는 배포 관리자가 운영 설정으로 관리하며 이 화면은 상태 확인을 제공한다.

계정 역할은 워크스페이스 관리 권한이며 데이터셋별 RBAC를 새로 구현한 것이 아니다. 기존 대시보드 공유 ACL은 유지한다. 이용 중지 이후 인증 요청과 작업 실행/결과 게시를 차단한다. 이미 실행 중인 읽기 요청의 취소나 계산 프로세스의 즉시 종료를 보장하지 않는다.

## 배포 시 초기 관리자

DB migration에 `accounts-v1`, `activity-v1`, `assets-v1`, `report-delivery-v1`을 추가했다. 기존 migration 명령/Helm migration Job을 실행한 뒤 API와 worker를 함께 갱신한다. readiness는 이 migration 적용 여부도 검사한다.

초기 관리자를 명시적으로 지정한다. 첫 접속자를 자동 관리자로 만들지 않는다.

```yaml
# Helm values
runtime:
  workspaceAdmins:
    analytics-team:
      - external-auth-subject-id
```

동일한 환경 변수 표현:

```text
PRISM_WORKSPACE_ADMINS={"analytics-team":["external-auth-subject-id"]}
```

workspace는 JWT 워크스페이스 값, ID는 검증된 JWT `sub`와 일치해야 한다. 초기 관리자 목록에 있는 계정은 UI에서 강등·중지할 수 없다. 운영자가 목록을 변경한 후 다른 관리자가 역할을 변경할 수 있다. 로컬 모드는 단일 관리자이며 다중 계정 등록을 지원하지 않는다.

## 검증

계정·권한·개인 설정의 모듈 테스트는 [개발 안내](../development/README.md)를 따릅니다. `scripts/settings-qa.py`는 테스트 계정의 이름과 설정을 변경하므로 격리된 테스트 URL에만 실행하세요.

운영 이력·보존·예약 메일은 [운영 가이드](../operations/retention-reporting.md)를 참고하세요.


[![현재 개인 설정 창](../images/guide/10-profile.png)](../images/guide/10-profile.png)

상단 설정 또는 좌측 프로필에서 열 수 있습니다. 현재 계정의 권한에 따라 개인·관리 메뉴가 달라집니다. 화면이 작으면 설정 창 내부를 스크롤하며, 변경 후 저장 상태를 확인합니다.
