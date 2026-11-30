# 운영 가이드

[English](README.md) · 한국어

팀 서비스를 운영하면서 필요한 작업을 선택하세요. 관리 명령은 실행 환경의 PostgreSQL·객체 저장소 설정을 사용합니다. [문서 목차](../README.ko.md) · [설치 가이드](../install/README.ko.md)

| 작업 | 문서 |
| --- | --- |
| 배포 전 요구 사항과 접속 상태 확인 | [운영 인수](production-readiness.md) · [설치 후 점검](../install/06-operations.ko.md) |
| 대기 중인 작업, 오류율, 남은 저장 공간 확인 | [운영 지표와 저장소 정리](monitoring-gc.md) |
| 이용 이력·휴지통 보존 기간과 메일 보고서 관리 | [보존 정책과 예약 보고서](retention-reporting.md) |
| AI 제공자 및 작업 운영 | [AI 에이전트 운영](ai-agent.md) |
| PostgreSQL·객체 저장소 백업 및 복원 | [백업과 격리 복원](backup-restore.md) |

## 복원 리허설·검증 기록

빈 복원 환경을 준비하고 백업, 복원, 검증 명령을 차례로 실행하세요. 각 명령의 종료 코드와 기록 보관 위치는 [복원 절차](backup-restore.md)에 있습니다.
