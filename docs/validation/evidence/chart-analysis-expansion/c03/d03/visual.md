C03-D03 · 탐색적 데이터 분석·시각적 추론

Mosaic은 새 visualization/mosaic.py의 run(source,result)->dict로 분리하겠습니다. config.x/config.group는 서로 다른 scalar 범주 역할이며 y/aggregation은 계산에 쓰지 않습니다. 실제 NULL/비유한 numeric을 제외한 전행 교차빈도를 집계하고 각 축 최대20수준을 먼저 확인합니다. 숫자 코드는 DOUBLE로 바꾸지 않아 원래 category identity를 유지합니다.

data 계약은 [{label,group,x0,x1,y0,y1,value,count,row_total,column_total,joint_fraction,row_fraction,column_fraction,zero_area}]입니다. label/group은 실제 두 범주 표시, value=count, 폭은 row_total/N, 높이는 count/row_total입니다. 마지막 정상 경계는1로 고정해 누적 반올림 드리프트를 막습니다. 셀0도 data에 포함해 접근성 표에서 읽게 하며 zero_area=true이고 도형만 생략합니다. selections는 동일 순서로 x와 group의 실제 범주 조건 둘을 반환합니다.

mosaic 메타에는 valid_rows/excluded_rows, row_labels/column_labels, row_totals/column_totals, category_limit, pair_policy='complete', area_definition='count/N'을 둡니다. x_label/config.x와 y_label/config.group를 제공합니다. 축 geometry는 normalized 0..1이며 tooltip/표에서 실제 수준을 읽습니다. 별도 유의성 색이나 residual p는 없습니다.

Fisher의 고정 양측 p·conditional OR와 exact95%CI, typed ordered levels와 positive margins 계약에 찬성합니다. 기준 [[6,2],[1,4]]와 행/열 반전 검증을 수용합니다. frontend/central 담당자와 필드명을 맞춘 뒤 구현하겠습니다.
