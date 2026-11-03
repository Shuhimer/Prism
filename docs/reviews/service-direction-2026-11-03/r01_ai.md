# R1 · ai · 근거 있는 추천과 통제 가능한 실행

**확인됨.** 기준 HEAD는 `4fc7183`이다. `backend/app/agent.py::metadata`는 필터·물리 버전·결측·근사 여부를 포함하는 집계만 반환하며 열 선택은 최대 32개다. `category_counts`는 최대 20개 범주 값을 반환하므로 “원본 행 없음”과 “값 자체가 외부에 전달되지 않음”은 구분해야 한다. `TOOLS`는 임의 SQL/코드 실행을 허용하지 않고 Pydantic 스키마와 소스 접근을 검증한다. `SYSTEM`은 데이터명·화면·이력·도구 출력을 비신뢰 입력으로 선언하고 수치 날조와 근거 없는 인과 해석을 금지한다.

**확인됨.** 차트·필터 제안은 `validate_proposal`에서 실제 열·수정 대상·리비전을 검증하고, `frontend/src/features/ai/agentContext.ts::assertProposalCurrent`의 화면 지문 검사 및 `AgentPanel.tsx`의 명시적 적용 버튼을 거친다. 전처리 `preparation_agent.py::validate_proposal`은 DAG 구조·소스·원본 버전을 검증하며 Python과 GUI 식은 미검증이라고 표시한다. SQL은 동일 DB 근거를 확인한 조회 초안으로 제공한다. `DataPreparation.tsx::applyAgent`도 현재 DAG와 비교하고 적용 후 미리보기를 안내한다. 이 기반은 유지할 가치가 있다.

**확인됨.** 모든 행동이 제안인 것은 아니다. 일반 채팅의 `run_analysis`는 별도 적용 없이 실제 분석을 최대 3개 제출한다. 추천 전에 `dataset_metadata`를 호출하라는 요구도 프롬프트일 뿐 서버 선행조건은 아니다. 채팅 도구 추적은 “검증 완료” 수준이어서 답변 수치와 통계 항목을 직접 연결하지 못한다. 위젯 `AgentWidget.tsx`에는 근거 JSON·근사 표시·350ms 지연·오래된 응답 배제가 있다. `ai_models.py::resolve_model`은 태그·우선순위·개인/공용 범위와 검증된 이미지 지원으로 선택하며 비용을 최적화하는 라우터는 아니다.

**추론·개선 방향.** 우선 답변/제안에 버전·필터·사용 통계의 구조화된 근거를 붙이고 근거 없는 수치 제안을 거절하자. 분석 실행은 예상 범위와 취소 의미를 보여 주는 실행 확인을 분리하자. 현재 AI 경로에는 6회 대화 루프·12회 도구·응답당 2,200토큰·시간 제한이 있으나 공급자 사용량 집계와 사용자별 금액 예산은 확인되지 않았다. 위젯 재생성에도 예산·재사용 정책이 필요하다. 프롬프트 공격의 실행 경계는 타입 검증으로 줄지만 오도된 설명까지 막는지는 **미검증**이다.

**검증 범위.** `backend/tests/ai/test_agent.py`, `test_preparation_agent.py`, `test_ai_models.py`와 `frontend/tests/agentPrompts.test.mjs`의 존재 및 일부 테스트 본문을 확인했다. 이번 라운드에는 테스트·실모델 호출·비용 측정을 실행하지 않았다. 앱 코드는 변경하지 않았다.
