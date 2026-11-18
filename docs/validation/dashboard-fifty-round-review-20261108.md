# 대시보드 최대 50라운드 검토 — 2026-11-08

최대 50라운드, **새 개선 사항이 3라운드 연속 발견되지 않아야 종료**한다. 새 결함을 찾으면 연속 횟수를 0으로 돌린다. 단순 테스트 재실행 횟수가 아니라 검토 범위·발견·개선·검증을 한 라운드로 기록한다.

## 수정 라운드

| 라운드 | 발견 | 개선·검증 |
| --- | --- | --- |
| 1 | 드래그·키보드·드롭으로 저장 가능한 위치·크기를 초과 | 공통 `boundedRect`로 좌표 ±1,000,000, 크기 180/100–20,000, z ±10,000 범위 적용 |
| 2 | pointercancel이 이동을 확정, 처음 이동 막대를 누를 때 설정 줄이 나타나 캔버스가 밀림 | 취소·캡처 상실·Esc는 초안·가이드·뷰 복원. 포인터 조작 종료 후 선택을 확정 |
| 3 | 포커스된 위젯 자체에서 방향키 이동 불가 | 위젯 이름·포커스·방향키 10px/Shift 1px 이동 지원, 자식 입력·차트 키 조작은 유지 |
| 4 | 제목·색상 편집 시 재계산과 연동 선택 해제, 매핑 전환 직후 이전 데이터 노출 | 계산 키·결과 키 분리. 표시 수정은 결과·선택 유지, 변경된 매핑은 이전 차트를 숨기고 새 결과 대기 |
| 5 | 빈 이미지 객체 추가 후 자동 저장이 422로 중단 | 빈 이미지는 미배치 초안으로만 저장. 설정 전 배치·드래그 차단, 유효한 이미지 설정 후 배치 |
| 6 | 101번째 객체 추가·복제가 가능해 전체 자동 저장 중단 | 작성·복제·차트 보내기·분석 보내기에 기존 100개 한도 적용·안내, 기존 객체 편집은 유지 |
| 7 | 이름을 지우고 생각하는 동안 빈 이름을 자동 저장 | 이름을 로컬 편집 후 Enter/blur로 확정. 빈 이름은 사전 안내, Esc는 저장된 이름 복원 |
| 8 | 레이어 작업이 z를 무한 증감시켜 저장 범위 초과 | 순서를 보존하며 레이어 번호 재정렬. 기존 최대 z=10,000에서도 앞/뒤 이동 가능, 버튼 이름 명확화 |
| 9 | 로딩·오류 화면도 PNG로 저장 가능, 리사이즈와 중복 내보내기의 경합 | 로딩·이미지 대기, 오류·변경 시 중단, 단일 내보내기 잠금, PNG 전용 좌표 고정·정리. 지연한 실제 조회 완료 전 다운로드 0회 검사 |
| 10 | 보고/읽기 전환·좁은 화면 전환 때 모든 차트를 다시 조회 | 보드·권한 범위 내 배치 위젯별 최근 결과 재사용. 버전·계산 설정·필터가 바뀌면 다시 조회, 삭제/미배치 위젯은 캐시 정리 |
| 11 | Ctrl+휠에서 passive 경고, 기본 브라우저 확대 차단 실패 | 비수동 native wheel 처리로 캔버스만 확대. 실제 휠 이벤트의 defaultPrevented와 경고 0건 검사 |
| 12 | 정적 위젯의 비객체 설정·비문자 제목 저장 가능 | 공통 정책에서 422로 거절. 생략된 정적 설정에는 안전한 기본 제목 부여. 수정 전 실패한 API 테스트 5건 추가 |
| 13 | PNG에 빈 필터 안내·표 조작·스크롤바·숨긴 제목의 빈 도구 배경 잔존 | 내보내기에만 표시 정리. 표 데이터·제목·실제 적용 조건은 유지. 조작 영역의 계산 스타일과 실제 PNG 검사 |
| 14 | 4MiB 저장 한도가 문자 수로 계산됨 | UTF-8 바이트 수로 검사. 한글 140만 자가 4MiB를 넘는 경우 저장 전 413 검사 |

처음 도구 모음 브라우저 테스트가 현재의 상시 필터 안내줄을 없는 것으로 가정해 실패했다. 해당 기대를 현행 UI에 맞췄다. 캡처 중 로딩 화면도 발견해 완료 상태의 증거에서 제외했고, 라운드 10에서 전환 재조회를 개선한 후 다시 촬영했다.

## 종료 판정

**17라운드에서 종료했다.** 15·16·17라운드에서 새 개선 사항이 발견되지 않아 연속 3회 조건을 충족했다.

| 라운드 | 검토·근거 | 새 개선 사항 | 연속 무개선 |
| --- | --- | --- | --- |
| 15 | 저장 정책·레이아웃·샘플·시간축·데이터 관계·공유 권한·예약 캡처 회귀 테스트, 프런트엔드 전체 테스트·빌드 | 없음 | 1 |
| 16 | 실제 API의 이름·취소·키보드·이미지 초안·팝업 편집·선택 유지·지연 PNG·100개 제한, 두 탭 충돌·복구·삭제, 실제 클러스터 외부 공유 | 없음 | 2 |
| 17 | 라이트/다크 × 1600/780/390px, 표 연동·복구 화면·전체 PNG 육안 검토. 로딩 없는 차트 확인 후 촬영, 입력·표·가로폭과 출력 조작부 정리 확인 | 없음 | 3 |

