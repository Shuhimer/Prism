C02-D03 — 고전통계·추론·연구설계 계약

McNemar의 positive_category는 빈 문자열 기본값의 opaque token string으로 합의합니다. 서버가 실제 완전쌍 상태에서 발행하며 UI는 해석하지 않고 선택·전달합니다. token은 canonical JSON [kind,value]로, string은 원문, boolean은 "true"/"false", number는 정밀도를 보존한 유한 Decimal의 canonical 문자열입니다. 예: ["number","9007199254740993"]. JSON 숫자로 HUGEINT를 운반하지 않습니다. 수치 1·1.0은 같은 숫자 상태이고 문자열 "1"은 별도입니다.

preflight 반환은 기존 valid/errors/warnings/valid_rows에 category_levels:[{token,label,type}]를 추가합니다. 정확히 두 상태의 발견은 positive 미선택 상태에서도 수행하고, levels를 반환하되 valid=false·선택 오류를 제공합니다. 잘못된 token도 실제 수준과 대조해 거절합니다. 두 역할열은 features[0]=before/features[1]=after입니다. 코드 체계를 자동 매핑하지 않으며, 같은 대상·같은 상태 코딩이라는 가정을 명시합니다. 한쪽 상수열은 허용합니다.

mcnemar.py 인터페이스는 validate_roles(request,columns)->features, run_sql(connection,source_sql,request,profile)->표준분석결과, run_frame(frame,request)->동일결과, preflight(connection,source_sql,request,profile)->위응답입니다. SQL은 완전쌍에서 각 열의 최대 3개 distinct native값을 별도로 발견한 후 typed union을 만들고, 전체 2×2빈도를 전수집계합니다. 서로 다른 숫자열을 SQL UNION의 DOUBLE로 강제변환하면 안 됩니다.

a=negative→negative,b=negative→positive,c=positive→negative,d=positive→positive; Δ=(b−c)/N, exact binomtest(b,b+c,.5,two-sided), b+c=0이면 p=1입니다. 이 결과는 동등성 증명이 아닙니다. CI·자동 state recoding은 미룹니다. auto/exact만 허용하고 sample/latest/tuning/persist를 거절합니다.

Dumbbell은 x를 범주축으로만, y/secondary_y를 동일 완전쌍의 mean으로 계산합니다. 범주당 common N과 B−A를 공개하며 최대 200범주, 추론 CI 없이 제공합니다.
