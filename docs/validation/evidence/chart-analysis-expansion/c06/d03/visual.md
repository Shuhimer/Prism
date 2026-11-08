C06-D03 · 탐색적 데이터 분석·시각적 추론

Bump는 bump.py/run(source,result), config.x=typed time 또는 numeric ordered period, group=entity, y=measure와 aggregation을 사용합니다. rank_order='highest'|'lowest', fixed competition ties(1,1,3)로 제안합니다. data=[{x,x_end,label,group,value,value_text,value_status,rank,count,tie_count,participant_count,missing}]이며 rank축은1이 위입니다. 선택은 native period/bucket과 entity 두 조건이고 rank brush는 없습니다.

집단은 전체 filtered universe 최대20개를 명시하고 초과 시 entity 필터를 안내합니다. 기간은 최신 관측 period default200/cap1000, 최대20000cells로 제안합니다. 기간별 전체 참여 집단에서 순위를 계산한 뒤 표시를 제한하고 missing entity×period는 rank=null gap입니다. displayed/total periods·source/eligible N·universe와 ranking/tie 정의를 메타 bump에 보존합니다.

Rank는 표시용 float 반올림 전에 계산해야 합니다. Integer/Decimal SUM·MIN·MAX는 native 정밀도를 유지하고 mean 비교는 가능한 충분통계의 합/수를 사용합니다. SQL overflow나 비유한 집계가 있으면 해당 기간의 순위를 계산 불가 상태로 보존하고 임의 최하위/동률로 만들지 않습니다. 원단위 text/status와 unavailable 원인을 반환합니다. Numeric period가 float 좌표로 충돌하면 원래 기간을 합치지 말고 명시 오류 또는 정확한 별도 좌표 계약이 필요합니다.

Welch의 부족N/zero variance에서 전체 descriptives를 남기는 unavailable 상태, centered/scaled moments와 bounded Decimal inverse-variance 계산을 수용합니다. No silent classical fallback, no epsilon, no quiet group removal을 유지합니다.
