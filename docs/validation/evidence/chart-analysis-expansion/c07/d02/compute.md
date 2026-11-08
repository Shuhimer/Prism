# C07-D02 — 네 실제 D01 검토 후

다섯 D01을 확인하고 네 관점을 읽었다. **ACF chart + classical seasonal decomposition**으로 우선순위를 수정한다. Inference/mining의 ACF는 기존 autoregression과 다른 진단 공백이고, seasonal과 같은 ordered-window/regularity adapter를 공유할 수 있다. QQ builder는 live filtering 가치가 있지만 분석 QQ가 이미 있으며, Gantt는 별도 interval/overlap 선택 계약이 필요한 후속 목적이다.

새 dependency 없이 NumPy/SciPy FFT/convolution을 쓰는 고전분해에 동의한다. statsmodels 없는 상태에서 STL이라고 부르거나 미검증 dependency를 얹지 않는다. 최소2주기는 고전분해의 계산 가능한 기준이며3주기는 품질 안내로 둘 수 있다. Additive constant series는 유효한 baseline이지만 ACF variance0은 정의 불가로 명시해야 한다. Multiplicative는 양수만 허용한다.

핵심은 원자료를 무작위 sample/결측행 삭제하지 않는 bounded chronological cohort다. Full과 명시 latest/auto-window를 구분하고 source/window N·시작/끝·regular step·이전 제외를 반환한다. Native numeric/time order keys를 bounded fetch하여 UHUGEINT/Decimal을 float order로 뭉개지 않는다. Calendar monthly regularity는 elapsed milliseconds와 다르므로 지원 grain을 명시하고 숨은 aggregation/interpolation을 금지한다.

ACF lag축은 source timestamp가 아니어서 point/time brush predicates를 만들지 않는다. Band는 white-noise marginal reference일 뿐 다중-lag 동시 CI가 아니다. Seasonal은 centered trend의 edge null·phase alignment·동일 cohort reconstruction을 보존한다. 두 방법 모두 데이터가생성하는 finite Float64 측정과 display engineering units/정밀도 상태를 구분하고 raw rows는 Agent summary에서 제외한다.
