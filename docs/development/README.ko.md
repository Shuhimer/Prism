# 개발 가이드

[English](README.md) · 한국어

소스를 변경할 때는 Git으로 저장소를 내려받으세요. 개발용 Git checkout에는 테스트, 브라우저 QA 도구와 검증 기록이 포함됩니다. [문서 목차](../README.ko.md)

| 작업 | 참고할 문서 |
| --- | --- |
| 기능 모듈 찾기 | [소스 구조와 모듈 경계](modules.md) · [서비스 아키텍처](../architecture/service.md) |
| 다른 프로젝트에서 공통 UI·로직 재사용하기 | [재사용 가능한 컴포넌트](reusable-components.md) |
| 데이터 처리와 API 변경하기 | [데이터 처리·분석 구현 참고](data-reference.md) |
| 모델·차트·AI 도구 확장하기 | [분석과 에이전트의 구현 계약](analysis-contracts.md) |
| 변경 사항 검증하기 | [모듈 테스트와 통합 검사](testing.md) · [브라우저 검사](browser-testing.md) |
| 분석 방법과 연결 기술의 근거 찾기 | [기술 자료](references/README.ko.md) |
| 다음 개선 계획 보기 | [개선 로드맵](roadmap.ko.md) · [구현 계획](implementation-plan.ko.md) · [인수 시험](acceptance-plan.ko.md) · [검증 현황](release-readiness.ko.md) |

## 검증 산출물과 가이드 이미지

1. 문서의 절차를 현재 앱에서 직접 실행합니다. 한국어를 선택하고 예제 파일이나 합성 데이터를 사용합니다. 일반 절차는 PC 화면을, 모바일 전용 절차는 모바일 화면을 촬영합니다.
2. 화면에 설명하는 기능과 결과가 함께 보이는지 확인합니다. 캡처 바로 옆에 무엇을 선택하고 무엇이 달라지는지 적습니다. 첫 대시보드 실습에는 [공통 매출 예제](../product/examples/sales-demo.csv)를 사용합니다.
3. 임시 촬영본과 로그는 `.tools/` 또는 `/tmp/`에 둡니다. 사용할 그림만 `docs/images/ko-guide/`에 복사해 문서에서 상대 경로로 연결합니다.
4. 새 이미지를 `git add -f -- docs/images/ko-guide/<파일명>.webp`로 등록하고 `python scripts/update_source_archive.py`를 실행합니다. 이 규칙으로 설치 ZIP에서도 가이드 그림을 열 수 있습니다.

## 차트·분석의 수치·저장 계약

계산 좌표, 저장한 모델 버전과 예측 호환성은 [분석 구현 계약](analysis-contracts.md)에서 확인하세요.

## 개발 에이전트 실행

신뢰한 프로젝트로 이 저장소를 열고 저장소 루트에서 `codex`를 시작하면 프로젝트 설정을 읽습니다. 기본 코디네이터는 Sol이며, 독립 작업을 최대 4개 스레드와 하위 깊이 1로 제한합니다. 검색·요약·테스트는 Luna, 일반 구현은 Terra, 제품 기획과 복잡한 구현은 Sol, 특히 복잡한 문제는 Astra가 담당합니다. 추론 수준은 모두 `medium`입니다. [작업 분배와 인계 규칙](../../AGENTS.ko.md)

역할 하나만 실행할 때는 Python 3.11 이상과 해당 모델에 접근 가능한 Codex CLI를 사용하세요. 첫 명령은 호출 없이 설정을 출력하고 두 번째 명령은 표준 입력의 작업을 실행합니다.

```sh
python3 tools/dev_harness.py implementation --dry-run
printf '%s\n' '전처리 미리보기 API의 진입점과 테스트 위치를 찾아줘.' | python3 tools/dev_harness.py research
```

조사 역할은 기본 읽기 전용입니다. 테스트가 작업 디렉터리에 빌드 결과를 쓸 때는 `research --test-workspace`를 사용하세요. 모델 호출 없이 배정과 실행 계약을 검사하려면 저장소 루트에서 `python3 -m unittest backend.tests.infrastructure.test_dev_harness`를 실행하세요.
