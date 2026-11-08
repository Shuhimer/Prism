C07-D03 — BI UI/UX 계약

ACF 입력은 Order column(고유 numeric/typed time), Measurement 하나, Maximum lag(default40, cap1000 및 N−1 이하)로 제한합니다. lag 단위는 “관측 간격”이며 calendar cadence가 있으면 월/일 등 실제 맥락을 같이 보입니다. lag0=1과 white-noise 근사 개별-lag band는 축·tooltip/접힌 lag표에서 확인 가능해야 합니다. Lag bar는 원래 관측 시점이 아니므로 클릭·brush predicate를 만들지 않습니다. 전체 dashboard filter에는 반응하되, 선택 도구는 활성화하지 않습니다. 상수·중복/불규칙/결측 관측은 preflight에서 원인과 원본 정렬·집계/결측 처리 복구를 안내합니다. 조용한 보간이나 간격 압축은 금지합니다.

Classical decomposition은 Order/Measurement, Observations per cycle(period≥2), additive/multiplicative만 노출합니다. “일수”로 주기를 부르지 않으며 일별 grid일 때만 day 맥락을 제공합니다. 최소2cycle은 유효성 조건, 3cycle 미만은 약한 정보 경고로 구분합니다. 원본/유효/선택 N과 최신 연속창 시작·끝, cadence·period·model을 실행 전후 및 saved/public receipt에 보존합니다. Centered moving-average가 미래 관측도 사용하는 회고적 분해이며 STL/forecast가 아니라는 점을 짧게 설명합니다. trend/residual 양끝 null을0이나 보간선으로 채우지 않고 성분표에서 접근 가능하게 합니다. 작은 위젯은 component plot/지표 우선, 자세한 grid/cohort 맥락은 한 접근 가능한 disclosure로 제한합니다.
