# 자료형별 표 필터·다중 정렬

기준 커밋 `a27dcbc` 이후 변경입니다. 실제 로컬 API에 120행·8컬럼 Parquet를 등록하여 문자열·숫자·date·datetime·boolean의 동작을 확인합니다. 정렬은 표의 현재 페이지만 처리하지 않고 조회 엔진에서 전체 조건을 적용합니다.

## 동작

- 문자 셀 우클릭: 값 일치·제외, 텍스트 포함·미포함.
- 숫자·날짜 셀 우클릭: 값 일치·제외, 해당 값보다 큰 값·작은 값.
- 모든 셀과 헤더: 해당 컬럼 오름차순·내림차순, 컬럼 정렬 해제, 필터 창, 컬럼 조건 해제.
- 헤더 돋보기: 원천 자료형에 따른 연산자와 숫자·날짜·일시·참/거짓 입력. 결측 셀은 결측 포함·제외.
- 다중 정렬: 최대 5개의 서로 다른 컬럼. 새 컬럼은 뒤 순위에 추가. 헤더에 번호와 방향 표시. 편집창에서 방향·우선순위 변경·개별 제거·모든 정렬 해제.

백엔드는 기존 단일 정렬 객체와 정렬 배열을 모두 수용하며 여섯 개 이상·중복 컬럼을 거부합니다. 공유 대시보드는 모든 정렬 단계의 컬럼 공개 권한을 검증합니다. 양 엔진은 null-last와 전체 행 tie-break를 유지하여 다른 컬럼 viewport의 행 순서를 맞춥니다. 텍스트 미포함도 정규식이 아닌 대소문자 무시 리터럴 비교이며 null 포함은 별도 연산자로 처리합니다.

## 재사용 구조

정렬·자료형·필터 규칙은 외부 import 없는 `tableView.ts`, 메뉴 동작은 상태·번역·클립보드 콜백을 받는 `tableActions.ts`, 정렬 UI는 controlled `TableSortEditor`로 분리했습니다. `SelectField`를 입력 디렉터리로 옮겨 표와 공용 컴포넌트의 순환 의존을 해소했습니다. 가상 표는 숫자 표시 때문에 네트워크 API 모듈을 import하지 않습니다. 백엔드 표 계약은 Pydantic만 의존하는 기능 모듈로 이동했고 기존 import 경로는 유지합니다.

전체 코드가 독립 설치 라이브러리라는 의미는 아닙니다. [재사용 계약과 서비스 어댑터](../development/reusable-components.md)를 참고하세요.

## 화면

![숫자 셀 우클릭](../images/table-interactions/02-numeric-cell-actions.png)

![정렬 우선순위 편집](../images/table-interactions/04-five-sort-priorities.png)

![모바일 정렬 설정](../images/table-interactions/05-sort-mobile.png)

## 검증과 재현

```bash
npm run build --prefix frontend
npm test --prefix frontend
node scripts/check-locales.mjs
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/dashboard/test_table_view.py backend/tests/dashboard/test_dashboard_table.py
PRISM_CHROMIUM_PATH=/usr/bin/chromium .venv/bin/python tools/ux_release_acceptance.py
```

신규 `tools/table_interactions_acceptance.py`는 실제 요청·반환 행의 정렬 순서, 자료형별 메뉴와 입력, 최대 5개 제한, 우선순위 변경 후 방향 유지, 개별 삭제 후 추가 가능, 모바일 가로 넘침과 JavaScript 오류를 검사합니다. 임시 API·합성 데이터만 사용하며 외부 연결이나 운영 클러스터 부하를 검증하지 않습니다.

확대 검사에서 ‘대용량 비증분 분석은 항상 422’라는 과거 기대값이 현행 자동 샘플링과 충돌하는 것을 확인했습니다. 자동 샘플링 성공·표본 수·명시적 1,000행 옵션을 검증하도록 현행화했습니다. 초기 통합 백엔드 실행은 45개 성공과 이 구 기대값 실패 후 다음 검사 진행이 지연되어 중단했고, 수정한 기대값은 별도 실행에서 통과했습니다. 전체 백엔드 스위트 통과로 확대 해석하지 않습니다.

화면 목록과 해시는 [촬영 명세](../images/table-interactions/manifest.json)에 기록합니다.

현재 기능 관련 백엔드는 표·대시보드 18개와 조회 엔진 26개, 서로 다른 44개를 통과했습니다. 프런트엔드 전체 39개 및 최종 표 모듈 4개 파일 재검사, 빌드, 12개 언어 3,350개 메시지와 문서 링크 검사를 통과했습니다. 통합 브라우저 시나리오 6개를 통과했으며, 최종 모바일 배치 수정 후 신규 표 시나리오를 다시 실행해 선택 입력의 너비·대화상자 내부 위치까지 확인했습니다.

한 재실행에서는 기존 분포 목록의 ‘선택 컬럼으로 이동’ 포커스 검사가 실패했지만, 같은 검사를 포함한 다음 통합 실행은 통과했습니다. 이 간헐 실패를 전체 UI 무결점의 근거로 간주하지 않습니다. 별도 대형 표 포맷 회귀는 첫 케이스 통과 후 후속 진행이 길어 중단했으며 해당 전체 스위트 완료로 표시하지 않습니다.
