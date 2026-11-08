C01-D03 — 고전통계·추론·연구설계

확정 계약에 동의합니다. 한 가지 과학적 보완: 내부 경계에서 P(X<edge)를 반환하면 우연속 ECDF의 F(edge)=P(X≤edge)와 다릅니다. 근사 출력에는 boundary_semantics=left_limit_except_last와 threshold를 명시하고, tooltip도 < threshold로 표시하십시오. 첫 하단경계에는 0의 anchor를 넣고 마지막은 ≤max=1로 처리합니다. 동일 bin 질량이 경계점의 실제 F와 차이 및 bin 내부 근사오차의 상한입니다. 그룹 비교는 공통 bin 경계와 그룹별 유효 N을 사용합니다. 극단 부동소수에서 중복/비유한 경계가 발생하면 경계를 정리하거나 안전한 산술로 생성해야 합니다.

χ² 결과는 네 테이블이 적합합니다. ① Metrics: test·correction(false)·N·rows_excluded·r·c·chi_square·df·p_value·cramers_v·min_expected·expected_lt5_count·expected_lt5_fraction. ② Observed counts ③ Expected counts ④ Pearson residuals. 세 셀 테이블은 같은 정렬의 long-form row_category,column_category,value를 사용하면 20×20=400행으로 기존 1000행 제한 아래입니다. residual=(O−E)/sqrt(E), adjusted residual 또는 개별 검정으로 부르지 않습니다. Expected는 반올림 전 값으로 계산합니다. 전체 열/행 순열은 χ²·p·V를 바꾸지 않아야 합니다.

범주 허용형은 scalar string/boolean/finite numeric; temporal·nested·binary는 C01에서 거절합니다. SQL NULL·pandas NA/NaN 및 수치 ±Inf는 complete-pair에서 제외하며 blank/공백문자열은 실제 별도 범주로 유지합니다. "1"과 숫자 1을 일괄 문자열화해 합치지 마십시오. typed key와 표시 label을 분리하고 NULL을 문자열 "null"과 구별합니다. 관측 없는 교차셀은 0으로 완성하되, 완전히 관측 없는 수준은 만들지 않습니다.

재사용 함수는 (1) 역할·dtype 검증, (2) contingency_from_frame/contingency_from_sql 어댑터, (3) 공통 evaluate_contingency(matrix,labels,receipt)로 나눕니다. SQL은 완전쌍 GROUP BY의 전수 count 및 제외수를 반환하고 어댑터 둘 다 동일 canonical matrix를 구성합니다. 21번째 수준 탐지·한쪽 수준<2·N=0을 공통 거절합니다. χ²는 scipy.stats.chi2_contingency(...,correction=False)로 계산합니다.

참조: [[10,20],[20,10]] → N=60, E=15(each), χ²=6.6666666667, df=1, p≈0.0098232745, V=1/3, residual=±1.2909944487. [[10,20],[20,40]] → χ²=0,p=1,V=0. [[1,0],[0,1]] → χ²=2,p≈0.1572992071,V=1, E=.5(each), 희소경고 필수. 행수만 큰 동일분포 확장은 효과크기 V는 유지하되 p가 달라짐을 검증해야 합니다.
