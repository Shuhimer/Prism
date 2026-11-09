# UI 응답성 및 대표 항목 배치 검증 · 2026-11-09

설치 후 UI 지연 제보에 따라 분석 화면의 숨겨진 렌더링과 차트 제목 입력을 점검했습니다. 기준 버전은 `c8c857f`의 프런트엔드 빌드입니다. 실제 로컬 API·Chromium을 사용했으며 API 모킹은 없습니다.

## 변경과 측정

1,000행 × 300컬럼 합성 데이터, 1,440 × 1,050 viewport, Chromium CPU 4배 감속으로 제목 12회 수정 후 다음 프레임까지 측정했습니다. 시간은 Playwright 호출과 프레임 대기를 포함한 로컬 관측값이며 설치 환경 전체의 응답 시간을 보장하지 않습니다.

| 관측 항목 | 수정 전 | 수정 후 |
| --- | ---: | ---: |
| 제목 수정 12회에 따른 ECharts `setOption` 호출 | 12 | 0 |
| 분석 방문 전 분석 화면 DOM | 1 | 0 |
| 분석 방문 전 분석 관련 API 요청 | 4 | 1 |
| 차트 빌더 전체 DOM 요소 | 1,270 | 1,054 |
| 제목 입력 → 다음 프레임 중앙값 | 218.63 ms | 129.19 ms |

남은 API 요청 1건은 메뉴 구성에 필요한 분석 카탈로그입니다. 방문하지 않은 분석 화면의 추가 카탈로그·실행 이력·사전 검증 요청을 제거했습니다. 최초 방문 후에는 분석 상태와 진행 중인 작업을 유지하고 숨겨진 트리의 부모 변경에 따른 재조정을 건너뜁니다. 자체 작업의 상태 변경까지 정지시키지는 않습니다.

차트 옵션은 실제 표현에 쓰이는 필드가 바뀔 때만 다시 구성합니다. 색상 변경 시 옵션 제출 1회가 발생하는 것도 확인했습니다. 차트 갤러리 썸네일은 동일 유형의 렌더링을 재사용하고, 내보내기 범위 직렬화는 범위가 바뀔 때만 수행합니다.

## 선택 목록

차트는 막대·선·산점도·히스토그램·박스플롯을 앞에 배치했습니다. 분석은 범주 안에서 기술통계·정규성·t검정·ANOVA·선형 회귀·로지스틱 분류·K-means·PCA·Isolation Forest 등 대표 방법을 우선합니다. 범주 첫 진입의 기본 분석도 이 순서를 따릅니다. 저장된 ID와 전문 기능은 유지합니다. 이는 편집 기준의 순서이며 사용자 이용 통계에 따른 개인화는 아닙니다.

![대표 차트와 렌더링 확인](evidence/ui-responsiveness/after/builder.png)

![기술통계·분포 대표 분석 순서](evidence/ui-responsiveness/after/analysis.png)

## 검증과 재현

프런트엔드 전체 테스트 71개 파일 통과, TypeScript 검사와 프로덕션 빌드 통과. 브라우저 4개 계약 검사 통과, 페이지 JavaScript 오류 0건입니다. 분석 선택·검색 상태가 다른 화면 이동과 제목 수정 후에도 유지되는 것을 확인했습니다.

```bash
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python tools/ui_responsiveness_review.py --dist frontend/dist --output /tmp/prism-ui-responsiveness --expect-optimized
```

[수정 전 원시 측정](evidence/ui-responsiveness/before/browser-report.json)과 [수정 후 원시 측정 및 빌드 지문](evidence/ui-responsiveness/after/browser-report.json)에 각 입력 측정값과 번들 해시가 있습니다. 이 검증은 300컬럼의 대표 UI 경로를 대상으로 하며 운영 환경 네트워크·동시 사용자·모든 대시보드의 성능 시험을 대체하지 않습니다. 운영 반영에는 새 프런트엔드 빌드 또는 이미지 재빌드가 필요합니다.
