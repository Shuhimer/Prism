# 25 보고·내보내기 전체 반복 점검

기존 검토 회차를 계승하지 않는다. 최대50회, 각 회차마다 실제 데이터/파일·보고 레이아웃·PNG/PDF·오류/취소/경합·형식 경계·권한 경로·소스/문서를 함께 재검토한다. 개선하면 카운터0, 전체 범위3회 연속 무개선이면 종료한다. 테스트 준비·선택자·같은 회차 재실행을 별도 라운드로 세지 않는다.

| 회차 | 전체 검토와 추가 증거 | 개선 | 연속 무개선 |
| --- | --- | --- | --- |
| 1 | 실제2400행9위젯,9객체 설정JSON·CSV/JSON/Parquet/XLSX의2400행, 실제PDF/라이트·다크·모바일/읽기보기 무저장, 전체canvas/취소/이미지/필터/100객체 경계. 차트 요청을 보류하고 native print 호출 시점 관찰,1,048,576행 실제 업로드·XLSX422, PNG 대기 중 Canvas→Reading 변경 | 로딩9개가 있는데 직접 인쇄 실행. UI는 Excel 행 한도를 몰라 서버422 뒤에도 준비됐다는 안내. 보기 변경에도 다른 배치PNG가 다운로드됨. PDF 준비 대기/오류 차단, 알려진 행 한도 비활성/이유, 정확한 다운로드 요청 안내·원본 이름 표시, 보기 변경 취소/정리/재시도·공유 export 잠금 추가 | 0 |
| 2 | 위 전체 범위 새 API/브라우저/다운로드/9위젯·원문 row count 재실행. 위젯503에서 print0·Retry 후 print1, 보류 요청 완료 뒤 print0busy, 읽기 전환 PNG0·복구 PNG1 및 style/lock 정리. 6개 준비 계약/공통dashboard·export 계약 | 취소/오류 안내의 녹색 성공 체크를 warning으로, 준비·요청은 info로 구분. 폰트/다음 프레임 이후 마지막 준비 상태도 재확인 | 0 |
| 3 | 위 전체 범위+XLSX 두 엔진 작은 실제 Parquet→API→openpyxl 검토. 수정 전 최초10계약 중8실패·2통과, sub-ms2실패.32767/32768자·행/열·XML 제어문자·formula문자열·정밀 숫자/시각·중단 파일 정리. 열 한도의 UI는 명시적 합성 메타데이터로 검증 | 큰정수·Decimal 반올림, 시간대 시각 오류, sub-ms 반올림, 긴 셀의 조용한 잘림, 열 한도 누락 수정. 중복 writer를 공유 streaming helper로 통합; 원문 text·ISO 보존, 형식 오류422/임시XML 정리. frontend의 행·열 guard 분리. 신규16+기존46계약 통과 | 0 |
| 4 | 위 전체 범위 새 fixture로 재검토: 실제4형식2400행·설정9객체·PDF·정확한 source label, delayed print/503 Retry, PNG layout cancel/recovery·뷰전환 무저장·2테마/390px, 양 엔진XLSX16·export5·dashboard29 계약, 현재 소스/문서 확인 | 없음 | 1 |
| 5 | 위 전체 범위 최종 Node22 production 웹 빌드·새 fixture로 재검토. 인쇄/PNG에 이전 초안/로딩/오류가 섞이지 않음, 원문 파일 row count/문자·값 보존, metadata sheet guard·취소 뒤 반복내보내기·모바일/문서 재확인 | 없음 | 2 |
| 6 | 위 전체 범위 최종 production 빌드·새 API로 재검토. 실제 2400행4형식·PDF의 준비/오류/Retry·PNG 취소/복구·원본명·읽기 무저장·두 테마/390px 및 합성 열 한도 UI, XLSX16/export5/frontend29 재실행. 캡처 개별 검수·현재 소스/문서 확인 | 없음 | 3 → 종료 |

## 실제 증거와 재현

`PRISM_REVIEW_STATIC_DIR=/absolute/built/frontend .venv/bin/python tools/audit36_visual_round.py --domain 25 --round N --output /tmp/report-rN`을 사용한다. `audit36_report_browser.py`는 실제 다운로드를 다시 읽어 행 수를 확인하고 CDP PDF도 생성한다. native print만 함수 recorder로 대체해 호출 당시 busy/오류를 기록한다. `audit36_export_edges.py`는 보고 Canvas에서 동일 필터를 유지한 채 Reading만 바꿔 PNG 취소/복구를 검증한다. backend `test_xlsx_contract.py`16개는 양 엔진·실제 작은 Parquet/파일 왕복이며16385열만 합성 metadata 사전 차단이다. 대형16385열 ingest를 했다는 의미가 아니다. 실제102개JWT/다중API·worker·GPU/공유/복원 검사는 상위 통합 결과에 별도 기록한다.

인쇄 recorder의 초기 설치문 `page.evaluate('window.print=()=>…')`는 반환된 함수를 Playwright가 자동 호출해 준비 실패를 만들었다. 실제 앱 호출과 구분해 outer function 설치로 수정하고, 고정된 구버전 빌드에서 직접 인쇄의 실제 조기 호출을 다시 확인했다. 원래 failure는 회차로 더하지 않았다. 신규 fixture는 모든 대기 chart 요청을 보류해 첫 요청 취소로 인한 오판도 막는다. 이 준비 오류를 제품 결함/추가 회차로 집계하지 않는다.

![개선 전: 실제 버튼을 누르면 로딩 중 인쇄](../images/audit36-report-export/01-before-print-loading.png)
![개선 전: XLSX422인데 준비 완료 안내](../images/audit36-report-export/01-before-excel-ready.png)
![개선 후: 위젯 오류 차단·warning 안내](../images/audit36-report-export/02-print-error-warning.png)
![16385열 합성 메타데이터에서 사전 비활성·원본명 표시](../images/audit36-report-export/03-excel-column-limit.png)
![배치 변경 취소 후 스타일 복원](../images/audit36-report-export/04-png-cancel-warning.png)
[실제로 내려받은 9객체 PNG](../images/audit36-report-export/04-dashboard.png)

실제 외부 수신자의 파일 열기·운영메일 전송, 유료/사내 모델 및1억행 export 부하는 이 검토로 인수하지 않는다. 표는 현재 가상 조회 영역을 캡처하며 전체 데이터는 파일로 내보낸다. native 인쇄는 브라우저 프린터/PDF 설정에 따라 페이지 구성이 달라질 수 있다.

**종료:** 총6회, 마지막4·5·6회 연속 전체 범위 무개선. 코드/테스트/캡처를 따로 회차로 더하지 않았다. 최종 통합 백엔드2075/프런트281/실제cluster102 결과는 [통합 장부](feature-audit-progress.md)에 기록한다.
