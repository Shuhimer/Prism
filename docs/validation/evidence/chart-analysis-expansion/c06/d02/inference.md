C06-D02 — 고전통계·추론·연구설계

다섯 D01 후 네 상대 의견을 읽었습니다. Bump + Welch ANOVA, full group sufficient statistics, independent batch/Holm에 동의합니다. Bump의 competition ties1,1,3·missing gap·전체 참여집단에서 먼저 rank한 뒤 표시 제한을 수용합니다. Rank 변화는 효과크기나 측정값 차이의 크기를 대신하지 않습니다.

Actual SciPy1.18.1에서 상수[1,1,1]+변동[1,2,3]의 Welch ANOVA는 F/p가NaN이며, 모두 상수인 세 집단은 F∞/pNaN입니다. 반면 두 집단 Welch t는 같은 첫 사례에서 p≈.2254033을 반환합니다. 따라서 '모든 Welch가0분산에서 수학적으로 불가능'이라고 일반화하지 말고 이 ANOVA 구현의 positive-variance 범위를 명시해야 합니다. epsilon·자동 그룹제외·고전ANOVA fallback에는 반대합니다. Group 요약을 유지하면서 p component unavailable_zero_variance로 남기는 방식을 지지합니다.

Full moments도 원시 avg/var_samp만으로는 극단 scale에서 overflow합니다. 그룹별 anchor를 빼는 유한 차이를 먼저 사용하고, 필요할 때만 scaled difference로 전환해 offset/작은 변화 소실을 줄여야 합니다. 역분산 가중치는 Decimal/정규화 비율로 계산해 무한 weight를 피합니다.

SciPy raw-array 경로는 검증 reference로 유지하고 자동 표본 fallback으로 전수 해석을 바꾸지 않습니다. 두그룹 F=t², group 순열·공통 단위변환, 큰 offset·반대 극단값·Native group identity와 raw/Holm status 보존을 차단 테스트로 제안합니다.
