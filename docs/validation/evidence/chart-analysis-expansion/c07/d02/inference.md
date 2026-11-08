C07-D02 — 고전통계·추론·연구설계

All-five D01 파일을 실제 확인한 뒤 네 상대 의견을 읽었습니다. 분석은 다수의 classical seasonal decomposition에 동의하고, chart는 ACF 선호를 유지합니다. ACF와 분해가 동일한 정규시간·고유순서·연속창 helper를 공유하면 두 기능의 핵심 유효성 계약을 한 번 검증할 수 있습니다. QQ builder는 동적 filter/dashboard라는 가치가 있지만 기존 분석 Q-Q의 workflow 확장이고, Gantt는 별도의 task identity/overlap-selection 설계가 필요합니다. 최종 chart 선택은 coordinator 판단을 따릅니다.

분해의 계산적 최소2cycles와 mining의3cycles 권고를 구분해야 합니다. 2cycles를 통계적으로 불가능하다고 막기보다, 3cycles 미만/phase별 지원수가 적은 경우 약한 계절패턴 추정이라는 경고를 제안합니다. Constant additive series도 유효하며 multiplicative는 양수만 허용합니다. End trend/residual null과 phase_origin=선택창 첫 관측을 보존하고 보간·예측으로 위장하지 않습니다.

월별 MS 같은 calendar grid는 경과 milliseconds가 같지 않아도 규칙적입니다. pandas.infer_freq 기반 calendar 검증과 numeric constant-step을 분리하고, 누락행 삭제·숨은 resampling·다른 entity 혼합을 금지해야 합니다. Source/window/표시 thinning Ns를 구별합니다.

statsmodels는 실제 미설치이므로 SciPy centered moving-average/phase means를 classical로 정확히 이름 붙이는 안을 지지합니다. Reconstruction·even-period center filter·상수/양수/불규칙·큰 offset/극단값과 실제 O(N) 또는 FFT 비용을 독립 참조로 검증해야 합니다.
