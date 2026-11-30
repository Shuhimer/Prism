# 조직 로그인과 인증 프록시 설치

[English](oidc-gateway.md) · 한국어

[설치 목차](../README.ko.md) · [기반 서비스 준비](../03-platform.ko.md)

Keycloak과 Traefik·oauth2-proxy를 사용한 설치 예입니다. 조직에서 이미 운영하는 IdP 또는 게이트웨이가 있다면 토큰 전달과 워크스페이스 claim 설정을 확인하세요.

## IdP와 클라이언트 준비

Prism은 외부 OIDC/JWT 인증을 사용한다. Entra ID·Keycloak 등 기존 IdP를 사용할 수 있다. 직접 Keycloak을 설치한다면 [공식 컨테이너 설치](https://www.keycloak.org/server/containers)를 기준으로 다음을 준비한다.

- 고정 이미지 예: `quay.io/keycloak/keycloak:26.8.1`.
- Prism DB와 구분된 Keycloak DB/사용자와 영속 PostgreSQL.
- `KC_DB=postgres`, `KC_DB_URL`, `KC_DB_USERNAME`, `KC_DB_PASSWORD`를 Secret으로 주입.
- `KC_HOSTNAME=https://identity.example.com`, TLS 종료 프록시 뒤에서는 `KC_HTTP_ENABLED=true`, `KC_PROXY_HEADERS=xforwarded`를 설정하고 신뢰하는 프록시만 접근 허용.
- 최초 `KC_BOOTSTRAP_ADMIN_USERNAME`/`KC_BOOTSTRAP_ADMIN_PASSWORD`로 관리자 초기화 후 bootstrap 자격증명 제거.
- 운영 `start` 명령 사용; `start-dev`로 외부 서비스하지 않는다. 다중 replica는 Keycloak 자체 캐시/클러스터 구성까지 별도 설정한다.

컨테이너 실행 예(비밀 파일은 저장소 밖, 권한 600):

```bash
docker run -d --name prism-keycloak \
  --env-file /secure/path/keycloak.env \
  --publish 127.0.0.1:8080:8080 \
  quay.io/keycloak/keycloak:26.8.1 start
```

이 예제는 동일 호스트의 HTTPS reverse proxy가 `identity.example.com`을 8080으로 전달하는 구성이다. Kubernetes에서는 동일 환경을 Deployment/Secret/Service/Ingress로 옮기거나 공식 Keycloak operator를 사용한다. 외부 PostgreSQL에 상태를 저장하며 DB 백업을 별도 수행한다.

IdP에서 realm `analytics`, confidential OIDC client `prism`, 정확한 redirect URI `https://analytics.example.com/oauth2/callback`을 등록한다. 사용자의 `sub`와 **관리자가 통제하는** `workspace=analytics-team` claim을 토큰에 포함한다. workspace를 사용자가 프로필에서 임의 변경하게 하면 안 된다. 토큰 서명은 앱이 지원하는 RS256/ES256과 issuer의 JWKS를 사용한다. 초기 관리자의 실제 subject를 `runtime.workspaceAdmins`에 등록한다. 이메일 주소와 subject는 같다고 가정하지 않는다.

## Ingress와 OIDC 프록시

새 설치에는 사용 중인 유지보수되는 Controller를 선택한다. 다음은 Traefik 예다. 기존 환경의 Controller가 있으면 설치를 생략한다.

```bash
helm upgrade --install traefik traefik/traefik --version 42.3.0 \
  -n traefik --create-namespace --wait
```

LoadBalancer 주소로 DNS를 연결하고 조직 인증서 또는 cert-manager로 `prism` namespace에 `analytics-tls` TLS Secret을 만든다. 기존 nginx 전용 annotation을 Traefik에 복사하지 않는다.

oauth2-proxy용 Secret `prism-oidc`에 `client-id`, `client-secret`, `cookie-secret` 키를 넣는다. client-id는 `prism`, client-secret은 IdP가 발급한 값, cookie-secret은 oauth2-proxy 문서에 맞는 32바이트 난수의 base64 값이다. 예시 파일 `/secure/path/oidc.env`를 사용한다면:

```bash
kubectl -n prism create secret generic prism-oidc --from-env-file=/secure/path/oidc.env
helm upgrade --install prism-login oauth2-proxy/oauth2-proxy --version 10.7.1 \
  -n prism -f docs/install/examples/oauth-values.yaml --wait
```

[oauth-values.yaml](../examples/oauth-values.yaml)의 도메인·issuer·허용 이메일 도메인을 수정한다. 사용자 그룹 허용 정책도 IdP에 적용한다. **Prism 자체 ingress는 비활성 상태로 유지**하고 공개 경로가 인증 프록시를 거치게 한다. Service/NetworkPolicy로 API 우회 접근도 제한한다.

이 예제의 `pass_authorization_header`는 **OIDC ID token을 Authorization Bearer로 전달**한다. 따라서 ID token에 workspace claim이 있어야 하고 Prism의 issuer/audience가 그 토큰의 `iss`/`aud`(client `prism`)와 일치해야 한다. 조직이 access token만 허용한다면 검증된 access token을 Authorization에 전달하는 gateway로 구성한다. `pass_access_token`의 `X-Forwarded-Access-Token`만 켜는 것으로는 Prism 인증이 되지 않는다.

브라우저 로그인·로그아웃, 세션 만료, 잘못된 audience/만료 JWT 거부, 서로 다른 workspace 격리를 확인한다. 외부에서 입력한 Authorization을 프록시가 적절히 제거/대체하는지도 검사한다. 대시보드 공유 URL 역시 이 topology에서는 프록시 로그인 정책의 적용을 받는다. 로그인 없는 외부 공유가 필요하면 공유 경로만 좁게 허용하는 별도 gateway 정책을 설계하며 `/api` 전체를 인증 예외로 만들지 않는다.
