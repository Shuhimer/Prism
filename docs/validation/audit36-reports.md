# 기능별 독립 재점검: 33 보고서 예약·SMTP — 6라운드 종료

최대50라운드, 영역 전체(정상/경계/실패/취소/중복/권한/설정·UI/문서)를 매 라운드 함께 검토하고 3연속 무개선일 때 종료한다. 설정 UI의 schedule/SMTP 응답은 로컬 인터셉트 fixture다. 실제 SMTP 전달·캡처는 백엔드 테스트 및 상위의 STARTTLS sink 통합 검증과 구분한다. 실제 외부 수신자에게 메일을 보내지 않는다.

| 라운드 | 전체 검토/증거 | 개선·결과 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 예약·SMTP 필드/권한/시간대/인증정보·발송 이력/주기/이전·실패/동시성·모바일/문서 | 설정 닫기/탭·New/Edit 초안 손실, 조회 오류 복구, 겹치는 이력 poll, 소유권 이전 중복·변경된 수신자 동의 경계 개선. SettingsDraft 등록/동일 탭 확인창/Retry/단일 poll/이전 잠금 및 동의 reset. UI 통과,9건 통과·브라우저 캡처3건 opt-in 제외 | 0 |
| 2 | 전체 계약 재검토. 실제 설정 초안 유지/버리기, 저장 이중 클릭, 언어/시간대·수신자/비밀번호 비노출·수신 동의/paused 이전, 권한/불확실 전송/retention 테스트 | 새 개선 없음. UI 소유권 이전·설정·390px 통과. 상위 STARTTLS/PNG/5분 주기 실제 sink 테스트1건307.49초 통과 로그를 전달 근거로 참조 | 1 |
| 3 | 전체 범위 재검토 중 SMTP 호스트·포트·보안·계정 수정의 저장 비밀번호 재사용 검토 | 다른 목적지에 저장 비밀번호를 자동 재사용하지 않도록 서버/API 차단·UI 재입력 안내. 같은 identity의 sender/timeout 변경은 유지, 명시적 새 비밀번호 또는 API 빈 문자열 해제 허용. 보안 회귀5건 추가,14건 통과·opt-in3건 제외. 오류 Retry로 초안을 덮어쓰는 경계도 확인창으로 보호. R3 실제 설정 UI 통과 | 0 |

| 4 | 전체 권한/필드·주기·시간대·비밀번호 pinning·실패/중복/이전·UI/문서 재검토. SMTP409 이후 Retry→편집 유지로 비밀번호/호스트 보존, 재저장 및 수신 동의·paused 이전 이중 제출 | 새 개선 없음. 실제 UI,보고서/AI 보고서17건 통과·opt-in3건 제외 | 1 |
| 5 | 전체 범위 재검토. 간격0의 사전 차단→최소5분 저장·한국 시간대·10초 지연 이력 요청1개만 유지·소유권 이전·새 탭/초안·모바일 | 새 개선 없음. 실제 UI 통과, 같은 소스 R4 전체 회귀 근거 재검토 | 2 |
| 6 | 전체 범위 최종 재검토. 미국 시간대·다크/390px·최소 간격·이력 지연/Abort·409/Retry/초안·수신 동의/이전·인증정보 및 문서 | 새 개선 없음. 실제 UI 및 보고서/AI 보고서17건 재통과·opt-in3건 제외. 최종 TypeScript/사설 build 통과 | 3 |

R5 첫 fixture는 Retry로 중단된 초기 poll도 요청 수에 포함해2건으로 세었다. 초기 조회·Retry 완료 후 지연 주입을 시작해 실행 중 poll만 검사하도록 고쳤다. 이 중간 자동화 오류는 제품 개선으로 세지 않았다.

## 재현

```bash
./frontend/node_modules/.bin/vite build frontend --outDir /tmp/audit36-ai-dist
PRISM_REVIEW_STATIC_DIR=/tmp/audit36-ai-dist .venv/bin/python tools/audit36_reports_browser.py --round 2 --rows 20 --output /tmp/audit36-reports/r2
POLARS_MAX_THREADS=2 OPENBLAS_NUM_THREADS=1 .venv/bin/python -m pytest backend/tests/dashboard/test_report_delivery.py -q
```

실제 캡처 opt-in 테스트는 PRISM_RUN_BROWSER_TESTS=1 및 설치된 Chromium/정적 빌드가 필요하다. 위 기본 테스트의 skip을 성공으로 세지 않는다. 상위 실제 STARTTLS·PNG·스케줄 테스트는 `/tmp/audit36-smtp-real.log`의1건이며 SMTP 수신함 최종 도착이나 실제 외부 메일 제공자의 승인 검증을 뜻하지 않는다.


R4·R5·R6의 영역 전체 연속 무개선3회로 종료한다. 화면은 실제 Chromium으로 캡처하고 열어 본 것만 보관했다.

![소유권 이전](../images/audit36-reports/03-ownership-transfer.png)
![최종 다크 모바일](../images/audit36-reports/04-smtp-dark-mobile.png)
