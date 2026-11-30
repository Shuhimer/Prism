# 선택 기능 설정하기

[English](05-options.md) · 한국어

[설치 목차](README.ko.md) · [전체 기능 설치 순서](08-full-service.ko.md)

필요한 기능부터 연결하세요. Kubernetes에서는 비밀 값을 `runtime.existingSecret`에 저장해 API·워커·dispatcher가 동일한 값을 사용하게 합니다. Secret을 바꾼 뒤 프로세스를 재시작합니다.

## 모델·전처리·보고서

| 기능 | 준비물 | 설정 가이드 |
| --- | --- | --- |
| 데이터 원본 연결 | 읽기 계정, 필요한 드라이버, 공통 `PRISM_CONNECTOR_ENCRYPTION_KEY` | [데이터 연결](04-connectors.ko.md) |
| 개인·공용 AI 모델 | OpenAI 호환 API, 토큰 저장 시 `PRISM_AI_ENCRYPTION_KEY` | [AI 모델 서버 연결](reference/ai-provider.ko.md) |
| 사용자 Python 코드 실행 | 별도 실행기 이미지, 팀 서비스는 RWX PVC와 NetworkPolicy 지원 CNI | [Python 실행기 설정](reference/python-executor.ko.md) |
| 예약 보고서 메일 | SMTP 서버·발신 계정, Chromium·글꼴, `PRISM_SMTP_ENCRYPTION_KEY` | [예약 메일 설정](reference/smtp.ko.md) |

파일 업로드, 시각화, 통계 분석과 GUI 전처리는 기본 설치에서 사용할 수 있습니다. SQL 예약 갱신은 개인용의 로컬 스케줄러 또는 팀 서비스의 dispatcher·배치 워커가 처리합니다.

<a id="내부망-ai-모델-주소가-거부될-때"></a>
<a id="모델-목록-조회-후-등록이-실패할-때"></a>

AI 설정에서 오류가 발생하면 연결 또는 토큰 저장 단계에 맞는 항목을 확인하세요. [내부망 모델 주소 허용](reference/ai-provider.ko.md#내부망-ai-모델-주소가-거부될-때) · [모델 조회 후 등록 실패](reference/ai-provider.ko.md#모델-목록-조회-후-등록이-실패할-때)

## 직접 업로드, 언어와 시간대

S3 직접 업로드는 `runtime.directUploadEnabled: true`로 켠다. 브라우저에서 접근 가능한 `runtime.s3PublicEndpoint`, private 버킷, 정확한 서비스 origin의 PUT CORS와 서명 URL 동작을 확인한다. 서버 내부 endpoint만 열어 놓으면 브라우저 업로드는 실패한다. 기본 업로드 한도는 5 GiB이며 API·프록시·스토리지 timeout/제한을 함께 조정한다.

`runtime.defaultLanguage: system`, `runtime.defaultTimezone: system`이 기본이다. 관리자의 전체 설정과 사용자의 개인 설정을 사용할 수 있다. 명시적 서버 기본값 예는 `ko`, `Asia/Seoul`이다. UI의 system 선택은 클라이언트 시스템 설정을 따른다. Kubernetes CronJob의 실행 시간대와 사용자의 보고서 시간대는 별개의 설정이다. 번역 누락은 영어 fallback을 사용한다. [다국어 설정](../product/localization.ko.md)을 참고한다.

## 자동 확장

```bash
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server
helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install metrics-server metrics-server/metrics-server --version 3.14.0 \
  -n kube-system --wait
helm upgrade --install keda kedacore/keda --version 2.21.0 \
  -n keda --create-namespace --wait
```

관리형 클러스터에 Metrics Server가 있으면 중복 설치하지 않는다. 정상적인 kubelet 인증서 신뢰 구성을 사용한다. 설치 후 `kubectl top nodes`로 확인하고 `api.hpa.enabled: true`, `keda.enabled: true`로 앱을 재배포한다. KEDA가 RabbitMQ 주소/자격증명에 접근 가능한지 확인한다. worker 최대 개수, DB 연결 예산, 노드 autoscaler 용량은 별도로 맞춘다. HPA/KEDA는 노드를 직접 생성하지 않는다.

## 개별 산점도 렌더링 한도

`PRISM_CHART_MAX_FULL_POINTS`는 산점도·버블의 개별 점 전송 상한이며 기본 200000이다. Helm에서는 `runtime.chartMaxFullPoints`로 지정한다. 전체 표시 모드는 한도 초과 시 표본으로 바꾸지 않고 오류를 반환한다. 브라우저·API·작업 결과 저장소 메모리를 고려해 설정한다. 전체 대용량 분포는 2D 밀도 차트로 집계할 수 있다.
