# 운영 배포 준비와 인수

이 문서는 배포 명령의 승인을 대신하지 않는다. 현재 운영 계정·Kubernetes context·Secret 바인딩은 제공되지 않아 실제 배포와 운영 인수는 **blocked**다. 저장소의 테스트 인프라를 운영 대상으로 사용하지 않는다.

## 실제 CI 증거

커밋 `43a0e8ab61f3f989bb81566a6113a9a79db3345d` push의 [Validate starter #41386248974](https://github.com/Shuhimer/data-viz-service/actions/runs/41386248974)는 success다. 두 엔진 테스트, frontend, 실제 cluster/격리 복원, Docker smoke와 Helm 검증을 실행하는 workflow다. 이는 해당 커밋의 증거이며 이후 문서/도구 변경의 원격 CI 결과는 새 push 후 확인한다.

## 배포 입력 준비

1. `deploy/helm/prism/values-production.example.yaml`을 환경별 비밀 없는 values로 복사한다. example domain·bucket·release tag를 실제 값으로 바꾼다. immutable release tag를 사용하고 이미지 registry 공급/접근 권한을 확인한다.
2. namespace에 `runtime.existingSecret`을 준비한다. `PRISM_DATABASE_URL`은 TLS `sslmode=verify-full`, `PRISM_BROKER_URL`은 `amqps`, `PRISM_MODEL_SIGNING_KEY`는 API/worker 공통 32바이트 이상이다. Secret 값은 values·Git·터미널 출력에 넣지 않는다. cloud workload identity를 우선 사용하고 필요할 때만 S3 access credentials를 Secret에 넣는다.
3. PostgreSQL CA·broker CA 검증, DB migration 권한, S3 private bucket/versioning/encryption과 접근 권한을 준비한다. amqps URL 자체로 인증서 검증 설정을 입증하지 않는다. 운영 broker의 TLS 설정을 별도로 검증한다.
4. Ingress TLS Secret과 OIDC 인증 프록시를 준비한다. JWT issuer/audience/JWKS와 workspace claim을 실제 IdP 계약에 맞춘다. JWT를 받지 못한 요청을 로그인 HTML로 redirect하는 프록시는 preflight 익명401 계약과 다르므로 API 인증 정책을 명시적으로 조정한다.
5. Direct upload는 bucket CORS와 브라우저 업로드 검증 전까지 비활성으로 둔다. 활성화 시 정확한 앱 origin의 PUT과 Content-Type을 허용한다. preflight는 broad `*` origin을 통과시키지 않는다. S3 public endpoint·서명·TLS·브라우저의 실제 preflight는 별도 확인한다.

```bash
helm lint deploy/helm/prism -f /secure-config/production-values.yaml
helm template prism deploy/helm/prism -f /secure-config/production-values.yaml > /tmp/prism-production.yaml
```

실제 `helm upgrade --install`은 대상 context/namespace·외부 의존성·복구계획을 인수한 후 운영 담당자가 실행한다. 이 작업에서는 실행하지 않았다. migration hook은 version3까지 갱신하며 downgrade를 자동 제공하지 않는다.

## 값이 노출되지 않는 preflight

실제 배포와 같은 설정·Secret·workload identity가 주입된 환경에서 실행한다. Secret은 존재 여부만 보고하며 값과 길이를 출력하지 않는다. 기본 실행은 네트워크 호출이 없는 offline 점검이다.

```bash
.venv/bin/python tools/production_preflight.py > /secure-reports/preflight-offline.json
.venv/bin/python tools/production_preflight.py --live > /secure-reports/preflight-live.json
```

출력은 check/status/detail만 포함한다. URL·connection string·Secret·SDK 응답·예외 본문을 기록하지 않는다. exit0=실행한 자동 점검 통과, exit1=정책/응답 실패, exit2=설정/접근 부재 또는 offline으로 미검증. exit0이어도 아래 수동 인수는 완료되지 않는다.

`--live`는 TLS 검증을 켠 HTTPS GET(JWKS 최대1MiB), readiness·무인증 dataset 거절, S3 HeadBucket/GetBucketVersioning/GetBucketEncryption/GetBucketCors, PostgreSQL read-only SELECT만 실행한다. 업로드·삭제·작업 제출·Secret 조회/수정·배포는 하지 않는다. 조회 권한 부족은 blocked이며 S3 설정이 틀렸다고 단정하지 않는다. S3 설정 조회 권한은 운영 감사용 identity에만 부여할 수 있다. runtime 최소권한 계정에 억지로 추가하지 않는다.

## 운영 수용 증거표

| 수용 항목 | 확보할 증거 | 현재 |
| --- | --- | --- |
| 배포 대상 | 승인된 context/namespace/domain 및 immutable image | blocked: 대상 미제공 |
| 인증/격리 | 실제 IdP owner/editor/viewer·외부 수신자·미초대 계정으로 권한/회수 시험 | blocked |
| 연결/암호화 | live preflight, broker CA 인증 실패 거절, S3 IAM 최소권한·KMS 정책 | blocked |
| 업로드 | 실제 브라우저 CORS/대용량·중단·만료, ingress body/idle 제한 | blocked |
| HA/부하 | 합의한 동시 사용자·위젯·ML workload의 p95/실패율 및 노드/zone/broker/DB 장애 복구 | blocked |
| 데이터 복구 | 키 escrow 포함 운영 복원 drill, 데이터·artifact·ACL 확인, 승인된 RPO/RTO | blocked |
| 관측 | 실제 collector/alert route 수신, queue/lease/disk 경보와 담당자 대응 | blocked |
| 보존 | GC dry-run 검토, 유지기간·outbox·S3 과거version/multipart·scratch 정책 | blocked |

키 교체는 자동 rotation 기능이 아니다. 기존 모델을 계속 사용하려면 백업 당시 signing key를 복원해야 한다. 상세 절차와 보존의 보수적 범위는 [운영 문서](operations.md), 구현·검증 기준은 [GOAL](GOAL.md)을 따른다.
