# SQL 상대 날짜와 증분 보관 한도 검증

2026-11-07. DB 종류별 전수 검사 대신 H2 JDBC 공통 경로를 사용했습니다.

## 구현

- `relative_dates.py`는 `today`/`now`에 정수 `w/d/h/m/s` 간격을 적용합니다. Python/SQL eval을 사용하지 않습니다. 식은 저장하고 매 실행 시 선택한 시간대로 다시 계산합니다.
- 시간식 오류·과도한 간격은 API 모델 검증과 UI 입력 단계에서 거부합니다. 기존 today/now·일 오프셋 레시피도 유지합니다.
- 증분 등록에서 고유 키·정수 워터마크와 최대 행 수/기간/시간 컬럼을 지정합니다. 새 UI 등록은 최소 하나의 보관 제한을 요구하며 기본 100만 행입니다.
- 현재 스냅샷에 기간 필터 → 워터마크·키 정렬 → 행 제한을 적용합니다. 기간만 만료되어도 새 버전을 게시하고 0행도 허용합니다. 일반 파일 업로드의 0행 거부는 유지합니다.
- 보관 전·후 실제 키 차이로 추가/제외 행 수를 계산합니다. 전체 재검증이 정리된 옛 행을 다시 누적하지 않고 커서를 후퇴시키지 않는지 검사합니다.
- 긴 설정을 스크롤할 때 오른쪽 SQL 미리보기가 사라지지 않도록 데스크톱 등록 패널의 미리보기를 고정했습니다.

## 실제 검사

- 백엔드 전체: **1,870개 통과, 13개 선택 검사 skip**. 마지막 행 수 집계 최적화는 관련 **106개 통과·원격 PostgreSQL 원천 1개 skip** 및 실제 JDBC 흐름 재검증으로 확인했습니다.
- 프런트엔드: **43개 통과**. TypeScript·프로덕션 빌드, 12개 언어 카탈로그 검사 통과.
- 실제 PostgreSQL/S3 관리형 게시: **4개 통과**. 원격 DB 종류별 추가 실행은 하지 않았습니다.
- 실제 H2 JDBC 브라우저: 상대식 DATE 바인딩·레시피 저장, 증분 추출·보관 한도·커서·이력, 라이트/다크·모바일 검사 통과.


`tools/sql_registration_browser.py`는 실제 H2 JDBC 원천에서 상대식 DATE 바인딩과 레시피 저장, 정수 키/워터마크, 최대 10행·7일 기간 등록을 확인합니다. 원천에 5행 추가 후 갱신해 116~125번의 10행만 남고, 커서 125·제외 5행인지 검사합니다. API/JDBC 결과를 모의하지 않습니다.

백엔드 회귀는 여러 시간대·DST, 표현식 한도·오타, 매 갱신 시 식 재계산, 기간만 만료되는 경우, 빈 스냅샷 게시·재유입, 잘못된 날짜의 실패 시 기존 버전/커서 보존, 두 한도의 조합과 원본 timestamp 오프셋을 검사합니다. PostgreSQL/S3 통합 검사는 기간 만료로 0행 버전을 게시하는 실제 클러스터 저장 경로를 확인합니다.

```bash
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 \
 .venv/bin/python -m pytest backend/tests/data/test_relative_dates.py \
 backend/tests/data/test_incremental_retention.py backend/tests/data/test_incremental_sources.py -q
npm --prefix frontend test
npm --prefix frontend run build
PYTHONPATH=backend POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
 .venv/bin/python tools/sql_registration_browser.py --jar .tools/h2-2.3.232.jar
# 실제 cluster 인프라 준비 후:
PRISM_RUN_CLUSTER_TESTS=1 PYTHONPATH=backend POLARS_MAX_THREADS=2 \
 .venv/bin/python -m pytest backend/tests/cluster/test_incremental_retention_cluster.py \
 backend/tests/cluster/test_managed_sources_cluster.py -q
```

현재 데이터 보관 범위와 이전 버전의 자산 보관 정책은 별개입니다. 원본 전체 추출 예산·클라우드/DB별 운영 인수 범위도 바꾸지 않습니다. 자세한 조건은 [사용자 가이드](../product/data-connections.md)를 참고하세요.



[증분 기준·보관 한도](https://github.com/Shuhimer/data-viz-service/blob/865ae1e68d45ce5f109357c776ebeff4258679f9/docs/images/sql-retention/incremental-retention.png)
