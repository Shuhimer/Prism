# 데이터 API와 백그라운드 작업

[데이터 처리·분석 구현 참고](data-reference.md)

## 주요 API

- `POST /api/datasets?background=true`: multipart 파일 업로드 → job.
- `POST /api/imports`: 관리된 서버 상대 경로 → job.
- `POST /api/datasets/join?background=true`: 연결 키·종류·관계 지정.
- `POST /api/datasets/{id}/pivot?background=true`: 행 차원·열·값·집계·필터.
- `POST /api/datasets/{id}/query`: projection·filters·limit(최대 1,000)·offset.
- `GET /api/datasets/{id}/definition`: 파일 경로를 제외한 모델 정의.
- `GET /api/jobs`, `GET /api/jobs/{id}`: 최근 작업 및 결과.
- 기존 health/dataset/chart/analysis/export API도 제공합니다. `POST /api/analyze`만 초기 예제 호환을 위해 5MiB·50,000행 제한을 유지합니다.

## 내보내기와 백그라운드 작업

- 데이터: 전체 행의 CSV/JSON/Parquet/Excel. 파일 sink 또는 10,000행 배치로 디스크에 쓰고 FileResponse로 전송합니다.
- 차트: PNG/SVG/설정 JSON.
- 대시보드: 현재 연동 상태의 PNG/PDF, 설정 JSON. 설정 JSON에는 원본 데이터가 포함되지 않습니다.
- 분석: 전체 결과 JSON, 선택 테이블 CSV.

Excel 한도를 넘는 데이터는 오류를 표시하고 CSV/Parquet 사용을 안내합니다. CSV/Excel의 업로드 문자열이 수식으로 실행되지 않도록 처리합니다. `backend/.local/exports/`의 전송용 파일은 정상 전송 완료 후 삭제합니다.

업로드·서버 가져오기·Join·Pivot·분석에는 작업 API를 사용합니다. 상태는 queued/running/succeeded/failed이며 화면을 이동해도 백엔드 작업은 계속됩니다. **최근 서버 작업**에서 결과 데이터셋을 다시 열 수 있습니다. 로컬 큐는 동시 2개, 대기 포함 최대 8개이며 단일 API 프로세스를 기준으로 합니다. 작업 상태는 SQLite에 보관하지만 프로세스 재시작 후 계산을 재개하지는 않고 중단 상태로 표시합니다. 이 단일 프로세스 큐는 local 모드에만 사용합니다. cluster 모드에서는 차트·query·export까지 Celery 작업으로 처리하고 PostgreSQL에 상태를 보관합니다.

## 작업 취소와 요청 제한

취소는 DB 상태와 fencing을 먼저 적용하므로 취소된 작업이 결과를 공개할 수 없습니다. 실행 중 Celery prefork child는 heartbeat 확인 시 최대 약 5초 내 중단을 시도합니다(저장소 장애 시 lease 예산 적용). 물리적 중단에는 임시파일/미참조 S3 객체가 남을 수 있어 운영 GC가 필요합니다. 완료와 취소가 경합해 이미 완료된 경우에는 완료 결과를 유지합니다.

업로드는 multipart 파싱 이전 총 수신 byte와 Content-Length를 제한하며 chunked 요청에도 적용합니다. `/api/datasets`는 파일 제한+1MiB multipart envelope, legacy `/api/analyze`는 5MiB+1MiB입니다. 실제 파일 한도는 기존 ingest 단계에서도 검사합니다. 기타 요청은 `PRISM_MAX_REQUEST_BYTES`(기본16MiB), 전체 활성 큐는 `PRISM_GLOBAL_MAX_JOBS`(기본1000), workspace 활성 큐는 기존20개입니다. Helm의 `runtime.maxRequestBytes`, `runtime.maxGlobalJobs`로 조절합니다. HTTP 수신 idle timeout은 기본 30초, 전체 timeout은 3,600초입니다. cluster direct S3 multipart는 `PRISM_DIRECT_UPLOAD_ENABLED=true`로 활성화하고 브라우저 PUT CORS를 설정합니다. 서버가 part/전체 크기와 세션 소유권을 검증합니다. ingress 제한은 운영 환경에서도 설정하세요.

## 스키마와 작업 캐시

배포 전에 `python -m app.cluster.db` 또는 Helm migration hook을 실행해야 합니다. 순서형 migration은 작업·보드 ACL·공유·캐시·스케줄링·모델·계정·보존 정책·의미 메타데이터·AI 사용량 등 현재 릴리스의 테이블을 준비하고 적용 ledger를 기록합니다. 새 위젯을 이해하지 못하는 이전 프런트로 롤백하면 분석 위젯을 표시할 수 없으므로 API/worker/frontend를 함께 배포하세요.

cluster interactive 결과는 workspace·snapshot·계산 조건·공유 범위별 TTL 캐시(기본 60초)와 single-flight를 사용합니다. workspace별 interactive/batch 실행 한도는 각각 기본 1이며 round-robin dispatch로 한 workspace의 연속 점유를 줄입니다. 공유 실행은 다른 구독자 보호를 위해 개별 취소를 거절하며 interactive hard timeout은 기본 120초입니다. 이는 production SLA 보장이 아닙니다.

cluster API와 모든 worker에 동일한 **`PRISM_MODEL_SIGNING_KEY`(32바이트 이상)** Secret이 필요합니다. 누락 시 시작을 거절합니다. Helm `runtime.existingSecret`에 다른 cluster credentials와 함께 넣고 Git에 저장하지 마세요. 로컬 모드는 데이터 디렉터리에 권한 0600의 키를 원자적으로 생성합니다. 백업은 키를 포함하지 않으므로 별도 보관·동일 키 복원이 필요합니다.


운영 대상 연결 전에는 [운영 배포 준비](../operations/production-readiness.md)의 production values 예제와 `tools/production_preflight.py`를 사용하세요. 기본은 네트워크를 사용하지 않는 offline 점검이며, `--live`는 Secret 값을 출력하지 않고 TLS/JWKS·인증 경계·S3 설정·PostgreSQL을 읽기 전용으로 확인합니다. 실제 운영 계정/클러스터 인수는 배포 환경에서 별도로 수행해야 합니다.
