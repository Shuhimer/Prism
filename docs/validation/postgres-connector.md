# PostgreSQL 실제 연결 검증

2026-11-07, 임시 PostgreSQL **17.11** (`postgres:17-alpine`)과 임시 로컬 API를 실행해 검증했습니다. mock DB가 아닙니다. 테스트용 12,000행·8컬럼, 날짜·일시·정수·실수·문자·참거짓·decimal·결측값을 사용했습니다. 서비스 접속 계정은 SELECT 권한만 가지며, 원천 변경은 별도의 시험 관리자 계정으로 수행했습니다.

## 실제 수행 결과

| 순서 | 동작 | 결과 |
| --- | --- | --- |
| 1 | 관리자 UI에서 PostgreSQL 연결 등록 | 기본 제한 시간 60초. URI는 비밀번호 입력으로 처리하며 저장 후 API에 반환하지 않음 |
| 2 | UI 연결 테스트 | 실제 로그인·SELECT 1 성공 |
| 3 | `:dt` 날짜 파라미터 SQL 테스트 | 실제 PostgreSQL 실행, 100행 미리보기 성공 |
| 4 | 갱신 가능한 SQL 데이터셋 등록 | 전체 12,000행 추출·프로파일·자료형 생성 성공 |
| 5 | 원천에 1행 INSERT 후 서비스 갱신 | 새 성공 버전 게시, 12,001행으로 변경, 탐색 화면에서 조회 |
| 6 | 실행일 기반 파라미터 | 실행 시 날짜 계산 후 실제 DB에 바인딩 성공 |
| 7 | 허용 목록 외 테이블 / DELETE / 빠진 파라미터 | 각각 403 / 422 / 422로 차단. 원천 행 수 유지 |
| 8 | 1초 제한의 큰 교차 집계 | 실제 statement timeout으로 약 **1.09초**에 실패. 이후 정상 쿼리 성공 |
| 9 | 잘못된 비밀번호 | 안전한 오류, 비밀번호·DSN 노출 없음. 시험용 실패 연결은 제거 |

[실제 연결 테스트 성공](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/postgres-connector/01-postgres-connection.png)

[날짜 파라미터와 SQL 미리보기](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/postgres-connector/02-postgres-sql-preview.png)



생성된 서비스 컬럼은 BIGINT, TIMESTAMP, DATE, VARCHAR, DOUBLE, BOOLEAN, DECIMAL(4,2), VARCHAR였습니다. 원천 전체에서 타입별 조회와 결측값 처리를 확인했습니다. 이는 모든 PostgreSQL 확장 자료형·바이너리·배열 지원을 의미하지 않습니다.

## 재현

Docker 로컬 소켓, 프로젝트 Python 의존성, Playwright Python 패키지와 `/usr/bin/chromium`, 빌드된 프런트엔드가 필요합니다. 서비스 의존성·브라우저 준비는 [개발 안내](../development/README.md), [설치 가이드](../install/README.md)를 참고하세요.

```bash
npm run build --prefix frontend
.venv/bin/python tools/postgres_connector_qa.py --output /tmp/prism-postgres-qa
```

도구가 PostgreSQL 컨테이너·읽기 전용 계정·시험 테이블·로컬 API를 생성하고 브라우저 검증을 실행합니다. 임의의 비밀번호는 임시 비공개 파일로만 전달하고 보고서에 쓰지 않습니다. 비어 있는 로컬 포트를 선택하고 DB는 loopback에만 바인딩합니다. 이미지가 없으면 Docker가 공식 이미지를 가져옵니다. 완료/실패 시 해당 도구가 만든 API와 DB 컨테이너를 정리합니다. 기존 서비스나 DB를 사용하지 않습니다.

`tools/postgres_connector_acceptance.py`는 이미 준비한 **폐기 가능한 loopback `prism_qa` DB와 API**에서만 사용할 수 있는 하위 도구입니다. 운영 URL·운영 계정으로 실행하지 마세요. 테스트는 원천 행을 추가하고 임시 서비스에 연결·데이터셋을 등록합니다.

기계 판독 결과·이미지 해시를 보관했습니다. 로컬 단일 API·PostgreSQL 검증이며 Kubernetes/Celery 실환경, 원격 TLS·VPN, 스케줄러의 시간 경과 실행, 다른 DB 제품, 대용량 운영 SLA 검증은 아닙니다. 실제 동작을 막는 제품 오류는 이번 경로에서 재현되지 않았습니다.
