# C01 ECDF exact-budget classification follow-up

After the actual C04 D05 discussion, the root-authorized follow-up changed only the ECDF module and its dedicated tests. The initial performance regression test failed because a high-distinct population still executed the full exact `GROUP BY g,v` before `LIMIT 5001`.

The implementation now examines exact distinct `(group, projected finite value)` pairs from at most the first 10,000 finite rows, bounded to 5,001 returned pairs. More than 5,000 is a proof that the full population exceeds the exact output budget, so the expensive full exact-value grouping can be skipped. Otherwise the existing full grouping remains mandatory: a low-distinct prefix cannot prove a low-distinct population. This is not an approximate distinct estimator and does not sample the CDF computation. Full bin counts, denominators, group limits and coordinate semantics are unchanged.

## Verification

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_ecdf.py -q -o faulthandler_timeout=20
11 passed, 1 warning in 6.55s
```

TestClient execution explicitly used `additional_permissions.network.enabled=true`. The warning is the existing Starlette/httpx deprecation. New tests cover one million distinct finite values proving binned mode without global exact grouping, plus 5,001 distinct values appearing after a 10,000-row constant prefix. The latter still takes the full fallback, returns binned mode, and preserves all 15,000 input counts. Existing boundary, NULL/group, precision, prefix-selection and HTTP/entrypoint tests remain green.

## Same-case timing probe

Measured in the same Python process and in-memory DuckDB connection, three executions per variant, one million virtual rows from `SELECT i::DOUBLE v FROM range(1000000) t(i)`, one group, `ChartConfig(kind='ecdf',y='v',bins=10)`. Timings cover `ecdf.run` including full bounds/group statistics, classification and full-population bin aggregation; connection/source construction is outside the timer. The comparison variant forces the existing global exact grouping by returning an empty proof-probe result, with all other current code unchanged. No timing is a production SLA.

| Current variant | Median seconds | Mode | Valid rows | Sum of output counts |
|---|---:|---|---:|---:|
| Bounded prefix proof | 0.114582889 | binned | 1,000,000 | 1,000,000 |
| Forced global exact grouping | 0.254046118 | binned | 1,000,000 | 1,000,000 |

Reproduction command, run from the repository root:

```bash
.venv/bin/python - <<'PY'
import sys,time,statistics,json
sys.path.insert(0,'backend')
import duckdb
from app.charts import ChartConfig
from app.features.visualization.source import Source
from app.features.visualization.ecdf import run
con=duckdb.connect()
config=ChartConfig(kind='ecdf',y='v',bins=10)
sql='SELECT i::DOUBLE v FROM range(1000000) t(i)'
source=Source(con,sql,{'v':'DOUBLE'},config)
original=source.rows
results={}
for force_fallback in (False,True):
 source.rows=(lambda q: [] if q.startswith('SELECT DISTINCT g,v') else original(q)) if force_fallback else original
 durations=[]
 for repeat in range(3):
  started=time.perf_counter()
  result=run(source,{'source_rows':1000000,'total_rows':1000000,'note':''})
  durations.append(time.perf_counter()-started)
 results['forced_full_group' if force_fallback else 'bounded_proof']={'median_seconds':statistics.median(durations),'mode':result['distribution']['mode'],'valid_rows':result['distribution']['valid_rows'],'sum_counts':sum(row['count'] for row in result['data'])}
print(json.dumps(results))
probe="SELECT DISTINCT g,v FROM (SELECT 'All' g,i::DOUBLE v FROM range(1000000) t(i) LIMIT 10000) LIMIT 5001"
print(con.execute('EXPLAIN ANALYZE '+probe).fetchone()[1])
PY
```

The measured proof-query plan excerpt, listed top-to-bottom as DuckDB displayed it:

```text
Total Time: 0.0027s
STREAMING_LIMIT                  5,001 rows
PROJECTION                       8,995 rows
HASH_GROUP_BY (g,v)               8,995 rows
PROJECTION                      10,000 rows
PROJECTION                      10,000 rows
STREAMING_LIMIT                  10,000 rows
PROJECTION                      10,240 rows
TABLE_SCAN Function: RANGE       10,240 rows
```

The hash aggregate receives 10,000 rows, while the physical vectorized scan reads a 10,240-row batch. The prefix limit is below the distinct aggregate; the query does not group all one million source values. The original full plan was captured at `/tmp/ecdf-probe-explain.txt`; this durable excerpt records its bounded-input evidence.

The earlier C01 benchmark reporting approximately 0.754 seconds used a different case/bin configuration/harness. These measurements neither replace that evidence nor support a direct speed comparison against it. Only the two current, identical-case variants above are compared.
