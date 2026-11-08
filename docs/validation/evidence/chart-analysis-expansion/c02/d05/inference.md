C02-D05 — 고전통계·추론·연구설계 최종 찬성

C02 dumbbell + McNemar를 승인합니다. 새 대응 이진 설계의 확장 가치를 인정하며 Fisher는 후속 후보로 보존합니다. 이후 사이클에는 수치 추론·시계열·혼합모형을 함께 비교하겠습니다.

dumbbell은 동일 완전쌍의 평균 endpoint, common N·제외수·B−A, 범주 선택, 최대 200범주를 제공하며 endpoint를 별도로 정규화해 overflow를 방지합니다. 표현 불가능한 delta만 null+status로 표시합니다.

McNemar는 같은 대상·같은 코딩, features=[before,after], 완전쌍의 typed union 정확히 두 상태, 실제 positive token membership을 고정합니다. signed zero=0이며 문자열/숫자/boolean은 구별합니다. auto/exact 전수만 허용하고 sample/latest/tuning/persist를 거절합니다. exact 양측 binomial, discordants=0→p=1이며 동등성은 주장하지 않습니다.

담당 구현은 backend/app/features/analytics/mcnemar.py 및 backend/tests/analytics/test_expansion_mcnemar.py입니다. API는 validate_roles(request,columns), run_sql(connection,source_sql,request,profile), run_frame(frame,request), preflight(connection,source_sql,request,profile)입니다. positive_category:str=""는 서버발행 canonical JSON[kind,value] token이고 숫자는 정밀 Decimal 문자열입니다. preflight는 valid/errors/warnings/valid_rows/category_levels[{token,label,type}]를 반환하며 미선택 때도 실제 levels를 반환합니다. 중앙 schema/hooks·UI는 각 담당자와 맞춥니다.

차단 검증: a4,b1,c9,d6→N20,Δ−.4,p=.021484375; column/positive 반전 불변성, 한쪽 상수·완전일치, typed precision·결측·stale token, SQL/frame parity 및 >100k 전수집계. 다섯 D05 완료 후 구현 지시를 기다립니다.
