# R1 · product · 성과 중심 BI 제품 PM

**판단:** `4fc7183`은 반복 보고의 기반까지 갖춘 분석 워크스페이스다. 기능 개수보다 “오늘 업무에 써도 되는 숫자를, 같은 조건으로, 제시간에 전달하는가”를 다음 제품 기준으로 삼는다. 실제 사용률·고객 업무·지원 문의 자료는 없으므로 시장 적합성과 투자 효과는 **미검증**이다.

**확인됨 — 과거 공백의 해소.** `docs/bi-product-review.md`의 예약 갱신·안정 논리 ID 부재는 현재 사실이 아니다. `backend/app/managed_sources.py`의 `create`, `submit_refresh`, `tick`과 `frontend/src/ManagedSourcePanel.tsx`는 수동/예약 전체 갱신, 동일 ID, 실패 이력과 재시도를 제공한다. `backend/tests/data/test_managed_sources.py`는 이전 스냅샷 보존, 스키마 변경 승격 거부, 분석 입력 고정까지 검사한다. 보고 구독 역시 `backend/app/report_delivery.py`의 `Schedule`, `tick`, `run`과 `frontend/src/ReportSettings.tsx`로 구현되어 있다. 시간대·언어·SMTP·발송 이력·불확실한 발송의 자동 재전송 방지가 있다. 보고 구독을 처음부터 만들자는 제안은 폐기한다.

**확인됨 — 연결되지 않은 업무 계약.** 발송 예약은 시각 기준이며 `Schedule`에 성공 갱신 의존성이나 최대 허용 데이터 나이 조건이 없다. `run`은 마지막 성공 데이터를 사용하는 안내를 붙여 전송한다. `backend/app/report_capture.py:capture`는 데이터 버전을 고정하지만 반환 freshness는 상태와 마지막 성공 시각이다. “갱신 성공 후 발송”과 “마감 이전 데이터면 보류”는 별도 제품 기능이다. 원본 시점은 managed source에서 unknown일 수 있으므로 마지막 성공 시각을 원본 최신성으로 판매할 수 없다.

**확인됨 / 추론.** `frontend/src/Dashboard.tsx:Dashboard`의 연동 선택은 컴포넌트 상태이고 보드 전환 시 초기화한다. `frontend/src/types.ts:Board`에도 저장된 소비자 조회조건 계약이 없다. 차트별 영구 필터와 별개로, 매주 같은 조건을 재사용하고 동료에게 전달하는 저장 뷰가 부족하다는 **추론**이다. 조직 공통 KPI 정의·승인·버전 계약은 이번 실사 범위에서 발견하지 못했으며 전수 부재는 단정하지 않는다.

**검증:** 이번에 managed-source 핵심 계약 5개를 실제 실행하여 **5 passed, 5 deselected**를 확인했다. 두 파일 전체 실행은 HTTP 통합 구간에서 진행이 멈춰 종료했으므로 보고 발송 전체 통과로 주장하지 않는다. SMTP·브라우저 캡처 테스트는 소스를 확인했으며 이번에 완료하지 못했다. 다음 라운드에서는 한 업무의 갱신→검토→발송 완료율, 조건 복원 성공률, 숫자 대조 시간을 제안 지표로 평가하겠다. 현재 측정값은 없다.
