# PostgreSQL·RabbitMQ·S3 준비

[English](platform-services.md) · 한국어

[설치 목차](../README.ko.md) · [기반 서비스 설치](../03-platform.ko.md)

기반 서비스를 클러스터에 직접 구성하는 운영자를 위한 예제입니다. 관리형 서비스를 사용할 때는 해당 절의 접근 권한과 연결 항목을 확인하세요.

## PostgreSQL

관리형이면 전용 DB와 사용자, TLS, 자동 백업/PITR, 연결 수 한도를 준비한다. 직접 설치 예:

```bash
helm upgrade --install cnpg cnpg/cloudnative-pg \
  --version 0.29.1 -n cnpg-system --create-namespace --wait
kubectl apply -f https://github.com/rabbitmq/cluster-operator/releases/download/v2.23.2/cluster-operator.yml
kubectl -n rabbitmq-system rollout status deployment/rabbitmq-cluster-operator
kubectl apply -f docs/install/examples/platform.yaml
kubectl -n prism get clusters.postgresql.cnpg.io,rabbitmqclusters,pvc
```

[platform.yaml](../examples/platform.yaml)은 PostgreSQL과 다음 절의 RabbitMQ 리소스를 함께 만든다. namespace `prism`과 기본 영속 StorageClass가 먼저 있어야 한다. PostgreSQL primary 연결은 `prism-db-rw.prism.svc:5432`, 생성된 계정 Secret은 `prism-db-app`이다. Secret의 `uri` 또는 `username`/`password`를 Secret 관리 경로로 `prism-runtime`에 옮긴다. 터미널 로그에 자격증명을 출력하지 않는다. CNPG 인증서에 맞는 CA와 hostname 검증을 적용한다. 운영 preflight는 `sslmode=verify-full`을 요구한다. `sslmode=require`는 동일한 검증이 아니다. 기본 이미지에 없는 CA 파일을 추가하려면 검토한 이미지 또는 chart 마운트 확장이 필요하다.

Prism migration은 전용 DB/schema에서 테이블·인덱스 생성 및 변경을 수행한다. `prism` 사용자는 해당 schema의 `USAGE/CREATE`와 기존 Prism 객체에 대한 소유권/변경 권한이 필요하며, 단순 SELECT/INSERT 권한만으로 설치되지 않는다. 일반 설치에 DB superuser는 필요하지 않다. 현재 chart는 migration과 앱 모두 같은 `runtime.existingSecret`의 `PRISM_DATABASE_URL`을 사용한다. 별도 migration 계정을 사용하려면 hook Secret 참조를 명시적으로 확장한다. Secret 안 DB 비밀번호는 URL 인코딩한다.

