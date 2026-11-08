# 차트 빌더 반복 검토 — 2026-11-08

최대 50라운드, **새 개선 사항이 3라운드 연속 발견되지 않을 때만 종료**한다. 새 결함이 발견되면 연속 횟수를 0으로 돌린다. 라운드는 동일 테스트를 반복한 횟수가 아니라, 범위를 정한 점검 → 재현 → 수정 → 검증 단위다.

## 수정 라운드

| 라운드 | 발견 사항 | 조치 |
| --- | --- | --- |
| 1 | 제목·색상 변경도 전체 데이터 API를 호출 | 계산 입력과 표시 입력을 분리하고 계산 키로 결과 재사용 |
| 2 | 데이터·버전·매핑 변경 중 이전 결과로 저장 가능 | 결과를 데이터셋·버전·매핑에 결합, 대상 대시보드와 편집 권한 검사, 폐기된 차트 내보내기 방지 |
| 3 | 문자형 count, 선택적 그룹, 구간·목표 차트 기본값 부적합 | 유형별 기본값 분리, 명시적 하한·상한·목표 이름 사용, 호환 시간 구간·전체 점 모드 유지 |
| 4 | 필수 역할·자료형·시간대 오류를 서버 호출 후 안내 | 메타데이터 기반 사전 검사, 입력 아래 안내, 유효하지 않으면 호출·저장 차단 |
| 5 | Y 변경 시 추가 측정값 중복, 그룹 선택이 단일 시리즈로 남음 | 입력 전환 규칙 통합, 중복 제거·그룹 모드 연동·count 전환 보정 |
| 6 | 연속축에 무효한 분류 정렬 표시, 날짜를 분류로 해석하면 정렬 누락 | 서버와 같은 축 의미로 정렬 설정 표시 |
| 7 | 같은 유형 재선택 시 설정 초기화, 유형 변경 시 사용자 제목 교체 | 같은 유형은 유지, 사용자 제목 보존 |
| 8 | 시간축 버블 크기 0을 1로 변경 | 결측만 기본값 적용, 실제 0 보존 및 API 회귀 테스트 |
| 9 | 시간대 입력과 도움말의 접근성 이름 중복 | 시간대 입력에 명확한 접근성 이름 제공 |
| 10 | 번역 프록시가 `grouped` 내부 ID를 한국어로 번역해 검색·선택 실패 | 불변 ID와 동적으로 번역하는 표시 필드를 분리, 언어 전환 회귀 테스트 |
| 11 | 검색 포커스 테두리 중복, 독립 조회 표와 차트 데이터 혼동 가능 | 외곽 포커스만 표시, 표 제목을 ‘원본 데이터 미리보기’로 명확화 |

## 종료 판정

**14라운드에서 종료. 마지막 12·13·14라운드에서 새 개선 사항이 발견되지 않아 연속 3회 조건을 충족했다.** 점검 범위 안에서의 판정이며 모든 환경·데이터에 결함이 없다는 의미는 아니다.

| 라운드 | 점검·근거 | 새 개선 사항 | 연속 무개선 |
| --- | --- | --- | --- |
| 12 | 34종 메타데이터 계약·시간축·샘플링·지표 버전·언어별 불변 ID, 프런트엔드 전체 및 백엔드 관련 회귀 테스트 | 없음 | 1 |
| 13 | 실제 빌더 34종, 제목·색상 재계산 0회, 같은 유형 재선택, 잘못된 시간대의 호출·저장 차단, PNG/SVG 다운로드·대시보드 보내기, 편집 팝업 저장·차트 필터 연동 | 없음 | 2 |
| 14 | 라이트·다크 × 1600·780·390px 6개 캡처 육안 검토, 가로 넘침 검사, 다중 차트 보고 화면과 편집 팝업 검토 | 없음 | 3 |

- 프런트엔드 빌드 성공, 전체 **47개 테스트 파일 통과**.
- 차트·시간축 API **91건**, 점 샘플링·캐시·지표 버전 **32건** 통과.
- Chromium 빌더 34종 및 별도 대시보드 34종 렌더링 성공, JavaScript 페이지 오류 0건.
- 기존 workbench 흐름의 PNG·분석 JSON/CSV·결과 보내기·이력 복원·반응형 검사 통과.
- 브라우저에서 설정 영역을 이동한 직후 내보내기를 누르는 자동화는 스크롤·계산 완료 후 검사하도록 동기화했다. 별도 기존 workbench 내보내기 검사도 통과했다.

## 최신 캡처

합성 데이터만 사용했다. [소스 해시·촬영 목록](../images/chart-builder-review/capture.json)을 함께 보관한다.

![라이트 차트 빌더](../images/chart-builder-review/builder-light-1600.png)

[다크](../images/chart-builder-review/builder-dark-1600.png) · [태블릿](../images/chart-builder-review/builder-light-780.png) · [모바일](../images/chart-builder-review/builder-light-390.png) · [다크 모바일](../images/chart-builder-review/builder-dark-390.png)

![6개 차트가 배치된 보고 화면](../images/chart-builder-review/gallery-1.png)

[다크 보고 화면](../images/chart-builder-review/gallery-dark.png) · [시간축 편집 팝업](../images/chart-builder-review/time-editor.png)


## 재현

```bash
npm ci --prefix frontend
npm run build --prefix frontend
npm test --prefix frontend
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest \
  backend/tests/dashboard/test_chart_catalog.py \
  backend/tests/dashboard/test_temporal_charts.py \
  backend/tests/dashboard/test_point_sampling.py \
  backend/tests/dashboard/test_point_sample_cache.py \
  backend/tests/metrics/test_metric_catalog.py -q
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/builder_review_browser.py \
  --rows 1440 --output /tmp/prism-builder-review
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python tools/charts_acceptance.py \
  --output /tmp/prism-chart-gallery --port 18091
```

브라우저 도구는 격리된 임시 API·저장소와 합성 데이터만 사용한다. Chromium·Playwright가 필요하다. 1,440행·300컬럼은 넓은 스키마의 기능 검증이며 1억 행 부하 검증이 아니다. WebGL 경로는 단위 테스트로 검사하며 실제 GPU 처리량은 별도 측정 대상이다. 값에 의존하는 음수·범위·순환·집계 그룹 수 검사는 서버가 최종 판단한다.
