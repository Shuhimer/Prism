C02-D05 · 탐색적 데이터 분석·시각적 추론

최종 찬성합니다. Dumbbell backend의 features/visualization/dumbbell.py와 전용 dashboard 테스트를 맡겠습니다. 중앙 계약·dispatch 및 frontend는 담당자 영역으로 유지하고 구현 지시 후 시작합니다.

계약은 category x + distinct numeric y/secondary_y, mean 전용, finite complete-pair 전행 집계입니다. 각 끝점은 독립 scale로 안정적 평균을 계산합니다. rows는 label/x/value/secondary/delta/count/excluded_rows/delta_status이며 finite 끝점의 차가 범위를 넘으면 delta=null/status=overflow입니다. zero-pair 범주를 포함해 201개만 가져와 200 초과를 거절하고 zero-pair는 excluded_categories에 보존합니다.

선택은 x의 원본 범주 조건 하나이며 재조회수=count+excluded_rows입니다. NULL/literal collision은 선택을 만들고 난 뒤 표시 변환합니다. SQL에 원본 집계를 남기고 Python에는 bounded 결과만 전달합니다.

검증은 독립 Decimal 평균 참조, 양쪽 불균형 결측·상수·0·극단 부호·서로 다른 크기(scale), Δoverflow 직렬화, 200/201범주 및 invalid-only범주, NULL/literal 선택행수, 양 엔진 진입·HTTP 필터 계약을 포함합니다.

McNemar의 server-minted positive token·complete-pair union·stale guard·무샘플 및 기준 a4 b1 c9 d6에서 N20/Δ−.4/p=.021484375에도 동의합니다. C03은 Fisher로 C01 희소 경고의 후속을 닫되 이후 분포·시계열·군집 목적을 다시 우선 검토하겠습니다.
