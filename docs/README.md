# 문서 안내와 현행 기능 계약

문서는 **현행 사용·운영 안내**와 **특정 시점의 검토·측정 기록**으로 구분한다. 과거 검토에서 “없다” 또는 “미구현”이라고 한 항목을 현재 제품 상태로 해석하지 않는다. 테스트 건수와 성능 수치는 기록된 실행의 결과이며 이후 커밋의 결과로 자동 승계하지 않는다.

## 현행 안내

| 영역 | 문서 | 소스 기준 |
| --- | --- | --- |
| 설치·인프라·연동 | [설치 가이드](install/README.md) | Dockerfile, Helm, 환경변수·커넥터 |
| 개발·계층·모듈 검사 | [개발 안내](development.md) | 기능 폴더, 공통 기반, 테스트 실행기 |
| 릴리스 기능 계약 | [12개 개선 구현](implementation-12.md) | 결과 근거, 의미 메타데이터, 저장 AI, 작업 복귀 |
| cluster 실행 | [cluster](cluster.md) | queue, dispatcher, repository, auth |
| 데이터 연결 보장 | [커넥터 계약](connector-guarantees.md) | connectors, lake_connectors |
| SQL 갱신 | [SQL 스냅샷](managed-sql-refresh.md) | managed_sources, assets |
| GUI·Python 전처리 | [전처리](data-preparation.md) | preparation, python_preparation |
| AI | [운영](ai-agent-operations.md), [설계](ai-agent-architecture.md), [UI 계약](../frontend/AI_AGENT.md) | agent, ai_models, ai_usage, AgentWidget |
| 이력·보존·보고서 | [운영 정책](operations-retention-reporting.md) | activity, assets, report_delivery |
| 언어·시간대 | [다국어](localization.md) | localization, i18n, preferences |
| 관측·백업·복구 | [운영 절차](operations.md), [환경별 인수](production-readiness.md) | metrics, maintenance, backup_restore |

## 이번 대조에서 정리한 불일치

- AI 위젯은 필터 변경마다 자동 호출하지 않는다. 명시적으로 생성한 설명을 저장하고 재열람·외부 공유는 저장 결과를 읽는다.
- SQL 이전 버전 보존·복구와 참조 기반 파일 정리는 구현되어 있다. Direct Query·CDC·증분 갱신은 별개다.
- migration은 초기 v3에 고정되지 않는다. 현재 코드의 순서형 ledger가 기준이다.
- GitHub CI 정의와 실제 실행 경로가 존재한다. 옛 인증 실패 기록을 현재 연결 상태로 표시하지 않는다.
- 기본 cluster 경로에는 RWX가 필요 없지만 자유 Python Job에는 전용 RWX가 필요하다.
- 데이터셋 처리와 대시보드 저장/복구는 기능별 업무 서비스를 사용한다. `main.py`는 ASGI 진입점이며 worker가 import하지 않는다.
- 프록시가 전달하는 ID/access token 종류와 backend issuer/audience를 일치시켜야 한다.

## 시점 기록

`research/`, `reviews/`, `service-review.md`, `bi-product-review.md`, `service-improvement-roadmap.md`, UI 검토 문서와 벤치마크 보고서는 당시 근거다. 검토 모델·토론 내용·원래 측정치를 소급해서 바꾸지 않는다. 새 검증 결과는 새 커밋의 기록으로 남긴다. `production-readiness.md`의 환경 인수 결과 역시 해당 운영 환경의 검증을 별도로 요구한다.

## 갱신 규칙

기능 변경 시 소스와 함께 해당 현행 문서·모듈 테스트를 수정한다. 새로운 설정은 기본값·범위·Secret 여부·적용 프로세스·재시작 필요성을 적는다. 과거 기록을 참조할 때 기준 시점을 명시한다. 새 파일 이동은 테스트·스크립트·CI·현행 문서 경로까지 함께 갱신한다.
