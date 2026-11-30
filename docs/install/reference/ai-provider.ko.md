# AI 모델 서버 연결

[English](ai-provider.md) · 한국어

[설치 목차](../README.ko.md) · [선택 기능](../05-options.ko.md)

워크스페이스에서 사용할 모델 주소와 인증정보를 준비하고 텍스트 질의부터 확인합니다.

## AI 에이전트

외부 OpenAI 호환 API를 사용하면 앱 서버에 GPU가 필요 없다. `/chat/completions`와 function tools를 지원하는 endpoint/model을 준비한다. 모든 내부 도구는 텍스트 모델로 사용할 수 있다.

API 토큰을 모델 등록부에 저장하려면 Fernet 키를 생성해 `PRISM_AI_ENCRYPTION_KEY`로 runtime Secret에 저장한다. 다음 명령의 결과는 비밀이며 공개 로그에 남기지 않는다. SMTP 키는 별도로 생성한다.

```bash
.venv/bin/python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

공용 모델 관리자 subject는 `PRISM_AI_ADMIN_SUBJECTS='["actual-subject"]'`로 설정한다. 개인 모델과 공용 모델은 UI에서 등록하며 API 키는 서버에서 암호화한다. 등록된 endpoint는 HTTP 또는 HTTPS를 사용할 수 있다. URI와 선택적인 토큰을 입력한 뒤 모델 목록을 조회하거나 모델 ID를 직접 입력한다. 모델별 최대 컨텍스트 윈도우(기본 1048576)을 실제 제공자 한도로 설정한다. 대화·도구 입력이 80%에 도달하면 작업 요약을 생성한다. 호환 API의 토큰 수는 보수적으로 추정될 수 있다. 사내 private endpoint는 관리자가 `PRISM_AI_ALLOWED_HOSTS='["model.internal.example.com"]'`로 정확한 호스트를 허용하고 CA를 신뢰하도록 구성한다.

서버 기본 모델을 사용할 경우 values와 Secret으로 설정할 수도 있다:

```yaml
runtime:
  aiBaseUrl: https://provider.example.com/v1
  aiModel: provider-model-id
  aiTimeoutSeconds: 60
```

`PRISM_AI_API_KEY`는 Secret에만 둔다. 최대 출력 토큰과 `max_tokens`/`max_completion_tokens` 선택 설정은 제공하지 않으며 호출에 임의 출력 상한을 추가하지 않는다. 모델의 실제 컨텍스트 윈도우와 제공자 측 출력 한도는 별개다. API root 뒤에 앱이 `/chat/completions`를 붙인다. Responses API 전용 endpoint는 그대로 사용할 수 없다. `PRISM_AI_HOURLY_CALL_LIMIT`(기본 workspace당 시간당 100회)은 호출 제한이며 금액 기준 예산이 아니다.

검증: 텍스트 질의 → 메타데이터 기반 차트 제안 → 사용자 적용 → 실제 분석 실행을 확인한다. 멀티모달 검사에는 실제 공급자 호출이 발생하며 등록 모델의 검사 결과가 이미지 입력 가능 여부에 영향을 준다. 키는 모든 API/worker에 동일하게 제공하고 DB와 함께 복구 가능한 별도 비밀 저장소에 보관한다. 자세한 내용은 [AI 운영](../../operations/ai-agent.md)을 참고한다.

## 내부망 AI 모델 주소가 거부될 때

HTTP도 지원하지만 내부망 목적지는 서버에서 명시적으로 허용해야 한다. 예를 들어 UI 주소가 `http://192.168.10.20:8000/v1`이면 API와 워커 실행 환경에 다음 값을 설정하고 프로세스를 재시작한다.

```bash
export PRISM_AI_ALLOWED_HOSTS=192.168.10.20
```

단일 호스트는 `PRISM_AI_ALLOWED_HOSTS=aaa.com`처럼 사용할 수 있다. 여러 호스트는 `aaa.com,bbb.com` 또는 JSON 배열 `["aaa.com","bbb.com"]`을 사용한다. 셸에서 JSON 배열을 입력할 때 붙이는 바깥 따옴표는 셸 문법이며, 값 자체에 필수인 문자가 아니다. 배포 도구가 JSON 문자열로 감싸거나 바깥 따옴표를 값에 포함해 전달한 경우도 처리한다.

호스트 이름을 사용하는 경우에는 IP 대신 입력한 이름을 등록한다. 예: `http://llm.internal:8000/v1` → `["llm.internal"]`. 허용 목록에는 프로토콜·포트·경로를 넣지 않는다.

Helm 설치는 기존 values의 `runtime`에 다음을 추가하고 기존 설치 절차로 upgrade한다. 공통 ConfigMap을 API·워커가 함께 사용하고 설정 체크섬 변경으로 Pod가 갱신된다.

```yaml
runtime:
  aiAllowedHosts:
    - llm.internal
    - 192.168.10.20
```

허용 목록은 네트워크 연결을 생성하지 않는다. API·워커에서 해당 호스트를 해석하고 포트에 접속할 수 있어야 한다. Pod의 `localhost`는 사용자 PC나 모델 서버를 뜻하지 않는다. 모델 조회는 기본 주소 뒤 `/models`를 호출하므로 제공자의 경로(일반적으로 `/v1`)를 확인한다. 주소 차단, DNS 실패, 연결 실패, 인증 거부, 모델 목록 경로 없음은 UI에서 구분해서 안내한다. 제공자의 응답 본문과 토큰은 오류 안내에 포함하지 않는다.

## 모델 목록 조회 후 등록이 실패할 때

모델 목록 조회는 입력한 토큰을 일시적으로 전송하지만 저장하지 않는다. 최종 등록은 토큰을 암호화하므로 API·워커에 유효한 **동일한** `PRISM_AI_ENCRYPTION_KEY`가 필요하다. 키가 없거나 형식이 잘못되면 토큰 저장은 불가능하다. 설정 UI는 이 상태를 미리 표시하고 토큰을 포함한 등록을 비활성화한다. 토큰이 필요 없는 모델은 이 키 없이 등록할 수 있다.

위 Fernet 생성 명령으로 키를 한 번 생성하고 배포 Secret에 보관한 뒤 API·워커를 재시작한다. 앱을 재시작할 때마다 키를 새로 생성하면 기존 토큰을 읽지 못한다. 기존 키가 바뀐 경우 원래 키를 복원하거나 올바른 키를 배포한 후 각 모델의 토큰을 다시 등록한다. UI 안내가 정상이어도 등록이 실패하면 등록 API의 상태 코드·오류 코드를 확인한다. 모델 목록 조회 성공만으로 저장소·등록 권한이 정상임을 보장하지 않는다.
