# Python preparation nodes

English · [한국어](preparation-python.ko.md)

[Workflow inputs and outputs](data-preparation.md) · [Install optional services](../install/05-options.md)

## Write code and return a result

Python nodes require an execution image enabled by the operator. User code runs in an isolated container with read-only input and no network or runtime package installation. Neither the application server nor Celery runs user code directly.

`df` is a Polars `LazyFrame` over the previous node's result, or the source when this is the first node. The environment provides `pl` and `pd`. Assign a Polars `LazyFrame` or `DataFrame`, or a pandas `DataFrame`, to **`result`**.

```python
result = df.with_columns(
    (pl.col("sales") - pl.col("cost")).alias("profit"),
    pl.col("region").str.strip_chars().str.replace_all("NYC", "New York", literal=True),
).filter(pl.col("sales") > 0)
```

```python
data = pd.read_parquet("/input/source.parquet")
data["profit"] = data["sales"] - data["cost"]
result = data.drop_duplicates()
```

The standard image includes pandas, Polars, PyArrow and their dependencies. Ask the operator to build additional libraries into the image. For large inputs prefer lazy Polars operations. pandas and `collect()` load data into memory. Capacity depends on your algorithm and resource limits.

The output must be nonempty Parquet with scalar columns. The UI shows a short error on failure. Prism records code, source version, configuration hash and execution image identifier in the derived dataset's preparation metadata. Users with access to the output can see this configuration. Keep credentials out of code.

## Time and storage limits

The execution timeout defaults to 60 seconds and accepts 1–3,600 seconds. Input snapshot preparation and output validation run outside this interval. The default output limit is 1 GiB. A timeout, out-of-memory failure or output limit violation prevents publication. When updating the image, check library versions and output directory permissions. [Docker and Kubernetes runtime configuration](preparation-runtime.md)
