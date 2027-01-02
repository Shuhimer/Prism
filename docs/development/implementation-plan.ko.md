# Prism 상세 구현 계획

[English](implementation-plan.md) · 한국어 · [로드맵](roadmap.ko.md) · [인수 시험](acceptance-plan.ko.md) · [검증 현황](release-readiness.ko.md)

기준 커밋은 `7b3c2d7`입니다. 최초 CI 장애와 이전 작업은 [이전 계획](https://github.com/Shuhimer/Prism/blob/33f7a86/docs/development/implementation-plan.ko.md)에서 확인합니다.

## 0. main 안정성 확인

수동으로 실행하는 Repository health는 작업별 소요 시간과 실패, 의존성 PR 상태를 기록합니다. GitHub CLI 인증 후 저장소 루트에서 `python tools/repository_health.py --repo Shuhimer/Prism --require-stable`을 실행합니다. 같은 main 커밋에서 푸시 검사와 그 뒤의 수동 `Validate Prism` 실행이 통과해야 다음 단계로 넘어갑니다. 수동 실행은 GitHub Actions에서 `main`을 선택해 시작합니다.

- 브라우저는 마이닝과 전처리 설정이 나타나면 필요한 경우 펼친 뒤 컨트롤을 측정합니다. 백엔드 작업이 멈추면 Actions 요약과 실패 증빙에서 시험 이름, 단계와 스택을 확인합니다.
- 대시보드 렌더링과 작업공간 로딩을 푸시에서 5회, 수동 실행에서 30회 측정합니다. 저장소 변수 `PRISM_RENDER_P95_MS`에 승인된 한도를 설정하면 PR에서도 검사합니다.
- 같은 장비에서 승인한 mixed-load.json을 `PRISM_LOAD_BASELINE_JSON`에 설정하면 비교 검사를 켭니다. 기본 허용 증가율은 20%(`PRISM_LOAD_REGRESSION_PERCENT`), 작업별 p95 한도는 3초(`PRISM_LOAD_OPERATION_P95_SECONDS`)입니다.

상태 검사는 인증된 `gh`로 GitHub REST API를 사용합니다. 현재 커밋의 증빙은 표시 건수와 별도로 조회합니다. 보고서 생성에 성공해도 `collecting`일 수 있으므로 `phase_zero_passed`와 실행 ID를 확인합니다. 현재 커밋의 최신 푸시 또는 수동 실행이 실패했으면 `failing`을 보고하고 워크플로가 실패합니다. `delete_on_merge`가 null이면 토큰으로 해당 설정을 조회할 수 없습니다. 관리자 권한으로 확인합니다.

CI는 성능 설정이 없으면 요약에 경고하고 잘못된 값은 거부합니다. 두 기준을 승인한 뒤 `PRISM_REQUIRE_PERFORMANCE_BUDGETS=true`로 설정하면 누락도 거부합니다. 환경변수는 로컬에서 `python tools/performance_policy.py`로 검증합니다. 전체 검사를 실행하는 PR에서 클러스터 p95 15개 비교와 작업공간의 렌더링 한도 검사가 실제로 통과했는지 확인합니다. 문서 PR의 설정 검사만으로 성능은 확인할 수 없습니다.

## 1. 저장소 관리

1. 문서 전용 PR, 의존성 변경 PR, 의도적으로 시험에 실패하는 PR에서 `Validate Prism` 결과를 확인합니다. 각각 경량 검사 적용, Python과 npm 감사 성공, `Prism merge gate` 실패를 확인합니다. 실패 PR은 병합 없이 닫습니다. 검사 제공자가 GitHub Actions인지 확인합니다. 선택형 프로필 출시 전에는 후보에서 두 감사 워크플로를 수동 실행합니다.
2. 저장소 관리자가 현재 규칙과 기존 브랜치 보호 설정을 내보냅니다. 중복 규칙을 확인한 뒤 Settings → Rules → Rulesets에서 [main 규칙](https://github.com/Shuhimer/Prism/blob/main/.github/main-ruleset.json)을 가져옵니다. 최신 main을 반영한 PR, 대화 해결과 지정 검사 통과가 필수입니다. 강제 푸시·브랜치 삭제·우회를 차단합니다. 개인 저장소에서도 사용하도록 기본 승인 인원은 0명입니다. 독립 검토가 필요한 팀은 1명 이상으로 설정합니다.
3. 기존 규칙을 복원할 수 있는지 확인한 뒤 보호를 켭니다. 저장소 설정에서 병합된 브랜치 자동 삭제를 켜고 다음 일반 PR에서 동작을 확인합니다. 열린 PR의 브랜치는 보존합니다.
4. 의존성 PR은 새 검사 기준으로 갱신합니다. Actions 변경은 개별 검증하고 Python 최소 버전과 런타임 잠금 파일을 맞춘 뒤 커넥터를 시험합니다. Python 런타임과 아이콘 메이저 변경은 호환성과 화면 시험을 별도로 수행합니다.

### 관리자용 읽기 전용 검사

다음 명령은 해당 단계에서 각각 실행합니다. 같은 main 커밋을 기준으로 각 100개 파일 이내의 PR 세 개를 준비하고 병합 전에 Actions 실행 ID를 기록합니다. PR 차이와 의도한 실패 원인은 직접 확인합니다. 도구는 워크플로 결과를 검증하며 저장소 설정을 변경하지 않습니다. 스냅샷은 체크아웃 밖의 비공개 경로에 보관합니다. 관리자 설정 읽기 권한이 필요하며 접근이 거부되면 검사를 중단합니다.

```bash
python tools/main_controls.py --repo Shuhimer/Prism --verify-pr-runs "$DOCS_RUN" "$DEPENDENCY_RUN" "$NEGATIVE_RUN"
python tools/main_controls.py --repo Shuhimer/Prism --snapshot "$PRIVATE_DIR/before.json"
python tools/main_controls.py --repo Shuhimer/Prism --verify-active
python tools/main_controls.py --repo Shuhimer/Prism --verify-restored "$PRIVATE_DIR/before.json"
```

적용 전 기존 규칙을 재가져오기용으로 내보내고 스냅샷을 기록합니다. 별도 시험 저장소에서 자체 스냅샷으로 복원을 연습합니다. 스냅샷은 비교 전용입니다. 규칙 적용과 자동 삭제 설정 후 `--verify-active`를 실행하고 일반 PR에서 브랜치가 삭제되는지 확인합니다. `--verify-restored`는 스냅샷을 만든 저장소에서 설정을 복원한 후에만 사용합니다.

## 2. 출시 후보

릴리스 담당자가 커밋과 레지스트리 다이제스트로 후보를 고정하고 먼저 마이그레이션합니다. API·워커·디스패처·유지보수 작업은 [같은 이미지](../install/07-images.ko.md)를 사용합니다. 이전 정상 다이제스트를 보관합니다. 두 복제본에서 재시도 중 요청 추적과 사용자 격리를 확인합니다. 격리 환경에서 변경된 스키마와 이전 이미지의 호환성을 시험합니다.

QA는 후보별로 새 증빙 폴더를 만들고 [인수 시험](acceptance-plan.ko.md)을 수행합니다. 전용 장비에서 동일 부하를 비교합니다. 실제 모델에는 승인된 합성 데이터만 전송합니다. 운영 담당자는 복구 목표를 먼저 기록하고 비어 있는 격리 대상으로 복원합니다. 검증 전까지 예약 복구는 중지합니다. 필수 증빙이 누락되거나 임곗값을 넘으면 출시를 보류합니다.

## 3. 병행 유지보수

- `backend/app/features/jobs`, `backend/app/bootstrap`과 `frontend/src/lib`, `frontend/src/features/modeling` 디렉터리 전체의 서식과 린트를 검사합니다. 디렉터리별로 확대하며 기계적인 서식 변경과 동작 변경을 분리합니다.
- 채팅 실행 루프와 실행 예산은 `agent_support/run.py`, `run_budget.py`에서 관리합니다. 공개 함수와 체크포인트 호환성을 검증합니다. 경과 시간 자체를 검증하는 시험은 유지합니다.
- 데이터셋 순환 검사, Parquet 파일 경계, HTTPS 주소 구성을 공유합니다. 엔진별 SQL·스트리밍·결측 처리와 인증은 각 구현에 유지하고 동작 동등성 시험 후 추가 통합합니다.
- [번역 현황](localization-inventory.ko.md)의 완전 일치 20개 그룹은 통합했습니다. 새 중복을 검토할 때 결과 필드와 도구 ID를 유지합니다.
