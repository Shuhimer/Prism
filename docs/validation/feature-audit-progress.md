# 36개 기능 영역 반복 점검 최종 현황

2026-11-08, 기준638db15 이후 새로 수행한 **36영역·189회 전체 범위 검토**다. 이전18묶음의 완료/회차를 계승하지 않았다. 기능별 최대50회이며, 새 개선이 나오면 무개선 카운터를0으로 되돌리고 **전체 범위3회 연속 무개선**일 때만 종료했다. 준비 실패/같은 명령 재시도·개별 코드/테스트/UI 작업을 별도 회차로 더하지 않았다. 독립 범위는 병행하고 공통 수정의 영향을 받은23·27 등은 재개했다.

아래 종료는 이 검토의 기능·UI/API·경계/실패/경합·권한·소스/문서 범위 판정이다. 운영 서비스의 모든 데이터·외부 공급자·자원/부하에서 무결함을 보장하는 의미가 아니다. **36 설치 영역의 새 앱 이미지 실행 인수는 디스크 제약으로 미완료**이며 별도 표시한다.

| 번호 | 기능 영역 | 실제 회차 | 마지막 연속 무개선3회 | 판정 | 상세 근거 |
| --- | --- | ---: | --- | --- | --- |
| 01 | 홈·워크스페이스·메뉴 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-core.md) |
| 02 | 데이터 관리 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-data.md) |
| 03 | 데이터 연결자 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-data.md) |
| 04 | SQL 데이터셋 | 9 | R7–R9 | 종료 | [회차·검증·캡처](audit36-data.md) |
| 05 | 데이터 탐색 | 9 | R7–R9 | 종료 | [회차·검증·캡처](audit36-exploration.md) |
| 06 | 공통 데이터 테이블 | 10 | R8–R10 | 종료 | [회차·검증·캡처](audit36-tables.md) |
| 07 | GUI 전처리 | 5 | R3–R5 | 종료 | [회차·검증·캡처](audit36-preparation.md) |
| 08 | Python 전처리 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-preparation.md) |
| 09 | 다중 데이터 모델링 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-preparation.md) |
| 10 | 데이터 관계 모델 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-preparation.md) |
| 11 | 차트 빌더 | 10 | R8–R10 | 종료 | [회차·검증·캡처](audit36-visual.md) |
| 12 | 기술통계·분포 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-statistics.md) |
| 13 | 통계 검정 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-statistics.md) |
| 14 | 상관·연관 | 5 | R3–R5 | 종료 | [회차·검증·캡처](audit36-statistics.md) |
| 15 | 회귀·분류 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-statistics.md) |
| 16 | 시계열·변화점 | 5 | R3–R5 | 종료 | [회차·검증·캡처](audit36-statistics.md) |
| 17 | 군집·차원 축소 | 9 | R7–R9 | 종료 | [회차·검증·캡처](audit36-mining.md) |
| 18 | 이상치 탐지 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-mining.md) |
| 19 | 생존 분석 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-mining.md) |
| 20 | 예측 시뮬레이션 | 5 | R3–R5 | 종료 | [회차·검증·캡처](audit36-mining.md) |
| 21 | 분석 결과·저장 모델 | 7 | R5–R7 | 종료 | [회차·검증·캡처](audit36-mining.md) |
| 22 | 재사용 지표 | 6 | R4–R6 | 종료 | [회차·검증·캡처](audit36-visual.md) |
| 23 | 대시보드 편집 | 6 | R4–R6 | 종료 | [회차·검증·캡처](audit36-visual.md) |
| 24 | 대시보드 인터랙션 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-visual.md) |
| 25 | 보고·내보내기 | 6 | R4–R6 | 종료 | [회차·검증·캡처](audit36-report-export.md) |
| 26 | 공유 권한 | 7 | R5–R7 | 종료 | [회차·검증·캡처](audit36-sharing.md) |
| 27 | AI 모델 설정 | 9 | R7–R9 | 종료 | [회차·검증·캡처](audit36-ai.md) |
| 28 | AI 대화·컨텍스트 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-ai.md) |
| 29 | AI 도구·자동 작업 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-ai.md) |
| 30 | 개인 설정 | 3 | R1–R3 | 종료 | [회차·검증·캡처](audit36-core.md) |
| 31 | 계정·관리자 권한 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-core.md) |
| 32 | 데이터 빌드·스케줄 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-core.md) |
| 33 | 보고서 예약·SMTP | 6 | R4–R6 | 종료 | [회차·검증·캡처](audit36-reports.md) |
| 34 | 작업·운영 이력 | 5 | R3–R5 | 종료 | [회차·검증·캡처](audit36-operations.md) |
| 35 | 삭제·보존·복구 | 4 | R2–R4 | 종료 | [회차·검증·캡처](audit36-core.md) |
| 36 | 설치·배포·확장 | 4 | R2–R4 | 검토 종료·이미지 인수 제약 | [회차·검증·캡처](audit36-core.md) |

[기계 판독 장부](audit36-progress.json) · 검증 명령: `.venv/bin/python tools/check_audit36.py`. 영역36개·회차상한50·마지막연속3회·종료 보고서·명시적 인수 제약을 검사한다. 실제 회차별 소스/조건/캡처는 각 상세 보고서와 `evidence/`에 보관한다.

## 주요 개선

