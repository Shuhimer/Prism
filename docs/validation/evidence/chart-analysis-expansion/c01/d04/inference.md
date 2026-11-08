C01-D04 — 고전통계·추론·연구설계

다음 세 검증은 구현 승인 차단조건입니다.

1. p·효과크기: [[10,20],[20,10]]에서 N=60, margins=(30,30)/(30,30), E=15, χ²=20/3, df=1, p=0.009823274507519247, V=1/3. correction=false 및 asymptotic 표기를 검사합니다. 숫자 지표는 abs_tol=1e-12, 큰 χ²에는 rel_tol=1e-12; p underflow=0은 허용합니다. SQL/dataframe 양 경로를 같은 SciPy correction=False 기준과 대조합니다. [[1,0],[0,1]]은 χ²=2,p=0.15729920705028105,V=1이며 min_expected=.5, lt5_fraction=1, 희소경고가 필수입니다.

2. N·제외수: null/NaN/±Inf 쌍은 제외하고 blank/공백문자열/false/0은 보존하는 fixture에서 N=sum(O), source_rows=N+excluded가 정확히 성립해야 합니다. 한쪽만 결측인 행도 단 한 번 제외합니다. >100000 source rows에서 auto/exact가 같은 전수 N·O·p를 내고 sample/latest는 실행 전 거절되어야 합니다. 숫자 코드가 수치 feature 기본값으로 바뀌거나 stratification이 실행되면 차단합니다.

3. 주변합·residual: E=row_total×column_total/N, E의 각 주변합=O의 주변합, residual=(O−E)/sqrt(E), sum(residual²)=χ²를 검증합니다. 관측 0셀 유지, 관측 없는 전체 수준 제거, r/c<2·N=0 거절. 행/열 순열·전치·bijection relabeling 후 χ²,p,V 불변이어야 합니다. 비독립 기준표의 모든 셀을 k배하면 χ²는 k배, V는 불변입니다.

범주 canonical sorting은 숫자와 문자열의 Python 비교에 의존하지 말고 dtype-aware key로 결정해야 합니다. pandas Categorical의 미관측 수준과 SQL GROUP BY의 관측 수준 차이, boolean/number 혼합시 Python equality의 false=0 충돌을 피하십시오. SQL과 dataframe에서 같은 허용 dtype/정규화가 필수입니다.

CDF의 DOUBLE projection 계약은 수용합니다. 단 unsafe integer 충돌로 줄어든 distinct는 투영좌표 기준임을 metadata에 명시하십시오. 전수 bin count합=N, 모든 누적값 단조·[0,1], 그룹별 마지막=1과 내부경계의 strict-prefix 클릭 일치가 필요합니다. 이는 추론용 ECDF나 KS 입력이라는 보장을 주지 않습니다.
