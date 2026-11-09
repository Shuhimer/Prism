# 서비스 성능 검토·개선 · 2026-11-09

최대 30라운드, 연속 3라운드에서 개선 사항이 없으면 종료하는 조건으로 **23라운드를 수행했습니다. 21~23라운드가 연속 clean이므로 조기 종료했습니다.** 30라운드 전체를 수행했다고 계산하지 않습니다. 18·19라운드의 clean은 20라운드 추가 발견으로 초기화했습니다.

한 라운드는 정해진 범위를 검토하고 발견 사항을 수정·검증하는 단위이며 수정 개수 제한은 없습니다. 독립적인 테스트만 병행했습니다. clean은 검토 범위에서 추가로 재현할 문제를 찾지 못했다는 뜻입니다. [기계 판독 원장](performance-review-rounds.json)에 각 범위·발견·변경·증거를 기록했습니다.

## 관측된 효과

비교 기준은 `9c59e2d`입니다. 브라우저 비교는 같은 최종 백엔드에 기준/최종 프런트엔드 빌드를 각각 연결해 UI 차이를 분리했습니다. 합성 1,000행 × 300컬럼, 차트 10개, Chromium 1,440 × 1,050, CPU 4배 감속을 사용했습니다.

| 측정 항목 | 이전 | 이후 |
| --- | ---: | ---: |
| 홈에서 로딩한 JS 본문 합계(decodedBodySize) | 3,004,038 B | 624,471 B |
| 1만 행 × 300컬럼의 자료형 판정 셀 읽기 | 3,000,000 | 0 |
| 원본 차트 2회 선택 후 누적 전체 옵션 제출 | 1 → 2회 | 1 → 1회 |
| 범주형 집계 내부 collect 호출(일반 페이지) | 3회 | 2회 |
| 1만 숫자 표시의 새 formatter 생성 | 셀마다 locale 구성 | 1개 재사용 |

홈 JS 본문은 약 79% 줄었습니다. 작업 공간에 들어가면 필요한 차트 런타임은 별도로 로딩합니다. 자료형 판정의 로컬 관측 시간은 약 219ms → 1ms였으며, 시간은 장비 부하에 따라 달라집니다. 전체 서비스 응답 속도가 같은 비율로 개선된다는 의미는 아닙니다.

50만 행의 문자형 집계는 범주 수 20개 및 10만 개 모두 이전과 결과가 일치했습니다. [반복 측정](evidence/performance-review/distributions.json)에 실행별 시간이 있습니다. 빈 검색·범위 밖 페이지에서는 총수 확인 fallback을 유지합니다. PostgreSQL 목록은 미리보기·통계 전체를 가져오던 경로를 필요한 필드 투영으로 변경했고, 1MB profile을 넣은 실제 DB 테스트에서 반환 row 크기가 1KB 미만인 것을 검사했습니다.

[브라우저 이전](evidence/performance-review/before/browser-report.json) · [브라우저 이후](evidence/performance-review/after/browser-report.json) · [표 계산 비교](evidence/performance-review/hotpaths.json)

## 라운드별 결과

| 차수 | 검토 범위 | 결과 |
| --- | --- | --- |
| 01 | 가상 테이블 자료형 | 개선 |
| 02 | 로컬 표 필터·정렬 | 개선 |
| 03 | 상태 조회와 버전 Context | 개선 |
| 04 | 의존 상태·관계 그래프 polling | 개선 |
| 05 | 클러스터 데이터 목록 | 개선 |
| 06 | 차트 선택과 강조 | 개선 |
| 07 | 화면 코드 초기 로딩 | 개선 |
| 08 | 컬럼 선택창 | 개선 |
| 09 | 데이터 탐색 | 개선 |
| 10 | AI 응답 표시 | 개선 |
| 11 | 범주형 분포 서버 집계 | 개선 |
| 12 | 숫자 셀 표시 | 개선 |
| 13 | 메타데이터 동시 요청 | 개선 |
| 14 | 전처리 소스 메타데이터 | 개선 |
| 15 | 캔버스 이동·크기 조절 | 개선 |
| 16 | 접속 이력 hot path | 개선 |
| 17 | 홈 진입 로딩 | 개선 |
| 18 | 등록 통계 재사용·분석 실행 범위·수치 표기·데이터 캐시 | 추가 문제 없음 |
| 19 | 연결자·공유·작업 캐시·계정·AI 장기 작업·예약 보고 | 추가 문제 없음 |
| 20 | 대형 차트 선택 옵션 읽기 | 개선 |
| 21 | 최종 데이터·분석·캐시 계약 재검토 | 추가 문제 없음 |
| 22 | 최종 운영·전송·빌드 계약 재검토 | 추가 문제 없음 |
| 23 | 최종 빌드 실제 UI·상호작용·보고 캡처 | 추가 문제 없음 |

