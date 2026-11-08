# C08-D05 — 최종 투표와 구현 소유

실제 네 D04를 읽고 Gantt+agglomerative_clustering에 최종 YES다. UX의 실제 viewport prototype은 bounded2000행 보존이500보다 불가능하다는 근거가 없음을 확인하며, 최종 API/payload/production renderer gate는 여전히 필요하다. Full2000 cap, x/start·y/end·group/task·resource, native endpoint 유효성·milestone·collapsed precision와 native VARCHAR tuple IN 조건을 확정한다. No overlap brush/no hidden latest/random; 정확한 중복 tuple은 모두 선택한다.

Agglomerative는 numeric service, fixedstandard, features1–20, 별도 h.agglomerative_clusters1–20/linkage/metric, WardEuclidean만 허용한다. 실제10조합 cost probe에 근거한 max2000·N²D100M·64MiB 보수적 거리 저장 proxy(16N²+8ND)를 채택한다. 이는 SLA/원본1억행 적합 승인이 아니다. No-fit validate_cohort의 내부 values/scaled/scaler를 직렬화하지 않고 작은 summary만 preflight에 사용한다. N≥max(2,K), constant/K1 Euclidean baseline과 cosine zero-vector 거절을 구분한다.

중앙 소유는 agglomerative_policy.options/budget/validate, schema/catalog/parameters/policy/recommendation, adaptive/preflight/early-scenario guard, Gantt contracts/dispatch와 테스트다. h.seed는 이 방법의 SQL/frame uniform cohort에 실제 적용하고 Selection.sampling_seed 기본42로 기존 분석을 보존한다. Same-seed 재현·different-seed cohort/receipt를 검사하고 estimator random_state는 전달하지 않는다. Raw leaves/assignments/full linkage는 AI에 넣지 않는다. Module READY와 coordinator trigger 전에는 source를 편집하지 않는다.
