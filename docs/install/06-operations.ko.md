# 운영 인수와 장애 확인

[English](06-operations.md) · 한국어

[설치 목차](README.ko.md) · [운영 절차](../operations/README.ko.md)

팀 서비스를 공개하기 전에 대상 환경에서 로그인, 데이터 처리, 저장과 복구를 확인합니다.

| 운영 작업 | 문서 |
| --- | --- |
| 배포 전 노드·스토리지·용량 산정 | [자원 예산과 배치 설계](reference/cluster-capacity.ko.md) |
| 마이그레이션·Pod 상태와 작업 지표 확인 | [배포 상태와 모니터링](reference/cluster-monitoring.ko.md) |
| 자유 Python 네트워크 격리 확인 | [실행기와 CNI 인수](reference/python-executor.ko.md#자유-python-활성화-전-cni-인수) |
| 업그레이드·백업 복원·보존 정책 적용 | [복구 및 업그레이드](reference/upgrade-recovery.ko.md) |

<a id="노드-분산draindispatcher-진행-감시"></a>

노드 drain 또는 dispatcher 준비 상태를 조사할 때는 [Pod 분산과 heartbeat 설정](reference/cluster-capacity.ko.md#노드-분산draindispatcher-진행-감시)을 확인합니다.

## 인수 검사

실제 도메인·계정·원본 데이터·제공업체별로 실행 결과를 기록한다. 소량 시험 후 대표 부하로 확장한다.

| 검사 | 통과 기준 |
| --- | --- |
| 기본 상태 | `/api/health`, `/api/ready` 정상; API·worker·dispatcher·migration 정상 |
| 로그인/권한 | 잘못된 JWT 거부; 서로 다른 workspace 데이터 격리; 초기 관리자와 일반 계정 역할 확인 |
| 영속성 | 업로드 → 차트 → 대시보드 저장 후 API/worker 재시작에도 유지 |
| 데이터 연결 | 선택 원본마다 인증·허용 목록·소량 import·타입·timeout·거부 동작 확인 |
| 작업 복구 | 시험 worker 종료 후 lease 복구, 결과 중복 공개 방지, outbox 적체 회복 |
| SQL 예약 | 빌드 상태·실패 시 이전 버전 유지·성공 시 차트 갱신 확인 |
| Python 선택 시 | Job 실행·RWX 접근·timeout·네트워크 격리·출력 크기 제한 확인 |
| AI 선택 시 | 실제 제공업체 텍스트 도구 호출, 권한 재검사, 비용/호출 제한 확인 |
| 메일 선택 시 | 승인한 시험 수신자에게 캡처·발송·이력·시간대 확인 |
| 복구 | 별도 DB/버킷에 백업 복원 후 대표 데이터·보드·암호화 자격증명 확인 |
| 부하 | 대표 컬럼 수/Join/그룹 수/동시 사용자에서 p95·메모리·scratch·큐 대기 측정 |

운영 Secret뿐 아니라 chart ConfigMap에 대응하는 `PRISM_PUBLIC_ORIGIN`, `PRISM_JWT_ISSUER`, `PRISM_JWT_AUDIENCE`, `PRISM_JWKS_URL`, `PRISM_S3_BUCKET`, `PRISM_S3_ENDPOINT`, `AWS_DEFAULT_REGION` 등의 환경변수도 안전하게 로드한 관리 호스트에서:

```bash
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py
PYTHONPATH=backend .venv/bin/python tools/production_preflight.py --live
```

offline 검사는 설정을 검사하며 네트워크 항목은 `blocked`로 남긴다. live 검사는 실제 DB/JWKS/S3 등의 읽기 접근과 필요한 속성을 확인한다. PostgreSQL은 `sslmode=verify-full`, broker는 `amqps`, HTTP endpoint는 HTTPS를 요구한다. 현재 preflight의 broker 검사는 URL scheme 확인이며 AMQP 인증·queue publish/consume 성공을 검증하지 않는다. 통과가 전체 보안·성능·외부 드라이버 호환성을 인증하는 것은 아니다. 자격증명이 포함된 환경변수나 Secret YAML을 장애 티켓에 붙이지 않는다.

## 증상별 확인

| 증상 | 먼저 확인할 항목 |
| --- | --- |
| 로그인 반복·401 | issuer/audience, ID/access token 전달 방식, workspace claim, proxy cookie domain/Secure, 서버 시간 |
| 설치 migration 실패 | Secret 사전 생성, DB URL·DNS·TLS·권한, image pull, hook Job 로그 |
| 업로드 413·중단 | 앱 한도, Ingress body/timeout, direct upload CORS/public endpoint, 디스크 |
| 작업이 대기만 함 | dispatcher, outbox, Rabbit vhost/권한, worker queue 이름, workspace admission |
| 507·OOMKilled·Evicted | 전체 객체 cacheBytes와 별도 range cache, worker 메모리/spill/scratch limit, 노드 ephemeral 여유, 단일 작업 크기 |
| Python Pod Pending | RWX StorageClass/PVC, UID 권한, image pull, RuntimeClass, 리소스 쿼터 |
| Python 외부 요청 실패 | 기본 네트워크 차단 동작; 필요한 패키지는 executor 이미지에 포함 |
| 외부 연결 목록 없음 | 현재 workspace, 설정 → 데이터 연결의 등록/활성화·허용 대상, API/worker의 동일 connector 암호화 키, rollout 완료 |
| SFTP 접속 거절 | host fingerprint·known_hosts 파일 마운트·계정·허용 루트 |
| AI/SMTP 암호 해독 실패 | 모든 Pod의 동일 Fernet 키, 복원 당시 키, 키 변경 여부 |
| 보고서 실패 | Chromium 경로·글꼴·worker 자원, SMTP TLS/auth, 자산 권한·저장된 이미지 |
| HPA unknown / KEDA 실패 | Metrics Server, KEDA CRD/operator, broker 접근, scaler 권한 |
