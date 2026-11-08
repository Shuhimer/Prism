# 기능별 독립 재점검: 34 작업·운영 상태·사용자 수행 이력 — 5라운드 종료

기존 감사 결과를 계승하지 않고0부터 시작한다. 최대50라운드이며 매 라운드는 실제 API·권한·정상/경계·오류/취소/재시도/경쟁·UI·문서를 모두 검토한다. 3연속 전체 범위 무개선이면 종료하고 새 개선은 카운터를0으로 되돌린다.

로컬 임시 카탈로그·FastAPI·Chromium에서 실제 분석 작업과 이력 API를 사용한다. JobDetails의 일시 장애/느린 응답, 운영 지표의 장애/숫자는 UI 인터셉트 fixture로 분리한다. 실제 JWT·PostgreSQL·S3·RabbitMQ 다중 API 권한 검사는 공용 클러스터 순서에 맞춰 추가한다. 운영 상태 API는 로컬 최소 설치에서404(클러스터 전용)가 계약이다.

| 라운드 | 전체 검토·근거 | 개선/결과 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 작업 상세·관찰·작업 결과/입력 경로·운영 지표·수행 이력, 정상/오류·취소 제한·재시도/권한·UI/문서 | 실제 UI에서503 후 작업 상세의 영구 중단·재시도 부재 재현. Retry·단일 in-flight poll·ID 전환/abort 시 오래된 상태 방지·데이터 열기 중복 잠금. 운영 지표 abort guard 보완. 관련20건 통과. 이력 필터가 키 입력 직후 debounce/조회 동안 잠기는 것도 실제 재현하여 연속 타이핑 허용, 새 조회/실패 시 이전 조건 행 제거. 실제 JWT 클러스터1건 통과. 전체 UI 최종 재수행 통과. TypeScript/사설 build 통과 | 0 |

| 2 | 전체 API/권한·상태·취소 제한·관찰/이력·UI/문서 재검토 중 최근 작업 목록 refresh 순서 검사 | 실제 UI에서 새 응답의 실패 상태가 늦은 과거 대기 상태로 덮임을 재현. Modeler의 목록 조회를 이전 요청 abort·최신 요청 guard·unmount cleanup으로 보호. 데이터 기능 담당자와 파일 인계 조정. 최종 전체 UI·관련20건 재통과 | 0 |

| 3 | 전체 API/권한·상태/이력·설정/UI·문서 재검토. 목록 refresh 역전과 작업 상세503·대기 조회1개 유지·끝난 결과 회복, 관찰 중 닫기/abort·이력 연속 타이핑/오류/재시도 | 새 제품 개선 없음. 실제 분석·context·취소 제한 API와 전체 UI 통과. R2 관련20건 및 실제 JWT1건의 동일 소스 권한 근거 재검토 | 1 |
| 4 | 전체 계약 재검토. 다크모드, 실제 상태/이력·작업 상세의 terminal failed 오류와 자동 조회 중단, 새로고침 역전/관찰 오류/닫기/권한·비밀 비노출·문서 | 새 제품 개선 없음. 전체 UI 및 관련20건 재통과 | 2 |
| 5 | 전체 계약/문서 최종 재검토, 실제 분석/context/취소 제한·이력 필터/오류/Retry·목록 순서·상세 실패·관찰 닫기,390px 상세/지표/이력 overflow | 새 제품 개선 없음. 전체 UI·각390px scrollWidth 경계 통과, R4 관련20건·JWT1건 동일 소스 권한/실패 근거와 최종 TypeScript/사설 build 재검토 | 3 |

![수정 전 일시 장애 복구 수단 없음](../images/audit36-operations/01-job-error-before.png)

## 재현

```bash
./frontend/node_modules/.bin/vite build frontend --outDir /tmp/audit36-ai-dist
PRISM_REVIEW_STATIC_DIR=/tmp/audit36-ai-dist .venv/bin/python tools/audit36_operations_browser.py --round 2 --rows 20 --output /tmp/audit36-operations/r2
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/accounts/test_activity.py backend/tests/infrastructure/test_agent_run_metrics.py backend/tests/infrastructure/test_resource_admission_contract.py backend/tests/ai/test_agent_progress.py -q
# 공용 클러스터를 다른 감사가 사용하지 않는 차례에만 실행
PRISM_RUN_CLUSTER_TESTS=1 .venv/bin/python -m pytest backend/tests/cluster/test_operations_audit36.py -q
```


실제 JWT 검증: `test_operations_audit36.py`1건 통과(17.45초). 업로드·분석을 서로 다른 API에서 관찰하고, 다른 워크스페이스의 job GET/context/list/cancel 접근 배제, 운영 지표 집계 분리, 비관리자 수행 이력403, 경로 템플릿의 원본ID 비노출, subject/offset 검증을 확인했다.

로컬 UI fixture는 Operations를 표시하기 위해 /me의 mode만 cluster로 표시한다. 지표 GET 정상/503 응답도 제어하며 실제 클러스터 권한 검증과 구분한다. 초기 fixture가 로컬 모드에서 숨겨진 Operations를 기대한 실패는 제품 결함으로 세지 않았다. ActivitySettings 최종 소스 수정 중 기존 사설 빌드가 먼저 만들어져 실패 시 이전 행23개가 남은 검증도 새 사설 빌드로 재수행한다. 성공한 전체 실행만 종료 근거로 수용한다.

![작업 상세 복구](../images/audit36-operations/03-job-recovered.png)
![운영 상태 UI fixture](../images/audit36-operations/04-operations-state.png)

R3 첫 목록 fixture는 동일 JS 태스크에서 두 click을 실행해 첫 GET이 브라우저에서 시작되기 전에 취소되는 경우도2개 도착으로 가정했다. 첫 GET이 실제 도착한 뒤 두 번째를 보내도록 fixture를 고쳐 늦은 응답 경계를 결정적으로 검증했다. 제품 수정으로 세지 않았다.


R3·R4·R5의 영역 전체 연속 무개선3회로 종료한다. 실제 JWT 권한1건 및 관련20건에 제외/skip은 없다. 실제 대규모 운영 부하·서드파티 관측 플랫폼 연동은 이 UI/권한 감사의 성능 보증 범위에 포함하지 않는다.

![작업 목록의 최신 상태 유지](../images/audit36-operations/05-jobs-refresh-fixed.png)
![모바일 작업 상세](../images/audit36-operations/06-job-mobile.png)
![모바일 운영 상태 UI fixture](../images/audit36-operations/07-status-mobile.png)
![모바일 실제 수행 이력](../images/audit36-operations/08-history-mobile.png)

최종 전체 회귀의 테스트 구조 검사에서 operations 테스트가 다른 실행 테스트 모듈의 polling helper를 import한 경계를 수정했다. 기존 helper를 `backend/tests/support/cluster_jobs.py`로 이동하고 기존 improvement 테스트와 operations 테스트가 함께 사용한다. 제품 동작이나 위 라운드 판정은 변경하지 않는다. 두 모듈 collection·문법·diff 검사를 수행하며 실제 클러스터 재실행은 상위 최종 통합 실행에서 확인한다.
