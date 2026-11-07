# 쿼리 데이터셋 테스트와 최종 등록

2026-11-07, 로컬 H2 2.3.232 JDBC 파일 DB와 실제 API·Chromium으로 검증했습니다. DB 종류별 추가 전수 실행 대신 JDBC 공통 경로를 사용했습니다.

## 동작

- 선택한 연결의 허용 테이블을 바로 표시합니다. 검색·5개 단위 페이지 이동과 SQL 삽입을 지원합니다.
- 기본 SELECT에서 테이블을 선택하면 대상을 바꿉니다. 작성 중인 쿼리는 커서 위치에 이름만 삽입합니다. 식별자의 공백·예약어·대소문자와 따옴표를 DB 문법에 맞춰 처리합니다.
- SQL 테스트는 최대 100행을 조회합니다. 테스트나 등록 확인 창 열기는 데이터셋·관리형 원본을 생성하지 않습니다.
- 테스트 성공 후 **등록 내용 확인 → 확정하여 등록**을 거칩니다. 확인 전 SQL·매개변수·시간대·제한 시간을 바꾸면 재테스트해야 합니다. 이름만 바꾸면 결과 검증은 유지합니다.
- 확인 창에서 수정·Esc로 돌아갈 수 있고 포커스는 원래 버튼으로 돌아옵니다. 실행 중에는 연결·이름·제한 시간도 편집을 막습니다.
- 갱신형 원본과 고정 스냅샷 모두 같은 확인 단계를 사용합니다. 등록 시 전체 쿼리를 실행하므로 미리보기 시점과 동일한 원천 상태를 보장하지는 않습니다.

## 검증

프런트엔드 전체 검사와 관련 SQL·관리형 원본·업로드 DB 회귀 검사를 함께 수행했습니다. 프런트엔드 42개, 관련 백엔드 63개, 12개 언어 카탈로그와 프로덕션 빌드가 통과했습니다.

`tools/sql_registration_browser.py`는 임시 H2 파일 DB, 13개 허용 테이블과 120행의 실제 원천을 준비합니다. 관리자 연결 등록 → 테이블 검색/페이지/삽입 → SQL 테스트 → 매개변수·SQL 변경으로 무효화 → 이름 변경 → 확인 창/키보드 복원 → 갱신형·스냅샷 최종 등록을 수행합니다. 실제 공백 테이블 `PUBLIC.Order Details`도 JDBC로 조회합니다.

미리보기 100행과 최종 등록 120행을 구분하고, 확인 전 생성된 자산이 없음을 API로 검사합니다. 0행 테스트의 등록 차단, 라이트/다크 테마와 390px 화면에서 가로 넘침·확정 버튼 접근도 검사합니다. API나 JDBC 응답을 모의하지 않습니다.

```bash
npm --prefix frontend run build
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python tools/sql_registration_browser.py \
  --jar .tools/h2-2.3.232.jar --output /tmp/prism-sql-registration
```

현재 체크아웃의 Python 환경, Java, H2 JAR, Chromium이 필요합니다. 임시 포트·카탈로그·DB를 사용하고 서버를 종료합니다. 출력에는 화면·결과 JSON·로컬 API 로그가 남습니다. 실제 외부 DB별 문법·권한 인수를 대신하는 범위는 아닙니다.

![SQL 테스트와 허용 테이블](../images/sql-registration/query-preview.png)

![최종 등록 확인](../images/sql-registration/registration-light.png)

![모바일 다크 테마 등록 확인](../images/sql-registration/registration-mobile.png)