## 테스트 결과

- 대시보드 백엔드 **173건 통과**, 조건부 예약 보고서 Chromium 캡처 3건도 활성화하여 포함. 건너뛴 항목 없음.
- 데이터 관계 백엔드 **17건 통과**: 다른 컬럼 이름, 중복 키, 양방향/다단계 전달, 빈 결과·범위 조건, Polars/DuckDB 경로 포함.
- 공유·외부 공유 **12건 통과**: 순수 역할 정책과 실제 PostgreSQL·RabbitMQ·S3·2개 API를 사용하는 권한·초대·회수·외부 Chromium·시간 구간 전달 시나리오 포함.
- 프런트엔드 전체 **48개 테스트 파일 통과**, 빌드 성공.
- 합성 데이터 **2,400행·8차트+표 1개**. 제목만 바꿀 때 계산 요청 **0회**, 보고/읽기/반응형 전환의 차트 추가 요청 **0회**.
- 실제 조회를 지연한 동안 PNG 다운로드 **0회**, 조회 완료 후 **1회**. 내보낸 파일을 이미지로 열어 확인했다.
- 두 탭의 충돌에서 서버본을 유지하고 미저장 초안을 별도 보드로 저장·재조회. 선택한 복구 보드만 삭제됨을 확인했다.
- 임시 테스트 컨테이너·프로세스는 정리했다. 운영 배포는 수행하지 않았다.

캡처 목록·소스 해시·브라우저 결과

## 화면별 흐름

1. **배치·편집 — 통과.** 취소 동작·키보드·이미지 초안을 검사하고 서버 저장 결과로 확인했다. 제목 표시·팝업·차트/표 필터와 셀 선택도 검사했다.
2. **보고·연동 — 통과.** 여러 차트와 표를 가로폭에 배치하고 전환 후 추가 계산이 없는 것을 확인했다. 저장한 배치 정의는 읽기 보기로 바꾸지 않는다.

[9개 객체의 보고 화면](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/dashboard-review50-20261108/report-light-1600.png)

[다크](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/dashboard-review50-20261108/report-dark-1600.png) · [태블릿](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/dashboard-review50-20261108/report-light-780.png) · 표 셀에서 차트로 연동

3. **저장·충돌·복구·삭제 — 통과.** 서버본을 덮어쓰지 않으며 초안의 이름·콘텐츠를 별도 보드로 보존한다.

[복구 초안](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/dashboard-review50-20261108/recovered-draft.png)

4. **PNG — 통과.** 미완료 차트가 포함된 이미지는 다운로드하지 않는다. 이미지 준비·크기 확인·출력 전용 좌표·스타일 정리를 검사했다.

실제로 내려받은 전체 PNG

5. **반응형·키보드 — 통과.** 좁은 화면은 읽기 보기를 기본 제공하고, 원하면 캔버스로 바꿀 수 있다. 가로 넘침과 도구·표 배치도 검사했다.

라이트 모바일 · [다크 모바일](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/dashboard-review50-20261108/report-dark-390.png)

## 재현

```bash
npm run build --prefix frontend
npm test --prefix frontend
PRISM_RUN_BROWSER_TESTS=1 POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/dashboard backend/tests/relationships -q
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python \
  tools/dashboard_review_browser.py --rows 20 --output /tmp/prism-dashboard-review
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python \
  tools/dashboard_persistence_browser.py --rows 20 --output /tmp/prism-dashboard-persistence
```

도구의 `--rows`는 공통 격리 서버 실행기의 옵션이다. 대시보드 검증 도구는 자체 2,400행·9객체 픽스처를 만든다. 도구 모음·콘텐츠 검증 도구도 같은 임시 서버에서 실행한다. 기존 데이터·운영 서버·외부 모델을 사용하지 않는다.

실제 클러스터 공유 검사는 Docker가 필요하다. 기존 테스트 스택을 사용하는 중이면 임의로 종료하지 않는다.

```bash
.venv/bin/python tools/cluster_infra.py up
PRISM_RUN_CLUSTER_TESTS=1 PRISM_BROWSER_TESTS=1 POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/cluster/test_sharing.py backend/tests/cluster/test_external_sharing.py -q
.venv/bin/python tools/cluster_infra.py down
```

## 범위와 재사용

배치 계산·레이어 정리는 `canvasLayout.ts`, 객체 정책은 `features/dashboards/widgetPolicy.ts`, PNG 준비 검사는 `features/dashboards/exportReadiness.ts`로 분리했다. 서버 검증은 `features/dashboards/policies.py`를 사용한다. 표시 스타일과 데이터 계산은 공통 차트 계약을 재사용한다.

이번 테스트는 대시보드 기능·저장 경합·출력·권한에 대한 검증이다. 운영 K8s 부하, 1억 행 처리량, 실제 GPU·터치 기기·스크린리더 전체 인증은 포함하지 않는다. 표 PNG는 현재 가상 조회 영역이며 전체 행 파일 내보내기를 대신하지 않는다. 캐시는 브라우저의 현재 보드·권한 범위에만 있고 변경된 데이터 버전·필터·계산 설정을 그대로 재사용하지 않는다.
