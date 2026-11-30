# 예약 보고서 메일 설정

[English](smtp.md) · 한국어

[설치 목차](../README.ko.md) · [선택 기능](../05-options.ko.md)

SMTP 서버를 연결한 뒤 시험용 수신자로 대시보드 캡처와 발송 이력을 확인합니다.

## 예약 보고서와 SMTP

1. 별도 Fernet 키를 `PRISM_SMTP_ENCRYPTION_KEY`로 모든 API/worker에 주입한다.
2. 관리자 **SMTP·보고서 운영**에서 SMTP host, 587 STARTTLS 또는 465 TLS, 발신 주소·인증 정보를 저장한다.
3. 저장된 연결 확인으로 TLS/인증을 검사한다. 이 검사는 메일을 보내지 않는다.
4. SPF/DKIM/DMARC, 발신자 허용 정책, egress 포트, 공급자 발송 한도를 설정한다.
5. 사용자가 **내 보고서 예약**에서 수신자·대시보드·시간대를 설정하고 승인된 시험 수신 주소로 발송을 확인한다.

표준 이미지에 Chromium·한글 글꼴이 포함된다. 소스 실행은 Chromium/글꼴을 별도 설치하고 필요한 경우 `PRISM_CHROMIUM_PATH`를 설정한다. 클러스터 dispatcher와 batch worker가 예약/발송을 처리하고 로컬 설치는 앱의 local scheduler를 사용하므로 별도 Airflow를 설치하지 않는다. 보고서는 저장된 대시보드를 PNG로 캡처해 첨부하며 소유자의 현재 접근 권한으로 읽는다. HTML·외부 URL을 임의로 브라우저 네트워크에서 불러오는 렌더러가 아니므로 보고서 이미지는 앱에 업로드한다.

소스 실행에서 필요한 준비 예시(Debian/Ubuntu)는 다음과 같다. 앱의 Python 의존성 설치도 완료되어 있어야 한다.

```bash
sudo apt-get update
sudo apt-get install -y chromium fonts-noto-core fonts-noto-cjk tzdata
npm --prefix frontend ci
npm --prefix frontend run build
export PRISM_STATIC_DIR="$PWD/frontend/dist"
export PRISM_CHROMIUM_PATH=/usr/bin/chromium
```

`PRISM_SMTP_ENCRYPTION_KEY`와 SMTP 비밀번호를 로그나 values에 넣지 않는다. SMTP TLS는 시스템 CA를 검증한다. plaintext는 기본 거부되며 `PRISM_SMTP_ALLOW_PLAINTEXT=1`을 명시한 테스트 환경에서만 선택적으로 사용할 수 있다. 이 변수, `PRISM_CHROMIUM_PATH`, 암호화 키에는 전용 Helm values 필드가 없으며 공통 runtime Secret/배포 환경으로 전달한다. SMTP 연결 검사는 인증까지 확인하고 실제 수신·첨부파일·시간대 검증은 별도 시험 발송으로 수행한다. SMTP 전송 중 장애가 나면 중복 발송을 피하기 위해 자동 재발송하지 않는 경우가 있다. [보고서 운영](../../operations/retention-reporting.md)에 상태별 대응이 있다.
