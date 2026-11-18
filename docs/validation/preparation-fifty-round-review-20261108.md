# 데이터 전처리 최대 50라운드 검토 — 2026-11-08

최대 50라운드, **새 개선 사항이 연속 3라운드 없을 때만 종료**한다. 새 결함을 찾으면 연속 횟수를 초기화한다. 단순 테스트 반복 횟수 대신 검토 범위·발견·개선·검증을 한 라운드로 기록했다.

## 개선 라운드

| 라운드 | 발견·개선 | 검증 |
| --- | --- | --- |
| 1 | GUI의 이름 충돌·마지막 컬럼 삭제, 소스 미선택·빈 Join 키·불일치 Concat 등을 설정 이후에만 발견 | 공통 순수 검증 모듈로 설정 팝업과 실행 버튼에 사전 안내. Python 코드는 초안 저장과 실행 환경 검사를 구분 |
| 2 | 실행 버튼이 현재 선택한 GUI 단계만 확인해 선행 Python 등의 오류를 놓침. 전체 출력 버튼도 선택 상태에 영향 | 출력별 선행 경로를 확인하고 유효한 경로를 독립 실행. 잘못된 경로는 제출 전에 해당 경로 실패로 표시 |
| 3 | 설정 중의 변경이 기존 출력·미리보기를 지우며 취소해도 복원되지 않음 | 확정한 그래프가 바뀔 때만 출력 정리. 취소 시 설정·선택·표본·조회 컬럼·오류/안내 복원 |
| 4 | 다른 노드를 선택해도 이전 노드의 표본이 남음 | 다른 노드/원본 선택 시 이전 표본·선택 컬럼·이전 안내를 정리 |
| 5 | infer/filter/unique에 숨겨진 output 값이 남으면 존재하지 않는 컬럼을 후속 선택에 표시 | 실제 작업 의미에 따른 컬럼 전파와 이름 trim. 단위 테스트로 후속 컬럼·덮어쓰기 검사 |
| 6 | 화면 밖의 노드 위치와 긴 입력이 서버 자료형/길이 제한을 넘을 수 있음 | 좌표 ±100,000 경계, 결과명·문자 치환·날짜 형식·수식에 API와 같은 입력 길이 적용 |
| 7 | 제출 중 경로 상태가 늦게 표시되고 중복 실행 방어가 상태 렌더링에만 의존 | 즉시 실행 잠금과 제출 직후 queued 상태. 실제 요청·단일 실패 경로 재시도 검사 |
| 8 | 연결점 클릭이 React Flow 내부 노드 선택으로 전파됨 | 연결 처리 후 카드에서 클릭 전파만 차단. 클릭/드래그 연결·선택 유지·일반 노드 편집·문서 재탐색 없음 검사 |
| 9 | right·semi·anti Join이 기본 m:1 관계 검증과 함께 실패 | 네이티브 검증을 지원하지 않는 방식은 결측을 제외한 키 중복 검사 후 결합. 6개 방식과 중복 거부/m:m 허용 회귀 테스트 |
| 10 | 좌우 컬럼 수가 다르면 Join 선택 목록이 아래로 어긋나고 복합 키 순서가 불명확 | 두 목록 위쪽 정렬과 번호별 키 쌍 표시. 팝업 폭·스크롤·적용/취소 확인 |
| 11 | Python 예제가 앞 노드에서 제거한 원본 컬럼을 참조할 수 있음. 실행 설명이 반복됨 | 사용 가능한 선행 컬럼만 예제에 사용. 긴 실행 계약은 ?에 두고 표본 범위는 화면에 유지 |
| 12 | 전처리 원본을 바꿔도 상단과 공용 AI의 선택 데이터셋이 이전 값 | 전처리 원본·전역 선택 동기화, 실행 중 원본 유지. 복원 후에도 상단 이름과 실제 원본 일치 확인 |
| 13 | 미리보기 성공이 출력 생성 완료처럼 표시되고, 중간 노드의 미리보기 실패에도 출력 재시도 버튼 노출 | 미리보기와 빌드 상태 분리. 실제 오류를 표시하고 이전 생성 상태를 덮어쓰지 않음 |

실제 연결 조작·Join 모드 조합·화면 캡처에서 라운드 8–10·12–13의 결함을 추가 발견해 종료 판정을 다시 시작했다. 자동화에서 직접 겹쳐 놓은 노드가 원본 클릭을 가린 경우에는 기존 자동 정렬을 사용한 뒤 테스트했다. 이는 노드 중첩을 금지하는 제품 변경이 아니다.

## 종료 판정

**16라운드에서 종료했다.** 14·15·16라운드에서 새 개선 사항이 없어 연속 3회 조건을 충족했다.

| 라운드 | 검토 범위·근거 | 새 개선 사항 | 연속 무개선 |
| --- | --- | --- | --- |
| 14 | GUI·버전·재사용·Python 출력 경계·Agent 초안, 실제 격리 컨테이너, 클러스터 입력 버전/권한, 프런트엔드 전체 테스트·빌드 | 없음 | 1 |
| 15 | 실제 다중 소스 DAG의 추가·취소·미리보기·6개 출력·부분 실패·재시도·복원·삭제·연결·현재 원본 표시 | 없음 | 2 |
| 16 | 라이트/다크 × 1600/780/390px, Join/Python/GUI 팝업·오류·키 순서·모바일 고정 하단 버튼·키보드 경로 | 없음 | 3 |

## 검증 결과