## 변경의 범위

- 표 가상화뿐 아니라 자료형 판정·무조건 조회·숫자 포맷의 반복 작업을 줄였습니다. 정렬·필터·정밀 숫자 계약을 유지합니다.
- 같은 polling 응답의 참조를 유지하고 숨긴 탭에서 보조 조회를 멈춥니다. 복귀 시 갱신하며 서버 작업·예약 빌드를 멈추지는 않습니다. 단일 조회 중복 실행과 취소된 응답 반영을 막습니다.
- metadata 요청은 브라우저별 최대 4개 lane으로 제한하고 차트·AI lane과 분리합니다. 전처리 소스 ID를 중복 제거하고 schema만 조회합니다.
- 홈/작업 공간과 무거운 편집 화면을 지연 로딩합니다. AI Markdown과 캔버스 위젯 본문은 변경이 없으면 재사용합니다.
- 차트 옵션 제출과 선택 표시를 분리하고 강조를 batch 처리합니다. 선택 표시에 원래 시리즈·평행축 설정을 사용해 전체 옵션 복사를 줄였습니다.
- 클러스터 목록·문자형 집계·접속 기록 경로의 불필요한 DB 작업을 줄였습니다. 기존 계정 검사·버전 pin·공유 권한·60초 최종 접속 정밀도를 유지합니다.

## 검증

- 프런트엔드 전체 **75개 테스트 파일 통과**. 마지막 ChartView 변경 후 영향 범위 **23개 차트 테스트 파일을 추가 통과**했고 TypeScript 및 프로덕션 빌드도 통과했습니다.
- 백엔드 데이터·분석·계정·캐시 영향 범위 **139 passed**, 분포 **42 passed**, 실제 PG 목록·온라인 소스 **5 passed**, 실제 클러스터 계정/캐시/블롭 **23 passed**. 중복 실행한 부분 테스트를 합산하지 않습니다.
- 연결·예약 보고·AI 워크플로·스트림 등 **106 passed / 3 skipped**. 이 3개는 browser opt-in이었으며 뒤이어 Chromium 보고 캡처를 실행해 **3 passed**를 확인했습니다.
- 최종 브라우저: 서비스 경로 **3**, 분석 상태·응답성 **4**, native scatter/bubble 클릭·brush **1**, KDE brush **1** 계약 검사 통과. 각 보고서의 번들 지문이 최종 빌드와 일치하며 페이지 오류는 0건입니다.
- [테스트·빌드 실행 기록](evidence/performance-review/tests/)과 [분석 상태 검증](evidence/performance-review/responsiveness/browser-report.json)에 세부 결과가 있습니다.

![10개 차트를 채운 대시보드의 연동 선택 검증](evidence/performance-review/after/dashboard-linked.png)

![300컬럼 분포 목록 검색과 상세 보기](evidence/performance-review/after/distribution.png)

## 재현

```bash
npm --prefix frontend test
npm --prefix frontend run build
.venv/bin/python tools/performance_review_browser.py --dist frontend/dist --output /tmp/prism-performance-ui --optimized
node tools/performance_review_hotpaths.mjs 9c59e2d /tmp/prism-performance-hotpaths.json
POLARS_MAX_THREADS=2 .venv/bin/python tools/performance_review_distributions.py --output /tmp/prism-performance-distributions.json
```

기준 비교 도구는 해당 Git 이력이 로컬에 있어야 합니다. 실제 환경의 동시 사용자 수·원격 데이터 원천·1억 행 처리량·지연 시간 SLA를 이 로컬 검증으로 보장하지 않습니다. 서비스 기능·차트/분석 종류는 제거하지 않았습니다. 적용하려면 최신 이미지 또는 프런트엔드 빌드를 재배포해야 합니다.

후속 사용자 실행에서 Vite 개발 서버의 lazy import 순서 문제가 발견됐으며 [별도 수정·개발 서버 회귀 검증](home-workspace-dev-fix.md)을 추가했습니다. 위 프로덕션 빌드 점검과 개발 서버 검증은 구별합니다.
