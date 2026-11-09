# 에이전트 분석 방법·컬럼 선택 점검

**11라운드에서 종료했다.** 9–11라운드에서 새 수정사항이 연속 3회 없었다. 7라운드의 전체 컬럼 실행 수정 이후 앱 코드는 고정했고, 8라운드의 기존 테스트 기대값 정비도 수정으로 집계했다.

최대 30라운드이며 연속 3라운드에 수정사항이 없을 때 종료한다. 라운드는 서로 다른 범위의 검토·재현·수정·검증 단위이며, 개별 테스트나 모델 수를 라운드로 세지 않는다. 수정이 나오면 연속 무수정 횟수를 초기화한다.

## 검증 범위

- 97개 분석 방법의 필수 역할, 피처 자료형·개수, 메타데이터 조회, 전체 스키마 추천과 실행 전 검증을 실제 에이전트 도구 경로로 점검한다.
- 모델별 입력은 [분석 방법 검토](analysis-model-input-result-review.md)의 재현 가능한 합성 입력을 재사용한다. 세 프로필은 완전 관측·결측/Boolean 역할·희소 목표값/숫자 및 문자 역할을 구분한다.
- 대표 11개 방법은 실제 비동기 분석 작업, 결과 조회, 대시보드 제안 연결까지 확인한다. 정규성·ANOVA·회귀·분류·KNN·McNemar·ARIMA·ruptures·선형계획·Kaplan–Meier·Cox를 포함한다.
- 300개 컬럼의 전체 기술통계는 일반 이름과 긴 한글 이름으로 선택·검증·제출하고, 실제 SQL 결과에 300개 컬럼의 통계가 모두 있는지 확인한다.

모델의 도구 호출 결정은 테스트의 scripted provider 또는 로컬 OpenAI 호환 SSE fixture로 재현한다. 서비스의 메타데이터·추천·검증·분석·권한·저장 경로는 실제 코드로 실행한다. 외부 GLM·DeepSeek 서버의 자연어 판단 품질이나 모든 프롬프트에서의 성공률을 검증했다는 의미는 아니다. 운영 외부 모델의 설정·자격 증명은 사용하지 않는다.

## 발견과 변경

| 라운드 | 검토·재현 | 변경·결과 | 연속 무수정 |
| --- | --- | --- | ---: |
| 1 | 기술통계 추천이 32개에서 잘리고 다음 페이지를 요청할 수 없음 | 추천 도구에 offset/limit·전체 개수·next_offset 추가. 97개 이름의 누락·중복 없는 회수 검증 | 0 |
| 2 | ANOVA 등 일부 방법은 상세 카탈로그에 필수 역할을 일관되게 명시하지 않음 | 공통 정책에서 97개 방법의 selection_contract를 생성. 피처 개수·자료형과 목표·집단·순서·사건 역할을 전달 | 0 |
| 3 | 목표·집단·시간축이 빠진 상태에서도 확정 추천 목록을 반환할 수 있음 | missing_roles/roles_complete 제공. 역할 미지정·없는 컬럼이면 확정 목록을 비우고 메타데이터·사용자 목적 확인 안내 | 0 |
| 4 | 모델이 validate_analysis를 생략하면 잘못된 목표/피처 중복·PCA 차원·KNN 설정으로 제출 가능 | validate/run이 같은 필터 기반 preflight를 사용. 잘못된 입력은 큐 제출 없이 analysis_input_invalid와 검증 근거 반환. 설정 검증의 HTTP 422도 동일 계약으로 정규화 | 0 |
| 5 | 첫 합성 프로필에서 97개 방법의 메타데이터→상세 계약→추천→검증 | 97건 통과, 새 수정 없음 | 1 |
| 6 | 대표 11개 방법의 실제 작업 실행→결과→대시보드 연결 | 11건 통과, 새 수정 없음 | 2 |
| 7 | 300개 컬럼 전체 요청은 페이지 조회 중 12회 도구 턴 한도에 도달 | 기술통계 전용 all_columns 모드 추가. 권한 내 서버 스키마 해석으로 이름 수집 생략. 두 이름 형식의 실제 300컬럼 결과와 다른 방법/명시 피처와의 혼용 거절 6건 통과 | 0 |
| 8 | 전체 AI 회귀에서 상세 조회 이전의 전체 카탈로그 응답을 기대하던 테스트 발견 | 기존부터 페이지화된 계약에 맞춰 분류·방법 수·메뉴 일치와 개인정보 비노출 검증을 유지. 브라우저 검증 도구에 전체 컬럼 실행 옵션 추가. 테스트 정비도 수정으로 보수적으로 집계 | 0 |
| 9 | 필터로 행 수가 부족해지는 입력, 필터 제거 시도, 권한 밖 전체 컬럼 접근, McNemar 양성 상태 누락·동일 대화 재시도 | 경계 테스트 4건 통과. 실제 McNemar 작업 성공. 앱 수정 없음 | 1 |
| 10 | 실제 HTTP/SSE·브라우저로 30,000행·300컬럼 전체 기술통계와 보고서 생성 | 질문·재열기·추천 답변·직접 답변·요약 맥락 유지. 전체 300컬럼 결과, x평균 15,000.5/y평균 30,002 확인. 6차트+분석+Markdown 8위젯 저장·재열기. 1440/780/390px·밝은/어두운 화면, API/브라우저 오류 0. 앱 수정 없음 | 2 |
| 11 | 별도 검토자의 97개 계약·자료형·선택 모드 대조, 필터·권한·버전 고정·복구 데이터와 문서/배포 범위 검토 | 97개 상세 계약 조회 성공, 제출부터 작업 실행까지 버전 고정 확인. 권한 404 보존 및 기술통계 전용 전체 선택 확인. 150개 문서의 내부 링크 누락 0. 새 실행·권한 결함이나 수정사항 없음 | 3 |