3 replica는 백업을 대신하지 않는다. 노드/AZ 분산, PVC 장애 대응, CNPG의 지원되는 백업 플러그인과 별도 객체 버킷, WAL 보존/PITR을 구성하고 복구 시험한다. [공식 CNPG 문서](https://cloudnative-pg.io/documentation/)를 기준으로 대상 버전의 백업 절차를 적용한다.

## RabbitMQ

위 operator와 `RabbitmqCluster`가 큐 서비스를 만든다. 기본 endpoint는 `prism-mq.prism.svc:5672`, 계정 Secret은 `prism-mq-default-user`이다. 기본 예제의 AMQP는 내부 평문이므로 운영에서는 [operator TLS 구성](https://www.rabbitmq.com/kubernetes/operator/using-operator)을 적용하고 `amqps://...:5671/...`로 연결한다. TLS가 없는 시험 연결을 운영 값으로 그대로 옮기지 않는다.

Prism 전용 vhost `prism`과 전용 사용자를 management UI/API 또는 조직의 RabbitMQ 관리 도구로 만들고 해당 vhost의 configure/write/read 권한을 준다. `/` vhost를 선택하면 URL에서는 `%2F`로 인코딩한다. 앱은 `prism.interactive`, `prism.batch` durable direct exchange/queue를 선언하며 queue에는 `x-queue-type=quorum`을 지정한다. 이 이름의 기존 classic queue가 있으면 선언 충돌이 나므로 큐 유형 이전을 별도로 계획한다. consumer/publisher 모두 해당 vhost의 configure/write/read 권한이 필요하다. 운영 큐의 복제 방식/정책과 Celery 호환성을 검증한다. **RabbitMQ 노드가 3개라는 사실만으로 모든 큐가 복제되는 것은 아니다.** management 포트는 내부 운영 접근만 허용한다. 큐가 중단되었을 때 outbox 적체 및 복구 후 소비를 확인한다.

## S3 객체 스토리지

관리형 S3 권장 준비:

1. Prism 전용 private 버킷과 리전을 지정한다.
2. 서비스에 해당 버킷의 List/Get/Put/Delete 및 필요한 multipart 권한만 부여한다.
3. 버전 관리·서버 측 암호화·백업 정책을 정하고 복구 시험한다.
4. 전체 현재 객체를 날짜만 보고 삭제하는 lifecycle을 설정하지 않는다. 앱 GC가 참조를 확인한다.
5. 브라우저에서 접근할 endpoint를 정한다. 직접 업로드를 켤 때는 정확한 origin의 PUT CORS가 추가로 필요하다. 직접 업로드를 꺼도 export는 presigned URL redirect이므로 브라우저에서 객체 다운로드 endpoint에 접근할 수 있어야 한다. `runtime.s3PublicEndpoint`를 비워 두면 내부 `s3Endpoint`가 서명 URL에도 사용된다.

Parquet 조회는 HTTP Range와 `If-Match`, 객체에 version ID가 있으면 `VersionId`를 사용하는 조건부 읽기를 수행한다. S3 호환 스토리지는 올바른 `Content-Range`, `Content-Length`, ETag 및 version 응답을 반환해야 한다. 앱의 ranged-read 경로와 업로드·내보내기를 함께 시험한다. `GetObjectVersion`은 버전 고정 조회에, `DeleteObjectVersion`은 버전 지정 GC에 필요하다. 관리 preflight에는 `GetBucketVersioning`, `GetEncryptionConfiguration` 및 직접 업로드 시 `GetBucketCORS` 읽기 권한도 필요하다. 이 점검 권한과 버킷 생성/정책 변경 같은 관리 권한은 앱 계정과 구분할 수 있다.

IAM workload identity를 쓰려면 `serviceAccount.annotations`만 넣고 완료로 간주하지 않는다. chart는 API/interactive worker/dispatcher의 일반 ServiceAccount token 자동 마운트를 끄며, Pod identity webhook의 projected token과 trust binding이 실제로 주입되는지 확인한다. migration hook에는 앱 ServiceAccount가 지정되지 않으며 ConfigMap도 주입되지 않는다. hook은 DB migration만 수행한다. maintenance도 앱 ServiceAccount를 지정하지 않으므로 S3 정리에 workload identity가 필요하면 별도 chart 확장/검토한 패치가 필요하다.

직접 평가용 S3가 필요하면 SeaweedFS를 설치할 수 있다. 저장소의 통합 시험도 S3 호환 서버를 사용한다. 다음 예제는 **영속 PVC를 쓰는 단일 구성요소 평가 설치**로, 스토리지 HA를 제공하는 예제가 아니다.

저장소 밖 `/secure/path/seaweed-s3.json`을 권한 600으로 만들고 난수 키를 입력한다:

```json
{"identities":[{"name":"prism","credentials":[{"accessKey":"REPLACE_RANDOM_ACCESS_KEY","secretKey":"REPLACE_RANDOM_SECRET_KEY"}],"actions":["Admin","Read","Write","List","Tagging"]}]}
```

```bash
kubectl -n prism create secret generic prism-s3-auth \
  --from-file=seaweedfs_s3_config=/secure/path/seaweed-s3.json
helm upgrade --install lake seaweedfs/seaweedfs --version 4.52.0 \
  -n prism -f docs/install/examples/seaweed-values.yaml --wait --timeout 10m
kubectl -n prism get svc,pvc
```

조회된 S3 Service의 endpoint/port를 사용한다. 관리용 AWS CLI에 위 키를 비밀 경로로 로드한 뒤 버킷을 생성한다. `PRISM_S3_ADMIN_ENDPOINT`는 운영자가 접근할 수 있는 S3 주소다.

```bash
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api create-bucket --bucket prism
aws --endpoint-url "$PRISM_S3_ADMIN_ENDPOINT" s3api head-bucket --bucket prism
```

예제의 Admin 자격증명은 초기 구성용이다. 운영 앱에는 버킷 범위 최소 권한 자격증명을 별도 발급한다. 운영 자체 호스팅은 filer 메타데이터 HA·master quorum·volume 복제/용량·TLS·장애 도메인·백업을 [SeaweedFS 공식 문서](https://github.com/seaweedfs/seaweedfs/wiki)에 따라 설계한다. S3 호환 제품마다 versioning·CORS·암호화 지원이 다르므로 [preflight](../06-operations.ko.md)로 확인한다.
