# 차트·대시보드 렌더링 최적화 · 2026-11-09

최대 30라운드 중 **21라운드를 수행하고 종료**했습니다. 1~18라운드에서 개선을 적용했으며, 19~21라운드의 서로 다른 재검토에서 추가 개선 사항이 나오지 않아 기존의 연속 3라운드 종료 조건을 적용했습니다. 30라운드를 모두 수행했다는 뜻은 아닙니다. 각 라운드는 한 범위를 검토·수정·검증하는 단위입니다. [원장](chart-rendering-review-rounds.json)에 범위와 근거를 기록했습니다.

## 실제 브라우저 비교

기준 소스는 `94daf77c3e1534500eb38083fd8c0c96e80cd8af`입니다. 기준 프런트엔드 빌드는 변경 전에 별도로 보존했습니다. 두 빌드를 같은 최종 백엔드의 독립 임시 데이터 디렉터리에서 실행했습니다. API 응답을 대체하지 않았습니다. 합성 데이터 20,000행, 대시보드 20개 차트, Chromium 1,440×1,050, CPU 4배 감속 환경입니다.

| 관측 항목 | 변경 전 | 변경 후 |
| --- | ---: | ---: |
| 처음 생성한 차트 인스턴스 | 20 | 9 |
| 테마 변경 시 전체 옵션 제출 | 60 | 9 |
| 같은 테마 알림 재발행 시 옵션 제출 | 20 | 0 |
| 동일 크기 알림 10회/차트의 리사이즈 호출 | 200 | 0 |
| WebGL hover 100회 burst의 drawArrays | 100 | 1 |
| 해당 burst의 shader attribute/uniform 위치 조회 | 300 / 100 | 0 / 0 |
| 전체 PNG 내보내기의 차트 수 | 20 | 20 |

hover burst 이후 두 번째 animation frame까지 관측한 시간은 약 230ms → 21ms였습니다. 소프트웨어 GPU인 **SwiftShader를 명시적으로 선택한 검증**이며 비교 실행에 다른 테스트 부하도 존재합니다. 하드웨어 GPU의 성능이나 모든 데이터에서 같은 배수의 가속을 보장하는 수치로 사용하지 않습니다. 이 변경의 결정적 검증은 불필요한 호출 수와 원래 20,000개 점의 유지입니다.

[변경 전 원본 결과](evidence/chart-rendering-review/before/browser-report.json) · [변경 후 원본 결과](evidence/chart-rendering-review/after/browser-report.json)

![실제 20개 차트 대시보드의 최초 표시](evidence/chart-rendering-review/after/01-dashboard-initial.png)

## 적용 내용

- 대시보드에서는 화면과 200px 이내에 들어오는 차트부터 최초 렌더링합니다. 한 번 활성화한 차트는 유지하므로 스크롤할 때마다 다시 초기화하지 않습니다. 데이터 조회 자체는 기존 방식으로 실행합니다.
- 테마·리사이즈·드래그·GPU hover 작업은 프레임 단위로 합칩니다. 동일 팔레트와 동일 크기는 재제출하지 않습니다. pointerup의 최종 좌표는 즉시 반영하고 Escape·취소·화면 변경은 대기 작업까지 취소합니다.
- GPU shader 위치·점 크기 한도·outline 색상을 재사용합니다. 범례 상태는 가능한 경우 데이터 전체를 복제하지 않고 읽으며 지원하지 않는 런타임에는 기존 fallback을 유지합니다.
- 선택 강조는 각 시리즈의 인덱스 배열로 제출합니다. 범주 membership은 Set으로 판단하고, 매 선택마다 brush cursor를 다시 설정하지 않습니다.
- 확장 차트의 그룹·좌표·레이블 인덱스를 한 번 구성합니다. 중복 좌표의 첫 행 선택, 빈 구간, 원본 선택 인덱스를 유지합니다. 숫자·시간 tick formatter도 재사용합니다.
- 캔버스의 경계·정렬·위젯 인덱스를 재사용합니다. 제목만 변경할 때는 본문 차트 옵션을 재생성하지 않습니다. 관련 데이터 버전은 연결된 데이터셋 범위로 한정하되 다단계 연결의 중간 데이터셋도 포함합니다.
- PNG·PDF 및 서버 보고 캡처는 화면 밖 차트도 깨운 뒤 실제 `finished` 상태를 기다립니다. 로딩·오류·깨진 이미지 검사도 유지합니다.

## 검증과 한계

- 프런트엔드 전체 79개 테스트 파일 통과, TypeScript 검사 및 production build 통과. 아키텍처·설치 ZIP 계약 테스트 5개도 통과했습니다.
- 실제 브라우저 변경 전후 각각 4개 검증: 테마/크기, pointer drag/취소, 전체 PNG, 원본 20,000개 점 WebGL hover.
- 실제 제목 편집·저장 후 차트 옵션 재제출 0회 확인. [편집 결과](evidence/chart-rendering-review/editing/browser-report.json).
- 실제 point selection과 KDE brush 연동 회귀 검사 통과. [선택 증거](evidence/chart-rendering-review/native-points/browser-report.json) · [브러시 증거](evidence/chart-rendering-review/kde-brush/browser-report.json).
- 실제 보고 캡처를 활성화한 백엔드 테스트 17개 통과. 영어·일본어·아랍어 PNG와 메일 전달 경로 포함.
- Vite 개발 서버에서 홈 → 작업 공간 열기 및 lazy 전처리·관계 모델·설정 진입 통과. 이전 `lazy` 초기화 순서 오류도 재확인했습니다. [개발 모드 결과](evidence/chart-rendering-review/dev/report.json).
- 전체 데이터셋 API·쿼리를 지연 실행하는 변경은 아닙니다. 이미 방문한 차트의 메모리는 스크롤만으로 해제하지 않습니다. 렌더링 결과를 줄이거나 WebGL 사용 불가 환경의 Canvas fallback을 제거하지 않습니다.

## 재현

```bash
cd frontend
npm test
npm run build
cd ..
.venv/bin/python tools/chart_rendering_review.py --dist frontend/dist --output /tmp/render-review --optimized
.venv/bin/python tools/chart_rendering_review.py --dist frontend/dist --output /tmp/render-edit-review --optimized --part editing
.venv/bin/python tools/chart_analysis_reassessment_review.py --dist frontend/dist --part native_points --output /tmp/render-points
.venv/bin/python tools/chart_analysis_reassessment_review.py --dist frontend/dist --part kde_brush --output /tmp/render-brush
PRISM_RUN_BROWSER_TESTS=1 POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/dashboard/test_report_delivery.py -q
```

`--optimized`는 호출 수·최초 렌더링 지연에 대한 회귀 검사를 켭니다. 이전 빌드 비교에는 이 플래그를 빼세요. 테스트·증거는 GitHub 소스에서 제공하며 설치용 ZIP에서는 기존 export 규칙으로 제외합니다. 운영 반영에는 프런트엔드와 서버 이미지 재빌드가 필요합니다.
