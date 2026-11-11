# 다중 차트·대시보드·에이전트 통합 점검 · 2026-11-11

> 이 문서는 최초 다중 X 구현 시점의 검증 기록입니다. 현재 구현은 **공통 X 하나 + 여러 Y**로 변경했습니다. 최신 동작과 검증은 [다중 Y·기술통계 순서 개선](multi-y-descriptive-order.md)을 참고하세요.


## 발견과 수정

| 영역 | 발견 사항 | 최종 동작 |
| --- | --- | --- |
| 화면 인식 | 빌더의 로컬 다중 X가 화면 컨텍스트에 없었음 | 작업공간이 선택을 관리하고 `builder_batch`에 전체 차트·편집 인덱스·template/collection 모드를 전달 |
| 복수 제안 | chart 제안은 1개로 제한되고 빌더 적용 경로는 첫 차트만 사용했음 | 일반 차트 모음을 최대 100개까지 검증·표시. 여러 원천·지표·분석/텍스트 보고서는 대시보드 경로로 안내하고 일부만 적용하지 않음 |
| 개별 편집 | 공통 X 생성과 서로 다른 종류의 차트를 구분할 상태가 없었음 | 카드 연필과 편집 대상 선택. collection은 선택한 차트만 변경, template은 공유 설정을 변경하며 X 변경 시 첫 X만 교체 |
| 오래된 응답 | 첫 차트 비교만으로 다른 차트 변경을 알 수 없었음 | 전체 모음·활성 인덱스·모드가 동일한지 확인. task memory도 같은 기준으로 분리 |
| 성능·상태 | 모드 전환 시 카드 키 변경과 객체 공유 위험 | 유형/X/Y와 중복 순번을 키로 사용해 완료 데이터 재사용. 제안과 컨텍스트는 독립 복사. 제안 검증의 원천별 컬럼 조회도 재사용 |
| 필터 범위 | GUI 단일 컬럼 필터를 분석용 CrossFilter가 완전히 표현하지 못함 | 같은 원천의 해당 차트 분석/사전 검증은 명시적인 필터 전처리 원천을 먼저 요구. 근사하거나 원본 전체로 조용히 실행하지 않음 |
| 화면 겹침 | AI 도킹으로 1열이 됐는데 미리보기가 sticky로 남아 설정과 겹침 | 다중 미리보기 및 AI 도킹 1열은 문서 흐름으로 스크롤. 1열 미리보기/설정 이동과 상단 여백도 적용 |

행당 개수와 3:2 비율은 빌더 미리보기 정책이다. 대시보드의 미배치·자유 위치/크기·비율과 별개이며 강제로 동기화하지 않는다. 저장된 분석은 고정 실행 결과로 표시하고 연동 필터로 자동 재학습하지 않는다.

## 실제 API 통합 흐름

`tools/batch_agent_integration_browser.py`는 격리된 FastAPI와 합성 데이터, 제어 가능한 OpenAI 호환 SSE 모델 서버를 사용한다. 모델 출력만 고정하며 메타데이터·차트 계산·분석 작업·대시보드 저장·조회는 실제 서비스 경로를 실행한다.

1. 막대·산점도·선 차트 3개 생성 → 모두 빌더에 표시.
2. 현재 편집 차트 1번과 전체 3개 설정이 모델 요청에 전달됨을 확인 → 선택한 산점도만 변경.
3. 모델 응답 지연 중 편집 대상을 바꿈 → 오래된 자동 적용이 차단되고 다른 차트 보존.
4. 카드 하나 + 전체 3개 전송 → 실제 API에서 4개 위젯·차트 유형·수정한 제목·미배치 상태 확인.
5. 캔버스 배치 → 마우스 항목 선택의 펼침 상태 변화 및 연동 필터 요청 확인 → 개별 차트 편집 저장 후 새로고침에도 유지.
6. 추천 상위 2개 피처로 실제 정규성 분석 → 작업의 선택 피처와 저장된 분석 위젯 runId 확인 → 대시보드 필터가 바뀌어도 새 분석 요청이 없고 스냅샷 유지.

추가로 기존 `tools/batch_builder_browser.py`에서 X 20개, 숫자·시간 축, 지연 조회, 스크롤 복귀 재사용, 행당 1~4개 비율, 모바일, 99→100개 위젯 경계를 확인한다. 새 연결 기능은 대시보드의 기존 관계 필터·권한 정책을 재사용한다.

## 코드 검증

- 프런트엔드 차트·AI·대시보드 테스트 및 프로덕션 빌드 통과.
- 백엔드 에이전트와 분석 선택 도구의 입력·모드·개수·필터 범위·제출 차단 테스트 통과.
- 관계 필터 25개, 포인트 캐시 7개 테스트 통과. 네트워크 제한 상태의 테스트 지연은 네트워크 허용 환경에서 재실행해 해소했다.
- 12개 언어 카탈로그와 자리표시자 검사 통과. 새 한국어 UI 문구를 보강하고 미번역 언어는 영어로 표시한다.

원시 결과 JSON·로그·실패 캡처는 `/tmp`에만 보관한다. 사용자 가이드에 필요한 성공 화면만 선별한다. 내부 GLM/DeepSeek 실서버 자체의 응답 품질이나 실제 k8s 장애 상황을 검증한 결과는 아니며, 모델마다 언제나 같은 도구를 선택한다는 보장은 아니다. 외부 모델 없이도 앱 도구 계약·화면 반영·실제 저장을 재현할 수 있도록 하네스를 남긴다.

## 재실행

```sh
npm run build --prefix frontend
npm run test:charts --prefix frontend
npm run test:ai --prefix frontend
npm run test:dashboard --prefix frontend
node scripts/check-locales.mjs
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=2 PYTHONPATH=backend .venv/bin/python -m pytest -q backend/tests/ai/test_agent.py backend/tests/ai/test_analysis_selection_tools.py backend/tests/relationships/test_relationships.py backend/tests/dashboard/test_point_sample_cache.py
.venv/bin/python tools/batch_agent_integration_browser.py --output /tmp/batch-agent-review --rows 120
.venv/bin/python tools/batch_builder_browser.py --output /tmp/batch-manual-review --rows 3000
```

사용자 가이드의 다중 X 화면은 3,000행 재캡처로 갱신하고, 에이전트의 서로 다른 종류 차트·개별 편집 화면은 합성 데이터 120행의 성공 캡처만 추가했다. AI 도킹 화면의 설정/미리보기 겹침은 최초 실패 캡처를 실제로 확인한 뒤 수정했으며, 최종 배치 좌표 검증과 성공 화면으로 확인했다. 대시보드의 마우스 항목 선택은 전체 위젯 맞춤 후 실제 포인터로 펼침→닫힘→펼침을 검사했다.
