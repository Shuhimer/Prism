# 헤더 분포 선택·더보기 검증

기준 커밋 `7684db9` 이후 변경을 2026-11-07 임시 로컬 API와 실제 Chromium에서 확인했습니다. [사용 안내](../product/exploration-reporting.md#헤더-요약으로-분포-빠르게-보기)에 조작 방법을 함께 갱신했습니다.

## 개선과 화면 확인

헤더의 반복 표본 캡션을 숨기고 숫자 X축 값을 표시했습니다. 처리 범위는 툴팁·접근성 설명에 남깁니다. 클릭·드래그·키보드 선택은 서버 표 필터로 전달합니다. 문자형은 상위 10개만 표시하고 나머지는 작은 더보기 버튼으로 엽니다. ‘기타’ 막대는 추가하지 않습니다.

| 확인 | 실제 결과·화면 |
| --- | --- |
| 숫자 클릭 | 2,400행 중 첫 구간 200행. 마지막 구간 외 상한 미포함. [캡처](../images/header-brush-7684db9/02-click-range-filter.png) |
| 역방향 드래그 | [선택 중](../images/header-brush-7684db9/03-drag-selection.png), [적용 후 800행](../images/header-brush-7684db9/04-drag-range-result.png) |
| 키보드 | Home/화살표/Shift/Enter로 400행 선택, Escape로 선택 취소 |
| 문자 다중 선택 | 상위 막대 3개 드래그 후 96행. [캡처](../images/header-brush-7684db9/05-category-multiple-values.png) |
| 더보기 | 75개 범주 중 첫 50개, 다음 페이지 25개. [팝업](../images/header-brush-7684db9/06-category-distribution-popup.png) |
| 검색·페이지 간 선택 | 다른 페이지에서 고른 항목 50과 검색한 항목 74의 선택을 유지. [검색](../images/header-brush-7684db9/07-search-and-select-category.png), [64행 필터 결과](../images/header-brush-7684db9/08-popup-filter-result.png) |
| 테마·작은 화면 | [다크](../images/header-brush-7684db9/09-dark-interactive-headers.png), [모바일](../images/header-brush-7684db9/10-mobile-interactive-headers.png). 표 내부 가로 스크롤 유지 |

![범주 검색과 선택](../images/header-brush-7684db9/07-search-and-select-category.png)

같은 컬럼의 헤더 선택만 교체·해제하며 기존 수동 필터와 정렬은 유지합니다. 팝업은 최대 50개 값을 포함/제외할 수 있습니다. Escape로 닫으면 더보기 버튼으로 포커스가 돌아갑니다. 검색·닫기 시 오래된 요청을 취소합니다. 날짜·일시는 기존과 같이 값별 빈도로 표시하며 시간 구간 히스토그램은 아닙니다.

## 검증 결과와 재현

- 백엔드 관련 테스트 **58개 통과**: 표 계약·양 실행 엔진·공유 대시보드·분포 검색/페이지. 큰 정수·날짜/일시·참거짓·인용부호 포함 값·결측 membership 조건을 검사했습니다.
- 프런트엔드 전체 **41개 테스트 파일 통과**, 프로덕션 빌드 성공. 마지막 조정 후 표 모듈 테스트 6개 파일과 빌드도 재확인했습니다.
- 통합 브라우저 검증 **7개 스크립트 통과**. 마지막 조정 후 새 헤더 분포 스크립트를 별도로 재실행하여 통과했습니다. 이 스크립트의 페이지 JavaScript 오류는 0개입니다.
- [100만 행·300컬럼](header-summary-large.md)도 값 축이 있는 현재 UI로 다시 촬영했습니다. 화면 밖 컬럼 취소·지연 조회와 행/보조 요청 대기열 분리는 유지합니다.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/dashboard/test_table_view.py \
  backend/tests/data/test_distributions.py backend/tests/dashboard/test_dashboard_table.py -q
npm run test:tables --prefix frontend
npm run build --prefix frontend
PRISM_CHROMIUM_PATH=/usr/bin/chromium .venv/bin/python tools/header_brush_acceptance.py \
  --url http://127.0.0.1:18175 --output /tmp/header-brush
```

브라우저 명령은 **폐기 가능한 로컬 API**에 2,400행·4컬럼·75범주 시험 데이터를 업로드합니다. 운영 데이터에 실행하지 마세요. [촬영 명세와 이미지 해시](../images/header-brush-7684db9/manifest.json)를 함께 보관합니다.

분포 집계는 기존 처리 범위(10만 행 초과 시 기본 무작위 10,000행)를 유지합니다. 표본에 없는 범주는 팝업 검색에도 나타나지 않을 수 있습니다. 반면 선택한 필터는 원천 전체에 적용합니다. 로컬 단일 사용자와 합성 데이터 검증이며 운영 부하·클러스터 실환경 성능을 입증하는 결과는 아닙니다.

## 팝업 크기 후속 조정

더보기 팝업의 기본 폭을 600px에서 최대 480px로, 최대 높이를 560px로 줄였습니다. 목록은 최대 300px 높이에서만 스크롤하고 검색·페이지·적용 버튼은 고정합니다. 검색 결과가 적으면 팝업도 줄어듭니다. 실제 브라우저에서 크기 상한과 목록 스크롤을 검사했고, 390px 모바일에서 340×511px로 표시되며 적용 버튼이 화면 안에 있음을 확인했습니다. 기존 클릭·드래그·검색·페이지 선택 회귀와 프로덕션 빌드도 통과했습니다. 위 팝업 캡처는 이 조정으로 갱신했습니다.

![모바일의 작은 더보기 팝업](../images/header-brush-7684db9/11-mobile-category-popup.png)
