C06-D01 — 고전통계·추론·연구설계

소스에서 anova는 scipy.stats.f_oneway 기본 등분산이고 ttest만 equal_var=False입니다. Welch 다집단 검정과 bump chart는 catalog에 없어 Bump + Welch ANOVA를 지지합니다. 기존 Levene의 결과로 등분산/비등분산 검정을 자동 선택하면 선택절차가 p해석에 영향을 주므로 사용자가 연구설계에 맞게 고르는 편이 낫습니다.

Welch는 독립2–20그룹, 숫자 feature별 group N·mean·sample variance의 전수 SQL sufficient statistics로 계산할 수 있습니다. w=n/s², 보정된 weighted mean F와 Satterthwaite 자유도를 명시하고 scipy.stats.f.sf로 p를 계산합니다. 일반 eta²를 Welch 전용 효과크기처럼 붙이지 않습니다. N≥2와 양의 그룹분산이 필요하며, 상수 그룹은 역분산 가중치가 무한이 되는 별도 사례로 명시해야 합니다. 임의 epsilon variance 치환이나 그룹 조용한 제외는 반대합니다.

두 그룹에서는 F=Welch t²와 같은 p/자유도여야 합니다. 다그룹·극단 분산비·평균 offset·집단순서/단위변환 불변성을 SciPy equal_var=False와 비교합니다. 1–30features batch/Holm도 재사용할 수 있습니다.

Bump는 같은 시점의 값으로 순위를 매기는 정의·오름/내림·동률 규칙이 핵심입니다. 결측 series를0으로 채우거나 top-k 탈락을 최하위라고 추측하면 안 되며, rank 변화는 값의 실제 차이 크기를 의미하지 않습니다.