8라운드의 전체 회귀에서는 구형 카탈로그 동등성 기대 외에 두 숫자형 입력 거절 테스트가 이전 ValueError를 기대했다. 거절 자체는 유지되므로 새로운 InputFailure의 코드·valid=false·numeric 오류를 검증하도록 갱신했다. 실패를 무시하거나 입력 거절 검사를 제거하지 않았다.

## 최종 검증 대상

전체 `backend/tests/ai`는 **715건 통과**했다. 기존 Starlette/httpx 사용 중단 예정 경고 1건이 있었고 테스트 실패는 없었다. 브라우저 검증은 별도 프로세스의 실제 API·SSE 서버와 Chromium에서 성공했다.

97개 방법 × 3개 프로필의 291건은 **추천·사전 검증 도구 경로** 검사이며, 291건 전부를 모델 학습으로 세지 않는다. 실제 비동기 분석 실행·결과·대시보드 연결은 별도의 11건과 McNemar 복구 사례에서 수행했다. 전체 컬럼 기술통계와 브라우저 보고서 실행은 별도 실제 SQL 실행이다. 모델별 통계 계산 자체의 반복 검증은 앞선 분석 방법 보고서와 구분한다.

변경된 앱 파일 6개(`agent.py`, `analytics/agent_catalog.py`, `analytics/agent_inputs.py`, `agent_support/analysis_selection.py`, `agent_support/analysis_validation.py`, `agent_support/recovery.py`)의 경로·내용을 정렬해 이어 붙인 SHA-256은 `cb4ae21a9950c5d64387fa50b792f7ccced9066f91942f9e3328f1aa7cf60d12`이다. 경로는 모두 `backend/app/` 기준이다. 테스트·문서·원시 로그를 이 값에 포함하지 않는다.

## 재현 도구

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=2 \
  .venv/bin/python -m pytest backend/tests/ai -q
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=2 \
  .venv/bin/python tools/agent_questions_browser.py --rows 30000 --report-charts 6 \
  --all-analysis-columns --output /tmp/agent-analysis-selection-browser
```

프런트엔드 빌드, Python Playwright와 Chromium이 필요하다. 브라우저 도구는 임시 API·저장소·로컬 SSE 서버를 사용하며 기존 사용자 데이터나 외부 모델을 변경하지 않는다. 로그·캡처·trace ZIP 등 원시 결과는 `/tmp/`에만 보관한다.

입력 계약은 `backend/app/features/analytics/agent_inputs.py`, 추천 페이지와 전체 컬럼 해석은 `backend/app/features/agent_support/analysis_selection.py`, 공통 검증은 `backend/app/features/agent_support/analysis_validation.py`에 분리했다. 회귀 테스트는 `backend/tests/ai/test_analysis_selection_*.py`에 있다.
