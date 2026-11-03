# R1 delivery — 기능 수보다 검증 가능한 제품 범위

**확인됨:** 기준 HEAD는 `4fc7183`이다. 기능이 부족한 초기 골격으로 보기는 어렵다. `backend/app/main.py`는 분석·모델·AI·공유·예약·전처리 라우터를 조립하고 `lifespan`에서 local 스케줄러도 시작한다. `connectors.py`의 `submit_sql`, `submit_table` 등은 local/cluster 분기를 각각 가진다. `frontend/src/api.ts`의 `request`는 URL 정규식으로 interactive 여부·202 응답의 작업 반환/자동 대기를 결정한다. **추론:** 새 기능 하나가 API 계약·두 실행 모드·worker·화면·문서·권한 검증을 동시에 늘릴 가능성이 높다. 파일 크기 자체보다 이 변경 경로의 결합도를 비용으로 계산해야 한다.

**확인됨:** `.github/workflows/ci.yml`에는 polars/duckdb 전체 백엔드 테스트, 프런트 테스트·빌드, 실제 PostgreSQL/RabbitMQ/S3 기반 cluster·복원, 이미지 smoke·Helm 검증이 정의돼 있다. 다만 `frontend/package.json`의 test는 Node 테스트이며 CI에 브라우저 여정이나 `check-locales.mjs`의 명시적 단계는 없다. `scale.yml`은 수동 실행이다. 테스트 존재를 현재 커밋의 성공으로 읽으면 안 된다. `docs/production-readiness.md`의 원격 CI 성공 증거는 `43a0e8a`이고 현재 HEAD 성공 여부는 **미검증**이다.

**확인됨:** `test_lake_connectors.py`는 실제 로컬 Delta/Iceberg 스냅샷과 mock BigQuery/REST를 구분한다. `docs/research/connectors.md`도 다수 원격 DB·BigQuery/Athena 실계정 검증, SDK 강제 중단, decimal→Float64 한계를 공개한다. README의 폭넓은 “지원”은 이 조건부 보증표를 제품 화면에서도 볼 수 있을 때 신뢰할 수 있다. 새 커넥터 수 증가는 검증 계정·드라이버·인증서·권한·운영 문서를 계속 유지하는 비용이다.

**확인됨:** 이번에는 `node scripts/check-locales.mjs`만 실행했고 12개 사전·각 1,848개 메시지·자리표시자 검사를 통과했다. 의미·원어민 자연스러움·RTL 브라우저 품질은 **미검증**이다. `docs/localization.md`도 기계 번역 검수를 권고한다. `cluster/db.py:migrate`에는 advisory lock·순서·ledger가 있지만 `ready`는 version3/localization 표식만 검사한다. 문서는 자동 downgrade 부재와 API/worker/frontend 동시 배포 필요를 명시한다.

**제안:** 신규 분석법·연결 종류 확장은 보류하고, 이미 있는 업로드→분석→대시보드→예약 한 여정의 브라우저 회귀, 지원 보증표, migration 호환성·복구 증거를 우선 완성한다. 운영 인수의 IdP·CORS·경보·복원은 저장소 도구만으로 완료됐다고 주장하지 않는다. **추론:** 현재 기회비용은 기능 부재보다 기존 기능을 믿고 반복 사용할 근거의 부족이다. 비용·납기 수치는 측정 전 산정하지 않는다.
