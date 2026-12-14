# 운영 가이드

[English](README.md) · 한국어

팀 서비스를 운영하면서 필요한 작업을 선택하세요. 관리 명령은 실행 환경의 PostgreSQL·객체 저장소 설정을 사용합니다. [문서 목차](../README.ko.md) · [설치 가이드](../install/README.ko.md)

| 작업 | 문서 |
| --- | --- |
| 배포 전 요구 사항과 접속 상태 확인 | [운영 인수](production-readiness.md) · [설치 후 점검](../install/06-operations.ko.md) |
| 대기 중인 작업, 오류율, 남은 저장 공간 확인 | [운영 지표와 저장소 정리](monitoring-gc.md) |
| 이용 이력·휴지통 보존 기간과 메일 보고서 관리 | [보존 정책과 예약 보고서](retention-reporting.md) |
| AI 제공자 및 작업 운영 | [AI 에이전트 운영](ai-agent.md) |
| 외부 AI 도구에서 Prism 연결 | [MCP 설정](mcp.ko.md) · [외부 MCP 서버 연결](external-mcp.ko.md) |
| PostgreSQL·객체 저장소 백업 및 복원 | [백업과 격리 복원](backup-restore.md) |

## 복원 리허설·검증 기록

빈 복원 환경을 준비하고 백업, 복원, 검증 명령을 차례로 실행하세요. 각 명령의 종료 코드와 기록 보관 위치는 [복원 절차](backup-restore.md)에 있습니다.

## CI 동작

- 풀 리퀘스트에 새 커밋이 올라오면 이전 실행은 취소됩니다. `main` 실행은 취소되지 않습니다.
- `checks` 작업(의존성 잠금, 문서 링크, 에이전트 API 계약)은 항상 실행됩니다. 문서(`docs/**`, `*.md`)만 바꾼 풀 리퀘스트는 백엔드, 프런트엔드, 클러스터, 브라우저 작업을 건너뛰며, `main` 푸시와 수동 실행에서는 항상 실행됩니다.
- 모든 작업에 제한 시간이 있고 pip와 Playwright 브라우저를 캐시하며 이미지 빌드는 GitHub Actions 레이어 캐시를 사용합니다.
- `security-audit.yml`이 매주(수동 실행 가능) `pip-audit`와 `npm audit`를 실행하고, Dependabot이 주간 묶음 업데이트 PR을 엽니다.
- 런타임 이미지는 API 역할 기준으로 8000번 포트의 `/api/health`를 확인하는 `HEALTHCHECK`를 포함합니다.
