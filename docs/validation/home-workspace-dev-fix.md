# 개발 서버 홈 → 작업 공간 진입 수정 · 2026-11-09

사용자 실행에서 `ReferenceError: Cannot access lazy before initialization`이 확인됐습니다. `WorkspaceApp.tsx`가 React named import보다 앞에서 `lazy()`를 호출했습니다. Vite 개발 서버의 CommonJS interop은 named import를 해당 위치의 변수 초기화로 바꾸므로 TDZ가 발생했습니다. 이전 프로덕션 번들 점검으로는 이 개발 서버 경로를 검증하지 못했습니다.

모든 import 뒤에서 지연 화면을 선언하도록 수정했습니다. `npm run dev`와 실제 로컬 API를 연결해 홈의 **Open workspace** 링크를 직접 클릭했고, 빈 작업 공간과 전처리·관계 모델·설정 화면 진입을 확인했습니다. 페이지 오류 0건입니다. React lazy 호출의 import 선행 조건을 검사하는 회귀 테스트와 TypeScript·프로덕션 빌드도 통과했습니다.

재현: `tools/home_workspace_browser.py --url http://127.0.0.1:5173 --output /tmp/home-workspace-check`. API는 8000, Vite는 5173에서 실행합니다. [개발 서버 실행 결과](evidence/home-workspace-dev-fix/report.json)를 참고하세요.
