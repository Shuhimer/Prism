# Prism 상세 구현 계획

[English](implementation-plan.md) · 한국어 · [로드맵](roadmap.ko.md) · [인수 시험](acceptance-plan.ko.md) · [검증 현황](release-readiness.ko.md)

기준 커밋은 `51b671c`입니다. 최초 CI 장애와 이전 작업은 [이전 계획](https://github.com/Shuhimer/Prism/blob/33f7a86/docs/development/implementation-plan.ko.md)에서 확인합니다.

## 0. main 안정성 확인

매일 실행되는 Repository health는 작업별 소요 시간과 실패, 의존성 PR 상태를 기록합니다. GitHub CLI 인증 후 저장소 루트에서 `python tools/repository_health.py --repo Shuhimer/Prism --require-stable`을 실행합니다. 같은 main 커밋에서 푸시 검사와 연속 이틀의 예약 검사가 통과해야 다음 단계로 넘어갑니다. 수동 실행은 야간 기록에서 제외합니다.

- 브라우저는 마이닝과 전처리 설정이 나타나면 필요한 경우 펼친 뒤 컨트롤을 측정합니다. 백엔드 작업이 멈추면 Actions 요약과 실패 증빙에서 시험 이름, 단계와 스택을 확인합니다.
- 대시보드 렌더링과 작업공간 로딩을 푸시에서 5회, 예약·수동 실행에서 30회 측정합니다. 저장소 변수 `PRISM_RENDER_P95_MS`에 승인된 한도를 설정하면 PR에서도 검사합니다.
- 같은 장비에서 승인한 mixed-load.json을 `PRISM_LOAD_BASELINE_JSON`에 설정하면 비교 검사를 켭니다. 기본 허용 증가율은 20%(`PRISM_LOAD_REGRESSION_PERCENT`), 작업별 p95 한도는 3초(`PRISM_LOAD_OPERATION_P95_SECONDS`)입니다.

## 1. 저장소 관리

1. 문서 전용 PR, 의존성 변경 PR, 의도적으로 시험에 실패하는 PR에서 `Validate Prism` 결과를 확인합니다. 각각 경량 검사 적용, Python과 npm 감사 성공, `Prism merge gate` 실패를 확인합니다. 실패 PR은 병합 없이 닫습니다. 검사 제공자가 GitHub Actions인지 확인합니다. 선택형 프로필 출시 전에는 후보에서 두 감사 워크플로를 수동 실행합니다.
2. 저장소 관리자가 현재 규칙과 기존 브랜치 보호 설정을 내보냅니다. 중복 규칙을 확인한 뒤 Settings → Rules → Rulesets에서 [main 규칙](https://github.com/Shuhimer/Prism/blob/main/.github/main-ruleset.json)을 가져옵니다. 최신 main을 반영한 PR, 대화 해결과 지정 검사 통과가 필수입니다. 강제 푸시·브랜치 삭제·우회를 차단합니다. 개인 저장소에서도 사용하도록 기본 승인 인원은 0명입니다. 독립 검토가 필요한 팀은 1명 이상으로 설정합니다.
3. 기존 규칙을 복원할 수 있는지 확인한 뒤 보호를 켭니다. 저장소 설정에서 병합된 브랜치 자동 삭제를 켜고 다음 일반 PR에서 동작을 확인합니다. 열린 PR의 브랜치는 보존합니다.
4. 의존성 PR은 새 검사 기준으로 갱신합니다. Actions 변경은 개별 검증하고 Python 최소 버전과 런타임 잠금 파일을 맞춘 뒤 커넥터를 시험합니다. Python 런타임과 아이콘 메이저 변경은 호환성과 화면 시험을 별도로 수행합니다.

## 2. 출시 후보

릴리스 담당자가 커밋과 레지스트리 다이제스트로 후보를 고정하고 먼저 마이그레이션합니다. API·워커·디스패처·유지보수 작업은 [같은 이미지](../install/07-images.ko.md)를 사용합니다. 이전 정상 다이제스트를 보관합니다. 두 복제본에서 재시도 중 요청 추적과 사용자 격리를 확인합니다. 격리 환경에서 변경된 스키마와 이전 이미지의 호환성을 시험합니다.

QA는 후보별로 새 증빙 폴더를 만들고 [인수 시험](acceptance-plan.ko.md)을 수행합니다. 전용 장비에서 동일 부하를 비교합니다. 실제 모델에는 승인된 합성 데이터만 전송합니다. 운영 담당자는 복구 목표를 먼저 기록하고 비어 있는 격리 대상으로 복원합니다. 검증 전까지 예약 복구는 중지합니다. 필수 증빙이 누락되거나 임곗값을 넘으면 출시를 보류합니다.

## 3. 병행 유지보수

- `backend/app/features/jobs`, `backend/app/bootstrap`와 `frontend/src/lib` 디렉터리 전체의 서식과 린트를 검사합니다. 디렉터리별로 확대하며 기계적인 서식 변경과 동작 변경을 분리합니다.
- 채팅 실행 루프와 실행 예산은 `agent_support/run.py`, `run_budget.py`에서 관리합니다. 공개 함수와 체크포인트 호환성을 검증합니다. 경과 시간 자체를 검증하는 시험은 유지합니다.
- 데이터셋 순환 검사, Parquet 파일 경계, HTTPS 주소 구성을 공유합니다. 엔진별 SQL·스트리밍·결측 처리와 인증은 각 구현에 유지하고 동작 동등성 시험 후 추가 통합합니다.
- [번역 현황](localization-inventory.ko.md)의 완전 일치 20개 그룹은 통합했습니다. 새 중복을 검토할 때 결과 필드와 도구 ID를 유지합니다.
