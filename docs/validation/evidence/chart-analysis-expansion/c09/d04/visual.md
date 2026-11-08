C09-D04 · 탐색적 데이터 분석·시각적 추론

Compute/mining의 x=source, group=target, optional y=weight를 지지합니다. UX의 target=y/new weight는 기존 numeric-Y와 새 필드 비용을 늘리므로 역할 표시명만 Source/Target/Weight로 바꾸는 편이 낫습니다. 같은 열을 두 endpoint로 쓰는 self-loop는 유효합니다. NULL/Inf endpoint 및 missing/negative/nonfinite weight는 명시 오류로 제안하며, weight=0인 관계는 삭제하지 않습니다. 모든 행을 보존하는 만큼 valid=source/excluded=0 receipt를 유지합니다.

차단 시험은 (1) numeric 1 vs string '1', bool true vs string 'true', Decimal/HUGEINT 정확 키와 양쪽 역할 dtype 혼합에서 노드가 잘못 합쳐지지 않는가, (2) A→B/B→A/A→A/zero-weight를 모두 실제 그림·표에 남기고 duplicate edge 선택이 원행 수와 일치하는가, (3) 정확히100/1000 경계와 초과 오류, overflow weighted sum의 text/status가 JSON-safe한가입니다. 양쪽이 numeric이면 native 숫자 의미의 1/1.0은 공유하되 role별 원래 predicate key는 보존해야 합니다. Grouped VARCHAR UNION은 거부합니다.

Bootstrap 필드명은 compute/inference의 h.bootstrap_method로 양보합니다. N 최소2는 추론 관점에 동의하며 N1을 성공 CI로 표시하지 않습니다. Parent F를 보존하는 request-local ContextVar는 동시 family 격리 시험이 필요합니다. Budget은 child 실행 전 실제 F로 산정하고 exact 초과를 몰래 sample로 바꾸지 않아야 합니다. 동일 seed·cohort에서 level 증가 시 interval nesting, basic support 바깥 bound, ±extreme mean/interval 직렬화, constant interval, 낮은 tail resolution 경고를 과학적 수용 조건으로 둡니다.
