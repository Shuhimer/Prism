C06-D04 — 고전통계·추론·연구설계 실제 기준값

네 실제 D03을 읽었습니다. Descriptive-only valid 실행과 full numeric dispatch after-batch, source group n0 보존에 동의합니다. Welch raw p label=p-value, combined table에 F/df1/df2/raw·Holm p/test_status/group Ns를 유지해야 합니다. 표시 variance가 overflow null이어도 내부 scaled variance가 양수이면 eligible일 수 있으며, 이를 variance0/관측부족과 혼동하면 안 됩니다.

실제 SciPy 기준 A=[1,2,3,4],B=[1,4,7,10,13],C=[3,4,4,5,5,6]에서 F=3.961113648764343,df1=2,df2=6.316418003873311,p=.0767642732851859입니다. 첫2집단은 F=4.118644067796611=t_Welch²,df2=4.72106690777577,p=.10152371964103152로 확인했습니다.

반례 검증은 그룹 순열·공통 비영 단위변환/translation, per-group mean/variance와 전체 N 합계, zero/short/n0 groups의 모든 요약 보존, UHUGEINT/Decimal native group identity, per-feature invalid 상태와 Holm family입니다. 큰 offset의 기준은 원래 Float64 관측값을 Decimal로 옮긴 참조로 만들고 SciPy의 raw 평균 반올림을 정답으로 강제하지 않습니다. 변환이 입력 Float64 값 자체를 합쳐버린 경우까지 invariance를 요구하면 안 됩니다.

Bump의 caps 수치는 UX/visual/compute 제안이 다르지만 과학적으로 필요한 조건은 전체 참여자를 기준으로 먼저 rank하고 제한·누락을 공개하는 것입니다. Competition ties1,1,3와 absent=null을 고정하고 집계값 round/display overflow가 동률을 새로 만들지 않게 해야 합니다.
