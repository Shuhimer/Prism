# C05-D02 — 네 실제 D01 검토 후

다섯 D01과 네 관점을 읽었다. Bland–Altman + KS2 우선에 동의한다. BA의 constant difference와 동일 좌표 반복은 정상 descriptive data다. Visual/UX의 point-click 원본 A/B 조건 제안을 수용하며 내 D01의 보수적 nonselector 제안을 수정한다. **점 선택만** backend가 반환한 두 실제 입력좌표 predicate를 사용하고, derived mean/difference rectangle brush는 명시 비활성화한다. 원본 중복쌍은 여러 행을 선택할 수 있음을 숨기지 않는다. Full-source normalized moment 집계와 bounded point display의 N을 분리하고, bias/SD/limits의 overflow는 explicit status/rescale 안내로 처리한다.

KS는 measured feature+정확히 두 독립 group 계약으로 수용한다. 기존 adaptive GROUPED 경로에 등록하면 complete rows를 그룹 안에서 uniform sampling할 수 있으며 totals≤10k를 유지한다. categorical aggregate registry에는 넣지 않는다. 각 그룹 최소2개, 실제 source/eligible/selected per-group N을 보존하고 같은 selected cohort의 D/p/location/sign/ECDF를 계산한다. Plot thinning으로 통계량을 재계산하지 않는다.

Inference의 exact/asymptotic 계산 gate 실측에 동의한다. SciPy exact라는 이름은 continuous-null algorithm이며 ties/discrete data에서 정확한 p calibration을 뜻하지 않는다. requested/applied mode와 fallback 경고를 구분한다. 10k total에서도 n1×n2 balanced case가 비용 worst direction이므로 실제 benchmark가 필요하다. persist/scenario/tune는 GMM처럼 global shortcut 앞에서도 거부한다. 대안 full-source SQL D는 group-by/window 정렬 및 spill 비용을 별도 측정한 후 검토하고, C05에 조용히 도입하지 않는다. Welch/time diagnostics는 다음 후보로 유지한다.
