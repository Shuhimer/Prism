# C03 mosaic backend validation

Owned implementation: `backend/app/features/visualization/mosaic.py` and `backend/tests/dashboard/test_expansion_mosaic.py`. No Fisher execution, commits, staging or locale edits.

Test-first verification produced the expected missing-module collection error before implementation. After implementation, six direct scientific tests passed, followed by the complete network-enabled suite including actual API behavior:

```text
.venv/bin/python -m pytest backend/tests/dashboard/test_expansion_mosaic.py -q -o faulthandler_timeout=20
7 passed, 1 warning in 6.29s
```

Network permission was explicitly enabled for TestClient. The warning is the existing Starlette/httpx deprecation.

Coverage includes an independently specified asymmetric contingency population, zero joint cells, row/column/total denominators, each tile area=count/N and total area=1, complete-pair exclusion of NULL/nonfinite numeric codes, preservation of blank and `NA` literals, HUGEINT values differing beyond float64 precision, neighboring DECIMAL levels, quoted category values, every tile's two native predicates replaying the exact count, valid single-level axes, the 20/21 level boundary, all 400 cells including zeros, one million input rows without sampling, SQL/Polars entrypoint equality, and actual HTTP chart/cell-filter responses including zero-cell empty filters.

The native SQL plan checks each axis using at most 21 grouped level results and collects at most 401 grouped frequencies. Python never collects source observations. Category grouping/order uses original values; lossless VARCHAR identities enter existing categorical predicates without DOUBLE conversion. Metadata and source are frozen for integration. Normalized geometry uses ordinary floating-point fractions; terminal bounds are pinned to 1.