- 신규 원격 SQL 자동 갱신 기본 **60분**. 기존 예약·명시적 수동 설정은 유지하며 SQLite·DuckDB 파일은 교체로 갱신한다. SQL 테스트 이후 연결 revision 변경, scheduler 첫 작업과 등록의 경합, JDBC 정상 종료를 보강했다.
- 정밀 Decimal·큰 정수의 표/헤더 구간·GUI/SQL preview·로컬 정렬/필터를 일치시키고, 기존 preview를 한 번만 보정한다. 중첩 팝업은 해당 창·상위 dialog에서 열고 포커스/스크롤을 복구한다.
- 통계의 유효 대응/상수 입력·쌍별 관측 수, 시간대 예측·연속 축, 군집 진단·시뮬레이션·저장 모델의 입력 검증과 복구를 개선했다.
- 차트/지표/GUI 전처리의 중복 생성·응답 경합·실패 후 재시도, 대시보드 차트 클릭 시 레이아웃 이동과 공유 패널의 응답/모바일 배치를 수정했다.
- 설정 초안/재시도/동시 저장, AI·SMTP 목적지 변경 시 저장 인증정보 재사용, 작업 상세·목록·이력 조회 경쟁을 보강했다.
- PDF 로딩/오류 차단, PNG 보기 변경 취소/복구, 원본 데이터 이름·정확한 다운로드 안내를 적용했다. XLSX의 intrinsic 한도와 정밀값/시각 보존을 공통 streaming writer로 통합했다. 데이터셋의 컬럼 수를 제한한 것이 아니다.

## 최종 통합 검증

| 검사 | 결과 | 범위/제한 |
| --- | --- | --- |
| 백엔드 전체 | **2075 passed,103 skipped**,490.14초 | 선택 인프라/브라우저는 아래 별도 opt-in 검증. 묶음별 반복 결과를 합산하지 않음 |
| 프런트 전체 | **281 passed,0 skipped** | Node22.23.4, 모듈별 테스트. 이전Node24 실행과 중복 합산하지 않음 |
| 실제 클러스터 전체 | **102 passed,0 skipped**,336.83초 | 실제 PostgreSQL/RabbitMQ/S3, JWT2API·별도worker/dispatcher, GPU브라우저/공유/복구/백업. Kubernetes 실제Pod 배포가 아닌 프로세스 fixture |
| 타입 검사·production 빌드 | 통과 | Node22.23.4, 최종 `frontend/dist`. 번들 크기 경고는 남음 |
| 언어/의존성/문서/import 경계 | 통과 |12개 언어 각3571키·영어 fallback·placeholder, lock일치, 로컬 문서링크 및공용helper 경계 |
| 실제 로컬 SMTP | 통과 | STARTTLS·PNG·예약 발송, 외부 메일 미발송 |
| 실제 Python executor |4건 통과 | 비루트·read-only·network none/timeout/출력경계. 운영CNI 인수가 아님 |
| Helm·예제·CRD | 통과 | [버전별 실제 렌더/strict schema](audit36-install-crosscheck.md). 실제 apply/controller/PVC 검증 아님 |

통합 검사에서 발견한 테스트 구조도 수정했다. 공유/작업 helper를 실행 테스트 밖 `tests/support/`로 분리했고, 이름 변경은 실제 Enter/blur 확정 계약으로 브라우저 검사를 수정했다. 누적된 테스트 카탈로그 때문에 GC가 의도된 시간 예산에서 안전하게 defer한 경우를 무조건 실패로 보던 검사는, 해당 시나리오만 독립 DB에 격리했다. 삭제 보호·실제5초 예산·트랜잭션 검사는 완화하지 않았다. 격리/경계5건 후 전체102건을 다시 통과했다.

원본 전체 로그는 실행 환경의 `/tmp/audit36-{backend-complete,frontend-complete,cluster-isolated-final,production-build}.log`에 있으며 자격증명을 포함할 수 있는 런타임 env/원시 로그는 Git에 올리지 않는다. [안전한 요약 JSON](evidence/audit36-integration.json)에 최종 수치와 재현 범위를 보관한다.

## 설치 인수 제약

새 앱 이미지 실행 검사는 실제 사전 실행했지만 Docker vfs에서 **4.2GiB 여유 < 최소8GiB**로 중단했다. 새 앱 이미지 빌드/기동 성공으로 기록하지 않는다. 데이터/볼륨을 지우거나 검사 기준을 낮추지 않았다. 별도의 충분한 빌드/실행 호스트에서 [이미지 설치·비루트 기동](../install/07-images.md)을 인수해야 한다. 운영 Kubernetes 배포는 사용자 담당이며, 운영 CNI/RWX/OIDC·상용 DB/모델/메일 목적지와1억행 SLA는 이번 기능 검토로 인수하지 않는다.

## 사용자 문서와 실제 화면

[현재 사용자 가이드](../product/user-guide.md) · [SQL 갱신](../product/sql-refresh.md) · [통계 입력](../product/statistics-input-guide.md) · [정기 보고](../product/report-schedules.md) · [운영 화면](../product/operations.md) · [대시보드](../product/dashboards.md)

[실제로 내보낸9객체 대시보드 PNG](../images/audit36-report-export/06-dashboard.png) · [원본명·XLSX 사전 한도](../images/audit36-report-export/06-excel-column-limit.png) · [오류 차단 안내](../images/audit36-report-export/06-print-error-warning.png)

이전 범위별 검토는 [과거18묶음 결과](remaining-features-review-20261108.md)에 남겨 두며 이번36영역 완료 근거와 혼동하지 않는다.
