# 개발 가이드

소스를 변경할 때는 Git으로 저장소를 내려받으세요. 설치용 ZIP에는 테스트 코드와 검증 기록이 빠져 있습니다. [문서 목차](../README.md)

| 작업 | 참고할 문서 |
| --- | --- |
| 기능 모듈 찾기 | [소스 구조와 모듈 경계](modules.md) · [서비스 아키텍처](../architecture/service.md) |
| 다른 프로젝트에서 공통 UI·로직 재사용하기 | [재사용 가능한 컴포넌트](reusable-components.md) |
| 데이터 처리와 API 변경하기 | [데이터 처리·분석 구현 참고](data-reference.md) |
| 모델·차트·AI 도구 확장하기 | [분석과 에이전트의 구현 계약](analysis-contracts.md) |
| 변경 사항 검증하기 | [모듈 테스트와 통합 검사](testing.md) · [브라우저 검사](browser-testing.md) |
| 분석 방법과 연결 기술의 근거 찾기 | [기술 자료](references/README.md) |

## 검증 산출물과 가이드 이미지

1. 문서의 절차를 현재 앱에서 직접 실행합니다. 한국어를 선택하고 예제 파일이나 합성 데이터를 사용합니다. 일반 절차는 PC 화면을, 모바일 전용 절차는 모바일 화면을 촬영합니다.
2. 화면에 설명하는 기능과 결과가 함께 보이는지 확인합니다. 캡처 바로 옆에 무엇을 선택하고 무엇이 달라지는지 적습니다. 첫 대시보드 실습에는 [공통 매출 예제](../product/examples/sales-demo.csv)를 사용합니다.
3. 임시 촬영본과 로그는 `.tools/` 또는 `/tmp/`에 둡니다. 사용할 그림만 `docs/images/ko-guide/`에 복사해 문서에서 상대 경로로 연결합니다.
4. 새 이미지를 `git add -f -- docs/images/ko-guide/<파일명>.webp`로 등록하고 `python scripts/update_source_archive.py`를 실행합니다. 이 규칙으로 설치 ZIP에서도 가이드 그림을 열 수 있습니다.

## 차트·분석의 수치·저장 계약

계산 좌표, 저장한 모델 버전과 예측 호환성은 [분석 구현 계약](analysis-contracts.md)에서 확인하세요.
