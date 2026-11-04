# UI 디자인 검토 — 2026-11-04

Product Design audit 기준을 적용하여 현재 앱의 새 캡처를 먼저 확인하고, 아래 네 작업의 문제를 수정했다. 전용 연결 Browser 도구가 제공되지 않아 저장소의 Chromium/Playwright 검증 도구를 사용했다. 운영 사용자 데이터 대신 합성 데이터를 사용했다.

## 화면별 결과

| 단계 | 상태 | 관찰과 조치 |
| --- | --- | --- |
| 1. 데이터 탐색 | 양호, 추가 개선 여지 | 가상 표의 양방향 스크롤·필터·정렬을 유지했다. 카드 구분선은 입력 테두리보다 약하게 구분했다. |
| 2. GUI 전처리 | 개선 | 그래프와 노드 설정 구조를 유지하면서 자동 정렬·노드 삭제의 어색한 영어 문구를 수정했다. |
| 3. 분석 설정 | 수정 완료 | 모델 보관 체크박스에 텍스트 입력 스타일이 적용돼 크게 늘어났다. 해당 CSS를 분리하고 접근 가능한 이름과 17px 크기를 검증한다. |
| 4. AI 모델 설정 | 수정 완료 | 빈 모델 목록에 화면 절반이 배정돼 폼이 좁았다. 목록 아래 전체 폭 폼을 배치하고 응답 설정을 묶었다. 넓은 화면의 관련 입력은 두 열, 좁은 화면은 한 열이다. |

잘 작동하던 기능은 보존했다. 컬럼 검색, 분석의 고급 파라미터 펼치기, 결과 내보내기, 모델 수동 입력·조회·등록이 이에 해당한다. 기능을 삭제해 화면을 단순하게 만들지 않았다.

### 1. 데이터 탐색

[수정 전](../images/design-audit/01-explore-before.png) · [수정 후](../images/design-audit/01-explore-after.png)

### 2. GUI 전처리

[수정 전](../images/design-audit/02-prepare-before.png) · [수정 후](../images/design-audit/02-prepare-after.png)

### 3. 분석 설정

[수정 전](../images/design-audit/03-analysis-before.png)

![분석 설정 수정 후](../images/design-audit/03-analysis-after.png)

### 4. AI 모델 설정

[수정 전](../images/design-audit/04-model-settings-before.png)

![AI 모델 설정 수정 후](../images/design-audit/04-model-settings-after.png)

## 배색 검토

AI Color Picker에서 라이트 강조색 후보를 제시했다. 사용자 최종 선택은 아직 없으므로 기존 강조색을 유지했다. 장식용 구분선에는 기존 `--divider`를 사용하고 입력 테두리와 초점 표시는 유지했다.

Color Picker 스킬의 대비 계산 스크립트로 확인한 불투명 색상 쌍은 다음과 같다. 일반 텍스트 목표는 4.5:1이다.

| 역할 | 전경 | 배경 | 대비 |
| --- | --- | --- | --- |
| 라이트 본문 | #242424 | #FFFFFF | 15.52:1 |
| 라이트 보조 글자 | #555555 | #EDEDED | 6.37:1 |
| 라이트 강조 | #075FB8 | #FFFFFF | 6.29:1 |
| 다크 본문 | #E5E5E5 | #1F1F1F | 13.08:1 |
| 다크 보조 글자 | #AEAEAE | #282828 | 6.65:1 |
| 다크 강조 | #86C8FF | #1F1F1F | 9.20:1 |

이 결과는 위 색상 쌍에만 해당한다. 이미지·투명 배경·모든 상태 또는 서비스 전체의 접근성 인증을 의미하지 않는다.

## 재현과 한계

```bash
npm --prefix frontend run build
npm --prefix frontend test
python tools/improvement_acceptance.py --ux-only
python tools/improvement_acceptance.py --models-only
python tools/improvement_acceptance.py --workbench-only
python tools/capture_user_guide.py
python tools/check_docs.py
```

UX 검사는 1440/780/390px, 라이트·다크, 6개 화면과 설정 탭을 포함한다. 모델 검사는 로컬 HTTP 제공자의 목록 조회·키 보존·추론 강도 저장을 확인한다. 작업 화면 검사는 분석 실행·이력 복원·파라미터 편집·내보내기를 확인한다. 위 네 화면이 이번 시각적 검토의 근거이며, 모든 화면의 디자인 검토를 완료했다는 뜻은 아니다. 긴 설명문의 영문 품질과 더 큰 모델 목록에서의 탐색성은 후속 검토 대상이다.
