# 홈·워크스페이스 전환 검증

2026-11-04. 로컬 API와 실제 Chromium을 사용하며 외부 IdP·PostgreSQL·S3 운영 배포는 이 검사의 범위가 아니다.

## 사용자 흐름

1. **홈 진입 — 통과:** 첫 주소에 공간 선택과 대시보드 목록을 표시하고 편집기를 마운트하지 않는다.
2. **공간 생성·선택 — 통과:** 로컬 공간 생성, 이름 중복·빈 이름 검사, 선택 공간의 대시보드 검색, 1600/780/390px 오버플로 검사.
3. **조회 화면 — 통과:** 2,400행 데이터, 9개 객체 보고 화면을 열고 차트 연동 필터를 적용한다. 편집 메뉴가 없으며 PUT/PATCH/DELETE를 보내지 않는다. Esc로 홈에 복귀한다.
4. **작업 공간 전환 — 통과:** 공간별 데이터와 대시보드가 분리되고 두 탭의 선택이 서로 바뀌지 않는다.
5. **권한·운영 경계 — 통과:** 서명된 다중 소속, 허용되지 않은 공간과 경로 선택 차단, 기본 공간 사용 중지 후 다른 공간 접근, 공간별 로컬 스케줄 순회.

[실제 홈·보고 캡처](../product/workspaces.md)

## 재현

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m pytest backend/tests/accounts backend/tests/dashboard backend/tests/data/test_managed_sources.py backend/tests/cluster/test_auth.py -q
npm --prefix frontend test
npm --prefix frontend run build
python tools/improvement_acceptance.py --home-only
python tools/improvement_acceptance.py --ux-only
python tools/improvement_acceptance.py --workbench-only
python tools/capture_user_guide.py
python tools/check_docs.py
```

`test_workspaces.py`는 실제 로컬 카탈로그·업로드·다운로드·보드 저장으로 격리를 검사한다. JWT 테스트는 실제 서명을 확인하고 HTTP 미들웨어의 매 요청 선택 검사를 실행하되 계정 저장소는 대체한다. 실제 클러스터의 IdP 세션 갱신, 여러 API pod 및 S3 권한은 운영 인수에서 확인해야 한다. 조회 화면은 계정 권한을 변경하는 보안 역할이 아니다. 대시보드 저장 전 이탈 보호는 브라우저 기본 확인이며, 전처리·차트·채팅 임시 상태를 다른 공간으로 이전하지 않는다.

최종 실행: 백엔드 관련 묶음 189개 통과 후, 기본 실행에서 제외된 실제 예약 보고 캡처 3개를 `PRISM_RUN_BROWSER_TESTS=1`로 별도 실행해 모두 통과했다. 영어·일본어·아랍어, 저장 시간대와 일본어 다크 테마의 PNG 배경을 확인했다. 예약 보고는 편집기 대신 홈의 전용 보고 화면을 사용한다. 프런트엔드 22개 테스트 파일, 홈·UX·작업 화면 브라우저 검사, 프로덕션 빌드와 문서 링크 검사도 통과했다. Helm CLI가 없어 이번 환경에서 Helm 렌더링은 실행하지 않았다.
