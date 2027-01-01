# 운영 가이드

[English](README.md) · 한국어

팀 서비스를 운영하면서 필요한 작업을 선택하세요. 관리 명령은 실행 환경의 PostgreSQL·객체 저장소 설정을 사용합니다. [문서 목차](../README.ko.md) · [설치 가이드](../install/README.ko.md)

| 작업 | 문서 |
| --- | --- |
| 배포 전 요구 사항과 접속 상태 확인 | [운영 인수](production-readiness.md) · [설치 후 점검](../install/06-operations.ko.md) |
| 대기 중인 작업, 오류율, 남은 저장 공간 확인 | [운영 지표와 저장소 정리](monitoring-gc.ko.md) |
| 이용 이력·휴지통 보존 기간과 메일 보고서 관리 | [보존 정책과 예약 보고서](retention-reporting.md) |
| AI 제공자 및 작업 운영 | [AI 에이전트 운영](ai-agent.md) |
| 외부 AI 도구에서 Prism 연결 | [MCP 설정](mcp.ko.md) · [외부 MCP 서버 연결](external-mcp.ko.md) |
| PostgreSQL·객체 저장소 백업 및 복원 | [백업과 격리 복원](backup-restore.ko.md) |

## API 요청 추적

응답의 `X-Request-ID`로 API 로그에서 `http.request` 이벤트를 찾으세요. 대기열에 등록된 작업은 `job.submit` 이벤트의 `job_id`로 디스패처와 워커 로그에서 추적할 수 있습니다. 재시도 시 `attempt`는 증가하고 최초 요청 ID는 유지됩니다. 기존 작업을 재사용하면 `job.submit` 이벤트에서 새 요청과 기존 작업 ID를 연결합니다.

이벤트는 JSON 한 줄로 기록되며 경로 템플릿, 밀리초 단위 소요 시간, 결과를 포함합니다. API, 디스패처 및 워커에 `PRISM_LOG_FORMAT=legacy`를 설정하면 기존 로그 형식과 요청 ID 응답 헤더를 사용할 수 있습니다. 로컬 관리형 소스 스케줄러는 워크스페이스 목록 조회와 개별 워크스페이스 처리 실패를 각각 경고하며, 같은 경고는 분당 최대 한 번 기록합니다.

## 복원 리허설·검증 기록

빈 복원 환경을 준비하고 백업, 복원, 검증 명령을 차례로 실행하세요. 각 명령의 종료 코드와 기록 보관 위치는 [복원 절차](backup-restore.ko.md)에 있습니다.

## CI 동작

- 풀 리퀘스트에 새 커밋이 올라오면 이전 실행은 취소됩니다. `main` 실행은 취소되지 않습니다.
- `checks` 작업(의존성 잠금, 문서 링크, 에이전트 API 계약)은 항상 실행됩니다. 문서(`docs/**`, `*.md`)만 바꾼 풀 리퀘스트는 백엔드, 프런트엔드, 클러스터, 브라우저 작업을 건너뛰며, `main` 푸시와 수동 실행에서는 항상 실행됩니다.
- 모든 작업에 제한 시간이 있고 pip와 Playwright 브라우저를 캐시하며 이미지 빌드는 GitHub Actions 레이어 캐시를 사용합니다.
- `security-audit.yml`은 `main` 푸시와 의존성 풀 리퀘스트에서 `Validate Prism`과 함께 실행되며 수동으로도 실행할 수 있습니다. `tools/audit_dependencies.py`로 모든 Python 고정 버전을, `npm audit`로 npm 패키지를 확인합니다.
- `backend/security-exceptions.toml`에는 수정 릴리스가 없어 임시로 수용한 Python 권고를 적습니다. 항목마다 담당자와 사유가 필요하고 최대 30일간 유효합니다. 마지막 7일 동안 감사가 경고합니다. 항목이 만료되거나, 잠긴 버전과 다르거나, 더는 해당하지 않거나, 수정 릴리스가 나오면 감사가 실패합니다. 연장하기 전에 권고를 다시 검토하고 두 날짜를 모두 갱신하세요.
- 시간에 맞춰 자동으로 실행되는 워크플로는 없습니다. 새 권고와 만료가 다가온 예외는 다음 `main` 푸시, 의존성 풀 리퀘스트 또는 `security-audit.yml` 수동 실행에서 드러납니다. 변경이 뜸한 기간에는 수동으로 실행하세요.
- `health.yml`은 수동으로 실행합니다. 현재 `main` 커밋의 최신 푸시 또는 수동 `Validate Prism` 실행이 실패했으면 실패합니다.
- Dependabot이 주간 묶음 업데이트 PR을 엽니다.
- 런타임 이미지는 API 역할 기준으로 8000번 포트의 `/api/health`를 확인하는 `HEALTHCHECK`를 포함합니다.