- 관련 백엔드 **77건 통과**, 건너뛴 항목 없음. 별도 이미지로 실행하는 자유 Python 컨테이너 검사 6건을 활성화해 포함했다.
- 실제 PostgreSQL 작업 메타데이터·S3 결과 저장을 사용하는 클러스터 전처리 **2건 통과**: 제출 버전 고정·추가 소스 권한 회수. 이 픽스처의 입력 SQL 저장소는 SQLite이며 PostgreSQL을 원천으로 사용한 검사는 아니다.
- 합계 **79건**, 프런트엔드 **50개 테스트 파일·242건**, 빌드 성공.
- 새 Join 조합 검사는 수정 전 6개 중 right·semi·anti **3건 실패**를 재현했다. 수정 후 6개 방식과 3개 중복 관계 검사가 모두 통과했다. 관계 검증을 단순 해제한 수정이 아니다.
- UI의 원본 **2,400행·4컬럼**, 추가 소스 **2행·2컬럼**, **7개 노드·6개 출력**. 생성 결과는 계산/Join 2,400행, 필터 1,470행, Concat/Python 2,940행이다.
- 의도적으로 하나의 제출을 거절했을 때 다른 5개 출력은 보존했다. 재시도 요청은 해당 실패 대상 **1개만** 제출하고 여섯 번째 출력을 생성했다.
- 실제 Python 노드의 표본 실행·전체 생성과 이후 GUI에서 새 `adjusted` 컬럼 선택을 확인했다. Python 미설정 화면, 빈 코드, 잘못된 제한 시간도 검사했다.
- 설정 취소 시 표본·생성 결과 유지, 다른 노드 선택 시 표본 제거, 중간 표본 실패와 빌드 상태 구분, 다운로드·복원·삭제 후 입력 재연결 확인.
- 최종 브라우저 pageerror 없음. 테스트용 API·제공자·Python 실행 컨테이너와 임시 PG/Rabbit/S3 스택은 정리했다. 운영 배포 없음.

캡처·소스 해시·실행 결과 · [사용자 가이드](../product/data-preparation.md)

## 화면별 결과

1. **추가·설정·취소 — 통과.** 기능 노드의 드래그/클릭·설정 검증·취소를 확인했다. 키보드로도 설정 버튼·검색·팝업을 사용할 수 있다.

[계산 컬럼 설정](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/preparation-review50-20261108/03-calculation-settings.png)

2. **다중 소스·Join·Concat — 통과.** 키 쌍과 서로 다른 길이의 목록을 읽을 수 있다. 왼쪽/오른쪽 입력을 다시 연결하고 실제 결과 행 수·계보를 조회했다.

[Join 입력과 키 순서](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/preparation-review50-20261108/05-join-pairs.png)

3. **Python·GUI 연속 처리 — 통과.** 격리 컨테이너에서 앞 노드 결과를 처리하고 표본으로 새 컬럼을 확인한다.



Python 결과 컬럼을 후속 GUI에서 사용

4. **미리보기·생성·부분 실패·재시도 — 통과.** 실패한 표본은 생성 결과가 아니다. 실제 생성 작업의 성공/실패는 경로별로 유지한다.

[성공한 출력과 실패 경로](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/preparation-review50-20261108/08-independent-results.png)

중간 노드의 표본 오류

5. **복원·삭제·현재 원본·반응형 — 통과.** 내려받은 정의와 결과의 전처리 이력에서 그래프를 다시 구성하고 선택 원본을 확인했다. 삭제 시 하위 노드는 제거 노드의 입력으로 다시 연결된다.

[전체 워크플로우](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/preparation-review50-20261108/09-workflow-light-1600.png)

[다크 화면](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/preparation-review50-20261108/09-workflow-dark-1600.png) · 모바일 Join 설정

## 재현과 범위

```bash
npm run build --prefix frontend
npm test --prefix frontend
# Docker 격리 실행 이미지가 준비된 경우
PRISM_RUN_PYTHON_CONTAINER_TESTS=1 POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/data/test_preparation.py \
  backend/tests/data/test_renewable_preparation.py backend/tests/data/test_python_output_boundary.py \
  backend/tests/ai/test_preparation_agent.py -q
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python \
  tools/preparation_review_browser.py --rows 20 --python --extended --output /tmp/prism-preparation-review
```

기본 테스트 이미지는 `prism-python-preparation:dev`다. 빌드 방법은 [이미지 가이드](../install/07-images.md)를 참고한다. `--python`을 생략하면 GUI 경로만 검사한다. `--extended`는 같은 임시 API에서 연결점 회귀 검사도 실행한다. `--rows`는 공통 실행기의 옵션이며 전처리 도구는 별도 합성 픽스처를 만든다.

클러스터 검사는 별도 Docker 테스트 스택이 필요하다. 기존 스택을 사용하는 중이면 임의로 종료하지 않는다.

```bash
.venv/bin/python tools/cluster_infra.py up
PRISM_RUN_CLUSTER_TESTS=1 POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
  .venv/bin/python -m pytest backend/tests/cluster/test_preparation_cluster.py -q
.venv/bin/python tools/cluster_infra.py down
```

이번 범위는 UI/API·로컬 Docker 격리·클러스터 저장/권한 계약 검증이다. 운영 K8s Python Job 실행·실물 터치 기기·1억 행 Join 메모리/처리량·외부 AI의 추천 품질·전체 접근성 인증은 포함하지 않는다. 컬럼/키/타임아웃 사전 검사는 수식 실행과 모든 데이터 값의 유효성을 보장하지 않는다. 원본 앞 1,000행의 표본과 전체 생성은 결과가 다를 수 있다. 다대다 Join과 비결정적 Python 코드의 자원·재현성 한계는 사용자 가이드에 유지한다.

공통 사전 검증은 `features/preparation/validation.ts`, 지원되지 않는 Polars Join 방식의 관계 검증은 `features/datasets/preparation_join.py`로 분리했다. React 컴포넌트나 전역 앱을 가져오지 않고 검증 규칙을 재사용할 수 있다.
