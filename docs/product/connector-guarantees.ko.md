# 연결 지원 및 검증 범위

[English](connector-guarantees.md) · **한국어**

모든 연결은 등록된 읽기 범위에서 데이터를 추출해 서비스의 불변 스냅샷으로 저장한다. 기본 timeout은 60초이고 사용자가 1~3,600초 범위에서 변경한다. 원본 시스템의 공통 기준 시점, 모든 드라이버의 강제 취소, 모든 자료형의 무손실 변환을 보증하지 않는다. `/api/connectors`의 `capabilities`와 연결 화면에서도 이 범위를 표시한다.

| 종류 | 현재 동작 | 저장소의 검증 종류 | 배포 환경에서 확인할 사항 |
|---|---|---|---|
| PostgreSQL | 전체 추출, 선택적 동일 논리 ID 갱신 | 실제 일회용 PostgreSQL 통합 테스트·Arrow 자료형 시험 | 읽기 권한, NUMERIC 정밀도, timezone, 부하·timeout |
| MySQL / MariaDB | SQLAlchemy 전체 추출·갱신 | 드라이버/SQL 경로와 설정 계약 | 실제 서버 버전, DECIMAL, 읽기 격리·취소 |
| Oracle | SQLAlchemy 전체 추출·갱신 | 설정·자료형 계약 | NUMBER·날짜, thin driver 지원, 권한 |
| SQL Server | FreeTDS ODBC 전체 추출·갱신 | 설정·자료형 계약 | 드라이버 설치, TLS, 문자 인코딩·정밀도 |
| SQLite / DuckDB | 전체 추출·갱신 | 실제 로컬 DB 추출 테스트 | 파일 접근 허용, 읽기 전용, 원본 잠금 |
| ClickHouse / Trino / Snowflake | SQLAlchemy 전체 추출·갱신 | 설정·자료형·경로 계약 | 서비스 권한·비용·원격 네트워크·취소 |
| 관리자 JDBC | 해시 검증된 등록 JAR·전체 추출·갱신 | JVM/JDBC 설정·해시 계약, 별도 H2 smoke 도구 | JAR 신뢰, DB별 타입·timeout·JVM 호환 |
| S3 | 허용 버킷/prefix 객체를 스냅샷으로 가져오기 | 일회용 S3 호환 서비스 통합 및 범위 제한 | IAM, versioning, endpoint, 대용량 전송 |
| GCS / Azure Blob | 허용 객체 스냅샷 | SDK 계약·경로 제한 시험 | 공급자 계정과 실제 객체 접근 |
| HTTPS / SFTP | 허용 경로의 파일 스냅샷 | 응답·timeout·경로 제한 계약 | 인증서/host key, 자격증명, 크기 제한 |
| Delta / Iceberg | 테이블 스냅샷 추출 | 실제 로컬 테이블 테스트 | catalog·객체 저장소 권한·중첩 타입 |
| BigQuery / Athena | 조회 결과를 스냅샷으로 저장 | SDK 응답·페이지·형식·예산 계약 | 실제 과금/권한·원본 변경·취소 |
| REST | 등록된 페이지 경로 추출 | 모의 응답·페이지 범위 계약 | API별 페이지 일관성·레이트 제한 |

`remote_deployment_verified:false`는 사용자의 운영 대상에 접속해 검증한 것이 아니라는 뜻이다. 로컬 DB나 일회용 클러스터 통합 테스트의 성공과 구분한다. precision은 schema-dependent이며 고정소수점이 부동소수점으로 변환되는 경로가 있으므로 금액·고정소수점 사용자는 원본과 표본 및 집계값을 대조해야 한다.

이번 구현은 증분·CDC·원본 직접 조회 모드를 추가하지 않는다. 관련 기능은 F14 보류 상태를 유지한다.
