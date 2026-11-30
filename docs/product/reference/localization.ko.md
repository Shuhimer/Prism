# 언어와 시간대의 배포 기본값·번역 관리

[English](localization.md) · 한국어

[화면 언어와 시간대 설정](../localization.ko.md)

## 새 워크스페이스의 기본값

Helm `runtime.defaultLanguage`, `runtime.defaultTimezone`(환경 변수
`PRISM_DEFAULT_LANGUAGE`, `PRISM_DEFAULT_TIMEZONE`)의 기본값은 `system`이다.
환경 변수는 새 워크스페이스의 초기값이며 이미 저장한 정책을 덮어쓰지 않는다.
배포 시 기존 migrate 작업에 `localization-v1` 확장 마이그레이션이 포함된다.

`frontend/src/locales/*.json`은 정적 번역 사전이며 언어별로 지연 로드한다.
선택한 언어의 번역이 없으면 공통 영어 사전으로 대체한다. 영어 사전은 기본 번들에 포함한다.
아랍어는 UI 방향을 RTL로, 차트/캔버스/코드의 좌표 방향은 LTR로 유지한다.
Docker에는 IANA 시간대 데이터(tzdata), CJK 및 Noto 기본 폰트와 보고서용 번역 사전을 포함한다.

문구 추출: `node scripts/extract-i18n.mjs`,
`python tools/localization/extract_backend.py`.
개발용 오프라인 번역 생성: `tools/localization/generate_catalogs.py --model PATH`.
M2M100 418M 모델(MIT), CTranslate2 int8 변환본
[gn64/M2M100_418M_CTranslate2](https://huggingface.co/gn64/M2M100_418M_CTranslate2)을 사용했다.
모델 및 번역 엔진은 서비스의 런타임 의존성이 아니다. 사용자 데이터는 번역 서비스로
전송하지 않는다. 핵심 용어 보정은 `tools/localization/core_translations.py`에 둔다.
긴 도움말과 오류 메시지는 기계 번역을 포함하므로 각 언어 원어민의 추가 문구 검수가 권장된다.

번역 검증은 `node scripts/check-locales.mjs`로 실행한다. UI 키 누락, 12개 사전의
키 일치, 치환 자리 보존, 영어 기본 사전에 남은 한국어를 검사한다. 영어 용어를
보정한 뒤에는 생성 도구의 `--refresh-reviewed`로 다른 언어의 해당 문구만 다시 생성한다.
브라우저 검증은 폐기 가능한 로컬 워크스페이스에서
`python scripts/localization-qa.py --url http://127.0.0.1:PORT`로 실행한다.
이 스크립트는 테스트 데이터셋을 등록하고 프로필을 변경하므로 운영 서비스에 실행하지 않는다.

## 검증 범위

프로필·관리자 정책·설정 충돌·워크스페이스 격리·환경 변수 초기화·영어 fallback을
단위/API 테스트로 검증했다. 실제 PostgreSQL과 두 API 인스턴스에서는 설정 공유,
동시 수정의 revision 충돌, 기존 스키마 업그레이드를 확인했다. 브라우저 검증은
12개 언어의 즉시 전환, 시스템 시간대 감지, 모바일 설정창, RTL, 차트 초안과 원본
데이터 이름 유지, 언어 파일 다운로드 실패 시 영어 표시를 포함한다.
보고서 캡처는 선택한 언어와 시간대 적용을 기다린 뒤 수행하며, 예약 저장 후
프로필을 바꾸어도 저장된 예약 기준을 유지하는 회귀 테스트를 포함한다.
