# 설치 가이드·Helm 교차 검증 보조 결과

2026-11-08, 36번 설치 영역의 상위 라운드에 제공한 독립 보조 검사다. 이 검사를 추가 라운드로 집계하지 않는다. 실제 Kubernetes 설치·새 앱 이미지 빌드·운영 Secret 반입 없이 소스/문서 대조와 고정 버전 차트 렌더링을 수행했다.

도구: Helm `v3.17.3`, kubeconform `v0.6.7`. 실행 로그: `/tmp/audit36-install-crosscheck.log`; 렌더링/공식 CRD에서 추출한 JSON Schema: `/tmp/audit36-install-crosscheck/`. 모두 임시 경로이며 배포 산출물이 아니다. 차트 다운로드도 이 경로에만 보관하고 사용자 Helm 설정을 변경하지 않았다.

## 앱 차트

각 구성에서 `helm lint`, `helm template analytics … -n prism`, `kubeconform -strict -summary`를 실제 실행했다.

| 구성 | 입력 values | 스키마 결과 |
| --- | --- | --- |
| 기본값 | `deploy/helm/prism/values.yaml` | 11 유효, 오류0, 제외0 |
| 기본 cluster | `docs/install/examples/cluster-values.yaml` | 9 유효, 오류0, 제외0 |
| 전체 기능 | cluster + `full-values.yaml` | 12 유효, 오류0, 제외0 |
| production 예제 | `deploy/helm/prism/values-production.example.yaml` | 15 유효, 오류0, 제외0 |
| 선택 운영 기능 | cluster + full + HPA/KEDA/Ingress/maintenance 활성 | 표준 리소스15 유효, KEDA ScaledObject2개는 공식 CRD 스키마로 별도 유효 |

기본 스키마에 KEDA CRD가 없어 첫 검사에서 제외됐던 ScaledObject2개는 KEDA chart `2.21.0`을 다운로드하고, 포함된 `openAPIV3Schema`를 추출해 각각 strict 검증했다. 제외2개를 유효로 간주한 것이 아니다.

## 외부 차트와 플랫폼 예제

문서의 고정 버전을 실제 다운로드해 lint/template을 실행했다. OAuth/Seaweed 예제 values는 그대로 적용했으며 Secret은 기존 Secret 이름만 참조한다. 실제 키·비밀번호를 넣지 않았다.

| 차트·예제 | 버전 | 실제 결과 |
| --- | --- | --- |
| oauth2-proxy + `oauth-values.yaml` | 10.7.1 / app7.15.5 | lint/template 성공, 표준 리소스6 유효 |
| SeaweedFS + `seaweed-values.yaml` | 4.52.0 / app4.52 | lint/template 성공, 표준 리소스13 유효 |
| CloudNativePG operator | 0.29.1 / app1.30.1 | lint/template 성공, 표준 리소스11 유효·CRD 정의11개는 기본 스키마에서 제외 |
| Traefik | 42.3.0 / appv3.7.17 | lint/template 성공, 표준 리소스6 유효·CRD 정의25개는 기본 스키마에서 제외 |
| `platform.yaml` PostgreSQL Cluster | CNPG chart의 공식 CRD | 1 유효, 오류0, 제외0 |
| `platform.yaml` RabbitmqCluster | operator v2.23.2 공식 manifest의 CRD | 1 유효, 오류0, 제외0 |

`platform.yaml`의 두 사용자 리소스는 기본 kubeconform에서 모두 제외되므로 CNPG/RabbitMQ의 고정 버전 CRD를 직접 읽어 JSON Schema로 재검증했다. CRD 정의 자체를 Kubernetes API server에 설치하거나 admission/controller가 작동함을 검사한 것은 아니다. 클러스터 버전별 controller 호환성은 대상 환경에서 별도로 인수한다.

## 소스와 문서 대조

- 최소 설치의 Python3.12/Node22·잠금 의존성·`make setup/api/web`, 루트 Dockerfile의 통합 정적 웹·UID10001·Chromium/글꼴/JRE/ODBC를 대조했다. 새 빈 환경에 패키지를 재설치한 검사는 아니다.
- cluster의 외부 PostgreSQL/RabbitMQ/S3·JWT·runtime Secret·pre-install migration 순서, `analytics-prism:80`과 OAuth upstream, Python의 별도 이미지/RWX/Job RBAC/네트워크 정책을 실제 렌더와 대조했다. Python PVC/token은 batch worker에만 마운트됨을 확인했다.
- Seaweed 예제의 PVC와 `prism-s3-auth`/`seaweedfs_s3_config`, OAuth의 `prism-oidc`·Authorization ID token 전달·인증 프록시 토폴로지를 대조했다.
- `04-connectors.md`의 전체 갱신 전용 설명과 `05-options.md`의 출력 토큰 선택 안내가 이전 계약임을 상위 담당자에게 보고했다. 상위 담당자가 수정한 최종 문장에서 SQLite/PostgreSQL/JDBC의 제한적 append-only 파일럿·정수 키/워터마크/보존 설정, 출력 토큰 선택 설정 제거가 현재 소스와 맞음을 다시 확인했다.
- 로컬 문서 링크 검사: 131개 Markdown, 누락0. 예제 placeholder는 교체되지 않은 상태로 유지했다.

## 인수 한계

lint/template/schema 통과는 Kubernetes 배포 성공이 아니다. 실제 이미지 pull·새 앱 이미지 비루트 기동·migration·OIDC 로그인·스토리지/PVC·CNI 차단·SMTP/외부 모델/원천 접속을 대신하지 않는다. 상위 담당자가 기록한 이미지 런타임의 vfs 디스크 사전 차단도 이 정적 검사로 해소하지 않는다. 컨테이너/이미지/사용자 볼륨 정리나 실제 배포는 수행하지 않았다.
