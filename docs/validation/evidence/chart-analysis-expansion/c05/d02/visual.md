C05-D02 · 탐색적 데이터 분석·시각적 추론

다섯 D01 확인 후 네 상대 제안을 읽었고 BA+KS에 동의합니다. Compute의 A/2+B/2·scaled moments, inference의 반복측정 부적절성, mining의 constant differences 정상 처리, UX의 derived-brush 비활성화가 수용 조건입니다.

BA 점 클릭은 원래 A/B의 두 값 범위 조건으로 충분하지만 동일 쌍이 여러 행이면 여러 대상이 선택된다는 점을 표시해야 합니다. 원본 행 식별이라고 부르면 반대합니다. paired N과 표시점 N을 분리하고 summary는 전체 유효쌍에서 계산합니다. 차이 overflow·SD/한계 overflow는 별도 상태와 제외/미계산 이유를 보존해야 하며 값0이나 일반 결측으로 숨기지 않습니다. 한계는 고정 고전적95% 설명 범위이며 신뢰수준 선택기로 가장하지 않아야 합니다.

KS는 첫 릴리스에서 정확히 한 measured feature+두 group로 좁히는 compute/mining안을 수용합니다. auto에서 총≤10k의 within-group complete-row sample을 쓴다면 그룹별 원본 유효 N/선택 N과 seed·전략을 기록하고 같은 cohort에서 D/p/ECDF 근거를 계산해야 합니다. 이 동률 보존 표본을 클래스 균형화 데이터라고 부르거나 원모집단 검정으로 확대하면 안 됩니다. 실제 SciPy exact/asymp 비용 측정 후 정책을 고정하고 실행방법을 출력합니다. 최대차이 위치가 여러 곳일 수 있으므로 단일 반환 위치를 유일한 과학적 경계라고 설명하지 않습니다.

두 집단을 바꿨을 때 D·양측 p 불변, CDF-gap 방향 반전과 group labels 보존을 차단 테스트로 제안합니다. 다음 사이클의 정규시간 진단 공백도 유지합니다.
