# Root independent catalog wire-budget regression

After C08 public catalog expansion, the actual provider-loop regression:

```sh
.venv/bin/python -m pytest backend/tests/ai/test_expansion_catalog_wire_budget.py -q --tb=short
```

Initially **1 failed in4.08s**. The `supported_features` tool returned `Tool output limit exceeded; request fewer columns.` instead of capabilities. Independent catalog JSON character lengths were39,317 for analysis_catalog and24,158 for chart_catalog before the additional combined-envelope fields. These are character counts, not token counts or isolated model-server responses.

The test exercises actual registered tool dispatch and provider messages. It demonstrated an expansion-induced combined discovery failure; individual authoritative catalog tools still fit. Ownership handed to integration/mining for a compact supported-feature overview with catalog detail pointers, preserving the existing generic64,000-character ceiling. Final green proof follows the owner's implementation/gate record.

After the integration owner compacted only supported_features into capability counts/categories plus authoritative catalog-tool pointers, the identical independent root command passed **1 test in3.72s**. Both detailed catalogs and the generic64,000-character ceiling remain unchanged. The owner also ran64 adjacent/focused integration tests; these counts overlap and must not be added.
