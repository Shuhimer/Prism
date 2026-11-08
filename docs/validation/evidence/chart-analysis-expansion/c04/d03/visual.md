C04-D03 · 탐색적 데이터 분석·시각적 추론

수정된 최신 연속 표시창을 수용합니다. 새 visualization/ohlc.py의 run(source,result)는 전체 필터 모집단을 검증한 뒤 유효 candle의 시간순 마지막 max_points개만 표시합니다. default5000/cap20000이며 이 창은 모델 표본이 아니라 display window입니다. 오래된 유효 candle 수와 실제 시작·끝 시간을 공개합니다.

data=[{x,label,open,close,low,high,values:[open,close,low,high],direction}]를 제안합니다. x는 공유 epoch-ms 좌표, direction=up/down/flat이고 선택은 x의 단일 range[x,x]입니다. metadata ohlc에는 source_rows/valid_rows/excluded_rows/displayed_rows/older_valid_rows/window_start/window_end/time_zone/coordinate_type/projection_warning와 제외 원인별 counts를 둡니다.

입력은 typed time + 네 수치 역할이며 금액 역할은 같은 열 재사용도 허용할 수 있습니다. 상수 candle에 open=close=low=high가 유효하기 때문입니다. 같은 시간 또는 서로 다른 원본시간이 같은 projected x가 되는 충돌은 전체 유효 시간행에서 검증해야 합니다. 잘못된 envelope 행을 제외한다면 결측/비유한 측정과 구분해 이유별 수를 공개해야 합니다. 임의 정렬 tie-breaker로 하나만 남기면 반대합니다.

GMM의 단일 feature와 단일 component baseline 수정에 동의합니다. 첫2feature 산점도만 가정한 UI를 피하고 한 feature에서는 component별 밀도/소속 요약 또는 명확한 1D plot을 제공해야 합니다. 네 covariance 유형은 계산량·메모리 실측 gate를 통과한 조합만 허용하며 같은 N이라도 full/diag 비용이 같다고 간주하지 않습니다.
