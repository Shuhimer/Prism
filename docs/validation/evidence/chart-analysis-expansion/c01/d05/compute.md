# C01-D05 — 최종 표결과 구현 약속

**찬성.** ECDF와 Pearson uncorrected chi-square를 C01 구현 후보로 확정하는 데 동의한다. 다섯 관점의 실제 교환 후의 표결이며 구현은 root 위임까지 시작하지 않는다.

위임 후 중앙 backend 파일을 담당한다: charts.py, visualization contracts/service, analysis method Literal 및 SQL/frame hooks, preflight/scope/adaptive/feature_policy/feature_candidates/catalog/필요 parameter metadata. visual의 `ecdf.run(source,result)`와 inference의 `categorical.validate_roles/run_sql/run_frame/preflight` 모듈을 직접 수정하지 않고 API를 조율한다.

수용 게이트: ECDF는 전체 finite DOUBLE projection을 사용하고 원본 행을 변경하지 않는다. 전체 (group,value) distinct≤5,000 exact, 초과 공통 5–60 bins CDF estimate, NULL 포함 최대 12그룹, projection warning과 approximate 근거를 반환한다. point/brush predicate는 기존 CrossFilter numeric 좌표 범위만 사용한다.

Chi-square는 scalar categorical 정확히 두 열, auto/exact full aggregate, sample/latest/tuning/persist_model 거부, 20×20 full contingency 및 sparse warning이다. raw p-value만 제공하고 alpha를 재해석하지 않는다. numeric gate 예외는 이 method에만 적용한다.

수집 게이트: 원본 SQL→pandas fallback 없이 엔진 aggregate 결과만 수집한다. ECDF≤5,001 threshold probe, 최종≤5,000 points 또는 12×60 bins; categorical≤400 cells. engine GROUP BY hash/spill 비용과 실제 elapsed/RSS는 별도 기록한다. receipt source/eligible/selected/dropped는 필터 후 모집단과 실제 finite complete rows를 구분한다. 양 진입점 동등성, 기존 methods 회귀, preflight/catalog/Agent/shared ACL 일치 후 완료 보고한다.
