# JDBC 드라이버와 공용 클라우드 인증

[English](connector-drivers.md) · 한국어

[설치 목차](../README.ko.md) · [데이터 연결](../04-connectors.ko.md)

커스텀 JDBC 드라이버를 배포하거나, API와 워커가 서비스 공용 IAM·ADC로 원본 데이터를 읽어야 할 때 설정합니다.

## 관리자 custom JDBC

1. 공급자 공식 JDBC JAR, 드라이버 class, URL 형식, 라이선스와 무결성을 확인한다.
2. 승인 JAR을 서비스 내부 S3 버킷에 업로드하고 SHA-256을 기록한다.
3. values에 다음을 추가한다. chart init container가 내려받아 드라이버 디렉터리에 제공한다.

```yaml
runtime:
  jdbcDriverObjects:
    - key: approved-jdbc/vendor-driver.jar
      sha256: REPLACE_WITH_64_LOWERCASE_HEX_SHA256
```

4. 관리자 UI에서 **Custom JDBC**를 선택하고 JAR 파일명, 드라이버 클래스, JDBC URL, 사용자 이름, 비밀번호, 허용 테이블을 입력해 저장한다. URL은 공급자의 JDBC 형식을 사용한다.
5. **연결 테스트** 후 실제 테이블을 가져와 timeout·자료형·행 수를 확인한다. Java는 표준 앱 이미지에 포함된다. JAR 배포 후 연결 변경은 UI에서 수행하며 별도 등록 manifest를 사용하지 않는다.

## 공용 클라우드 인증 경계

클러스터는 워크스페이스 관리자가 서비스 공용 IAM/ADC로 임의의 버킷이나
다른 워크스페이스 데이터를 읽지 못하도록 기본 거부합니다. 다음 연결은
배포 관리자가 `PRISM_CONNECTOR_IDENTITY_POLICY`에 정확한 대상을 등록해야 합니다.

- access key/secret을 UI에 따로 입력하지 않은 S3
- GCS, BigQuery, Athena, Delta, Iceberg. Iceberg의 catalog credential을 입력해도
  실제 데이터 파일 접근에 공용 identity가 쓰일 수 있어 정책이 필요합니다.

정책은 **워크스페이스 ID → 연결 별칭 → kind와 settings** JSON입니다.
`GET /api/admin/connections`의 해당 연결에서 `kind`와 `settings`를 확인하고
그대로 기록합니다. 비어 있는 선택 필드와 `resource_id`를 저장했다면 그것도
포함합니다. `credential_fields`, `revision`, `enabled`, 인증정보는 넣지 않습니다.
버킷·prefix·endpoint·허용 테이블 등 저장된 공개 설정 전체가 일치해야 합니다.

예를 들어 실제 저장된 공개 설정이 아래와 같다면 runtime Secret에 추가할
패치 파일 `connector-policy.patch.yaml`은 다음과 같습니다. 기존 Secret을
새로 만들거나 다른 키를 제거하는 대신 이 키만 병합합니다.

```yaml
stringData:
  PRISM_CONNECTOR_IDENTITY_POLICY: >-
    {"workspace-a":{"source":{"kind":"s3","settings":{"bucket":"tenant-a","prefix":"approved/"}}}}
```

```bash
kubectl patch secret prism-runtime -n prism --type merge --patch-file connector-policy.patch.yaml
kubectl rollout restart deployment -n prism -l app.kubernetes.io/instance=prism
```

namespace, Secret 이름(`runtime.existingSecret`), release 이름은 실제 설치값으로
바꿉니다. chart에는 `runtime.connectorIdentityPolicy` 필드가 없습니다.
공통 Secret의 환경변수를 API·worker·dispatcher가 읽으며, Secret 값만 바꾸면
ConfigMap checksum이 바뀌지 않으므로 프로세스 재시작이 필요합니다.
로컬 실행에서는 같은 JSON을 환경변수로 줄 수 있지만, `DATA_VIZ_MODE=local`은
단일 운영자의 공용 identity를 그대로 사용할 수 있습니다.

정책 누락·형식 오류·다른 workspace/alias·설정 변경은 클라우드 접근 전에
거부합니다. 기존 클러스터의 공용 identity 연결도 업그레이드 후 정책 등록이
필요합니다. UI에서 리소스나 endpoint를 바꾸면 배포 정책도 다시 맞춰야 하며,
연결 테스트와 실제 가져오기를 모두 확인합니다. 배포 관리자는 정책에 넣는
대상과 서비스 IAM 권한을 검토하고, 필요한 리소스만 허용합니다.

명시적인 S3 자격증명은 정책 없이 사용할 수 있으며 사내 HTTP S3/MinIO
endpoint도 유지됩니다. HTTPS 파일과 REST JSON은 HTTPS만 지원합니다.
사내 네트워크 접근은 DNS·방화벽·egress 정책에서 제어합니다.
`PRISM_AI_ALLOWED_HOSTS`는 AI 주소에만 적용되며 데이터 연결용 허용 목록이
아닙니다. 이 정책도 명시적 자격증명을 쓰는 연결의 네트워크 목적지를 제한하는
기능은 아닙니다.

## 네트워크 대상 정책

HTTPS 파일, REST JSON, S3 `endpoint_url` 목적지는 API와 워커가 이름을 확인하며, loopback, link-local(169.254.169.254 포함), 사설, 예약, multicast, 미지정 주소로 확인되는 호스트는 거부하고 검증된 주소로 연결을 고정합니다. 사내망 배포에서는 API와 워커에 `PRISM_CONNECTOR_ALLOWED_HOSTS`를 정확한 호스트명, IP, CIDR의 쉼표 목록으로 설정하세요. 예: `PRISM_CONNECTOR_ALLOWED_HOSTS=minio.internal.example.com,10.20.0.0/16`. SFTP와 SQL/JDBC 호스트에는 적용되지 않습니다.

S3는 연결을 시도할 때마다 실제 요청 주소를 검증합니다. SDK에서 선택한 가상 호스트의 버킷 이름과 리전 엔드포인트도 포함합니다. [사내 송신 프록시 설정](../04-connectors.ko.md#사내-송신-프록시)을 참조하세요.
